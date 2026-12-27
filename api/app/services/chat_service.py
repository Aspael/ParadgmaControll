"""Chat com os programas de IA do PC, com um formato único de eventos.

Cada programa responde do seu jeito; os adaptadores traduzem para:
  user.message · session.start · message.delta · message.end · tool.call ·
  tool.result · tool.denied · usage · changes · changes.reverted · error · turn.end

- Claude Code: `claude -p --output-format stream-json --verbose --include-partial-messages`
- Codex: `codex exec --json` (sem pedaços: cada mensagem chega inteira)
- OpenCode: `opencode run --format json`
- Ollama: POST /api/chat com stream e tools; quem roda as ferramentas é o Paradgma

Segurança:
- a rota exige o aparelho liberado com o código do PC (access_service);
- o texto vai pela entrada padrão, nunca na linha de comando;
- modelo, sessão e pasta são validados ou escolhidos de listas do PC;
- LEVELS limita as ferramentas: "read" só lê, "edit" altera arquivos da pasta e
  "commands" (terminal) só existe com [agents] allow_commands = true;
- "full" (o PC inteiro, sem perguntar) só existe com [agents] allow_full = true,
  ligado no próprio PC: a API não tem rota para isso;
- os conectores (MCP) do usuário no Claude Code ficam de fora. Só o modo Ant liga um
  servidor, o do próprio Paradgma (Chat.mcp).
"""

from __future__ import annotations

import json
import re
import secrets
import subprocess
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.core.config import ConfigError, data_dir, get_settings, load_settings
from app.services import agents_service, history_service, session_adapters
from app.services.undo_service import Undo, UndoError

NAMES = {"claude_code": "Claude Code", "codex": "Codex", "opencode": "OpenCode", "ollama": "Ollama"}
PROGRAMS = {"claude_code": "claude", "codex": "codex", "opencode": "opencode"}
LEVELS = ("read", "edit", "commands", "full")
MAX_TEXT = 8000
MAX_EVENTS = 4000
MAX_OUTPUT = 2000          # saída de ferramenta mostrada no celular
MAX_CHANGES = 200          # arquivos alterados mostrados no celular
MAX_TURNS = 2              # respostas ao mesmo tempo (memória do PC)
TURN_SECONDS = 600
TOOL_ROUNDS = 5            # idas e voltas de ferramenta no Ollama
MODEL = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/@\-]{0,99}$")


class ChatError(Exception):
    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status


@dataclass(frozen=True)
class McpServer:
    """Servidor MCP local do Paradgma. A senha vai pela variável MCP_TOKEN."""

    name: str
    url: str
    token: str


MCP_TOKEN = "PARADGMA_MCP_TOKEN"


def _short(value: Any, limit: int = MAX_OUTPUT) -> str:
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    return text if len(text) <= limit else text[:limit] + "…"


class Chat:
    def __init__(self, device_id: str, integration_id: str, folder: Path) -> None:
        self.id = secrets.token_urlsafe(12)
        self.device_id, self.integration_id, self.folder = device_id, integration_id, folder
        self.session_id: str | None = None
        self.busy = False
        self.stopping = False
        self.proc: subprocess.Popen | None = None
        self.messages: list[dict] = []  # histórico do Ollama (os outros guardam a sessão)
        self.calls: set[str] = set()
        self.cost = 0.0
        self.reported = 0.0  # Claude Code: último total informado por esta conversa
        self.mcp: McpServer | None = None
        self.web = False  # modo Ant com terminal: libera também a pesquisa na web
        self.undo: Undo | None = None  # criado na primeira resposta que pode alterar arquivos
        self.events: list[dict] = []
        self.first = 0  # número do primeiro evento guardado
        self.changed = threading.Condition()

    def emit(self, kind: str, **values: Any) -> None:
        with self.changed:
            self.events.append({"type": kind, **values})
            extra = len(self.events) - MAX_EVENTS
            if extra > 0:
                del self.events[:extra]
                self.first += extra
            self.changed.notify_all()

    def tool_call(self, call_id: str, name: str, detail: Any) -> None:
        if call_id not in self.calls:
            self.calls.add(call_id)
            self.emit("tool.call", id=call_id, name=name, input=_short(detail, 500))

    def tool_result(self, call_id: str, ok: bool, output: Any) -> None:
        self.emit("tool.result", id=call_id, ok=ok, output=_short(output))

    def usage(self, used: int | None, limit: int | None, cost: float | None, kind: str | None) -> None:
        if cost is not None:
            self.cost += cost
        self.emit("usage", used=used, limit=limit, cost=None if cost is None else round(self.cost, 6), costKind=kind)

    def read(self, after: int, wait: float) -> dict:
        deadline = time.monotonic() + wait
        with self.changed:
            while self.first + len(self.events) <= after and self.busy and time.monotonic() < deadline:
                self.changed.wait(deadline - time.monotonic())
        time.sleep(0.25)  # junta os pedacinhos de texto em menos respostas
        with self.changed:
            start = max(after, self.first)
            return {"events": self.events[start - self.first:], "next": self.first + len(self.events), "busy": self.busy}


def _track(chat: Chat, action: str, path: Any = None, **values: Any) -> None:
    """Conta ao "reverter" o que a IA leu, alterou ou rodou."""
    if chat.undo is None:
        return
    if action == "command":
        chat.undo.commands = True
    elif action == "read":
        chat.undo.saw(path)
    else:
        chat.undo.wrote(path, **values)


# --- Tradutores: uma linha do programa → eventos --------------------------------------

def _input_text(value: Any) -> str:
    """O que interessa ver de uma chamada: o arquivo, o comando ou a busca."""
    if isinstance(value, dict):
        for key in ("command", "file_path", "path", "filePath", "pattern", "query", "url"):
            if isinstance(value.get(key), str):
                return value[key]
    return _short(value, 500) if value else ""


def _result_text(content: Any) -> str:
    if isinstance(content, list):
        return "\n".join(str(b.get("text") or f"[{b.get('type')}]") for b in content if isinstance(b, dict))
    return content if isinstance(content, str) else _short(content)


def claude_line(chat: Chat, e: dict) -> None:
    if e.get("parent_tool_use_id"):
        return  # conversa interna de um subagente
    kind = e.get("type")
    if kind == "system" and e.get("subtype") == "init":
        chat.session_id = e.get("session_id")
        chat.emit("session.start", sessionId=chat.session_id, model=e.get("model"), tools=e.get("tools") or [])
    elif kind == "stream_event":
        event = e.get("event") or {}
        delta = event.get("delta") or {}
        if event.get("type") == "content_block_delta" and delta.get("type") == "text_delta":
            chat.emit("message.delta", text=delta.get("text") or "")
        elif event.get("type") == "message_stop":
            chat.emit("message.end")
    elif kind in ("assistant", "user"):
        result = e.get("tool_use_result")
        if isinstance(result, dict):
            if isinstance(result.get("file"), dict):
                _track(chat, "read", result["file"].get("filePath"))
            elif "structuredPatch" in result:  # Edit e Write
                original = result.get("originalFile")
                _track(chat, "write", result.get("filePath"), created=result.get("type") == "create",
                       original=original if isinstance(original, str) else None)
        content = (e.get("message") or {}).get("content")
        for block in content if isinstance(content, list) else []:
            if block.get("type") == "tool_use":  # o texto já chegou em pedaços
                if block["name"] == "Bash":
                    _track(chat, "command")
                chat.tool_call(block["id"], block["name"], _input_text(block.get("input")))
            elif block.get("type") == "tool_result":
                chat.tool_result(block["tool_use_id"], not block.get("is_error"), _result_text(block.get("content")))
    elif kind == "result":
        for denied in e.get("permission_denials") or []:
            chat.emit("tool.denied", name=denied.get("tool_name"))
        usage = e.get("usage") or {}
        last = (usage.get("iterations") or [usage])[-1]
        used = sum(last.get(k) or 0 for k in
                   ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens"))
        limit = max((m.get("contextWindow") or 0 for m in (e.get("modelUsage") or {}).values()), default=0)
        # Ao retomar uma conversa, o total vem acumulado: conta só o que esta resposta acrescentou.
        total = e.get("total_cost_usd")
        cost = total
        if total is not None:
            cost = total - chat.reported if total >= chat.reported else total
            chat.reported = total
        chat.usage(used, limit or None, cost, "estimated")
        if e.get("is_error"):
            errors = e.get("errors") or [e.get("result") or "O Claude Code não concluiu a resposta."]
            raise ChatError(502, _short(" ".join(map(str, errors)), 400))


def codex_line(chat: Chat, e: dict) -> None:
    kind, item = e.get("type"), e.get("item") or {}
    if kind == "thread.started":
        chat.session_id = e.get("thread_id")
        chat.emit("session.start", sessionId=chat.session_id, model=None, tools=["shell (sandbox)", "apply_patch"])
    elif kind == "turn.completed":
        usage = e.get("usage") or {}
        chat.usage((usage.get("input_tokens") or 0) + (usage.get("output_tokens") or 0), None, None, None)
    elif kind in ("turn.failed", "error"):
        message = (e.get("error") or {}).get("message") or e.get("message")
        if kind == "turn.failed":
            raise ChatError(502, _short(message or "O Codex não concluiu a resposta.", 400))
        chat.emit("error", text=_short(message or "Erro no Codex.", 400))
    elif kind in ("item.started", "item.completed"):
        what, call_id, done = item.get("type"), str(item.get("id")), kind == "item.completed"
        if what == "agent_message" and done:
            chat.emit("message.delta", text=item.get("text") or "")
            chat.emit("message.end")
        elif what == "error" and done and item.get("severity") != "warning":
            chat.emit("error", text=_short(item.get("message") or "", 400))
        elif what in ("command_execution", "file_change", "mcp_tool_call", "web_search"):
            files = [str(c.get("path")) for c in item.get("changes") or [] if isinstance(c, dict)]
            name = {"command_execution": "shell", "file_change": "apply_patch"}.get(what) or str(item.get("tool") or what)
            if what == "command_execution":
                _track(chat, "command")
            elif what == "file_change" and done and item.get("status") not in ("failed", "declined"):
                for change in item.get("changes") or []:
                    if isinstance(change, dict):
                        _track(chat, "write", change.get("path"), created=change.get("kind") == "add")
            # O número do item recomeça a cada resposta: o turno entra no id.
            call_id = f"{len(chat.messages)}-{call_id}"
            chat.tool_call(call_id, name, item.get("command") or ", ".join(files) or item.get("query") or "")
            if done:
                chat.tool_result(call_id, item.get("status") not in ("failed", "declined"), item.get("aggregated_output") or "")


def opencode_line(chat: Chat, e: dict) -> None:
    kind, part = e.get("type"), e.get("part") or {}
    if e.get("sessionID") and chat.session_id != e["sessionID"]:
        chat.session_id = e["sessionID"]
        chat.emit("session.start", sessionId=chat.session_id, model=None, tools=[])
    if kind == "text":
        chat.emit("message.delta", text=part.get("text") or "")
        chat.emit("message.end")
    elif kind == "tool_use":
        state = part.get("state") or {}
        chat.tool_call(str(part.get("id")), str(part.get("tool")), _input_text(state.get("input")))
        ok = state.get("status") == "completed"
        tool, values = part.get("tool"), state.get("input") if isinstance(state.get("input"), dict) else {}
        path = values.get("path") or values.get("filePath")
        if tool in ("bash", "shell"):
            _track(chat, "command")
        elif ok and tool == "read":
            _track(chat, "read", path)
        elif ok and tool in ("edit", "write"):
            _track(chat, "write", path, created=str(state.get("output")).startswith("Created"))
        chat.tool_result(str(part.get("id")), ok, state.get("output") if ok else state.get("error") or "")
    elif kind == "step_finish":
        tokens = part.get("tokens") or {}
        cache = tokens.get("cache") or {}
        used = sum(tokens.get(k) or 0 for k in ("input", "output", "reasoning")) + (cache.get("read") or 0) + (cache.get("write") or 0)
        chat.usage(used, None, part.get("cost"), "reported")
    elif kind == "error":
        error = e.get("error")
        data = error.get("data") if isinstance(error, dict) else None
        message = (data or {}).get("message") or (error.get("message") if isinstance(error, dict) else error)
        raise ChatError(502, _short(message or "O OpenCode não concluiu a resposta.", 400))


# --- Comandos ------------------------------------------------------------------------------

def _work_dir() -> Path:
    path = data_dir() / "chat"
    path.mkdir(parents=True, exist_ok=True)
    return path


CLAUDE_TOOLS = {"read": "Read,Glob,Grep", "edit": "Read,Glob,Grep,Edit,Write", "commands": "Read,Glob,Grep,Edit,Write,Bash"}
CLAUDE_TOOLS["full"] = CLAUDE_TOOLS["commands"]


def claude_command(chat: Chat, model: str | None, level: str) -> tuple[list[str], dict[str, str]]:
    # Nega a leitura direta de arquivos .env.
    settings = _work_dir() / "claude-settings.json"
    settings.write_text('{"permissions":{"deny":["Read(**/.env)","Read(**/.env.*)"]}}', encoding="utf-8")
    args = [
        "-p", "--output-format", "stream-json", "--verbose", "--include-partial-messages", "--strict-mcp-config",
        "--settings", str(settings), "--tools", CLAUDE_TOOLS[level] + (",WebSearch,WebFetch" if chat.web else ""),
        "--permission-mode", "dontAsk" if level == "read" else "acceptEdits",
    ]
    # "full": liberadas sem caminho, valem fora da pasta da conversa.
    allowed = {"commands": ["Bash"], "full": [CLAUDE_TOOLS["full"]]}.get(level, [])
    if chat.web:
        allowed = [*allowed, "WebSearch", "WebFetch"]
    if chat.mcp:
        server = {"type": "http", "url": chat.mcp.url, "headers": {"Authorization": f"Bearer ${{{MCP_TOKEN}}}"}}
        config = _work_dir() / "claude-mcp.json"  # em arquivo: aspas na linha de comando quebram no claude.cmd
        config.write_text(json.dumps({"mcpServers": {chat.mcp.name: server}}), encoding="utf-8")
        args += ["--mcp-config", str(config)]
        allowed = [*allowed, f"mcp__{chat.mcp.name}"]
    if allowed:
        args += ["--allowedTools", ",".join(allowed)]
    if model:
        args += ["--model", model]
    if chat.session_id:
        args += ["--resume", chat.session_id]
    return args, {}


def codex_command(chat: Chat, model: str | None, level: str) -> tuple[list[str], dict[str, str]]:
    # O Codex sempre tem shell, mas dentro do sandbox: em "read" ele não escreve nada.
    sandbox = {"read": "read-only", "full": "danger-full-access"}.get(level, "workspace-write")
    args = ["exec", "--json", "--skip-git-repo-check", "-c", "approval_policy=never", "--sandbox", sandbox]
    if chat.web:
        args += ["-c", "sandbox_workspace_write.network_access=true"]
    if chat.mcp:
        # Sem aspas nos valores: o que não é TOML válido o Codex lê como texto.
        server = f"mcp_servers.{chat.mcp.name}"
        args += ["-c", f"{server}.url={chat.mcp.url}", "-c", f"{server}.bearer_token_env_var={MCP_TOKEN}",
                 "-c", f"{server}.default_tools_approval_mode=approve"]
    if model:
        args += ["--model", model]
    if chat.session_id:
        args += ["resume", chat.session_id]
    return [*args, "-"], {}


OPENCODE_ACTIONS = {"read": ("read", "glob", "grep", "list")}
OPENCODE_ACTIONS["edit"] = (*OPENCODE_ACTIONS["read"], "edit", "write")
OPENCODE_ACTIONS["commands"] = (*OPENCODE_ACTIONS["edit"], "shell", "bash")
OPENCODE_ACTIONS["full"] = (*OPENCODE_ACTIONS["commands"], "external_directory")


def opencode_command(chat: Chat, model: str | None, level: str) -> tuple[list[str], dict[str, str]]:
    # Servidor próprio (--standalone): só assim as permissões valem para este chat.
    actions = (*OPENCODE_ACTIONS[level], *(("webfetch", "websearch") if chat.web else ()))
    rules = [{"action": "*", "resource": "*", "effect": "deny"},
             *({"action": a, "resource": "*", "effect": "allow"} for a in actions),
             *({"action": "read", "resource": r, "effect": "deny"} for r in ("*.env", "*.env.*"))]
    config = {"permissions": rules, "permission": {"*": "deny", **dict.fromkeys(actions, "allow")}}
    config["permission"]["read"] = {"*": "allow", "*.env": "deny", "*.env.*": "deny"}
    if chat.mcp:
        rules.append({"action": f"{chat.mcp.name}_*", "resource": "*", "effect": "allow"})
        config["permission"][f"{chat.mcp.name}_*"] = "allow"
        config["mcp"] = {"servers": {chat.mcp.name: {
            "type": "remote", "url": chat.mcp.url, "oauth": False, "headers": {"Authorization": f"Bearer {{env:{MCP_TOKEN}}}"}}}}
    args = ["run", "--standalone", "--format", "json"]
    if model:
        args += ["--model", model]
    if chat.session_id:
        args += ["--session", chat.session_id]
    return args, {"OPENCODE_CONFIG_CONTENT": json.dumps(config)}


CLI: dict[str, tuple[Callable, Callable]] = {
    "claude_code": (claude_command, claude_line),
    "codex": (codex_command, codex_line),
    "opencode": (opencode_command, opencode_line),
}


def spawn(args: list[str], cwd: Path, extra_env: dict[str, str]) -> subprocess.Popen:
    from app.services.terminal_service import clean_env

    env = {k: v for k, v in clean_env().items() if k not in ("CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT")}
    return subprocess.Popen(
        args, cwd=str(cwd), env={**env, **extra_env}, encoding="utf-8", errors="replace",
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


def _run_cli(chat: Chat, text: str, model: str | None, level: str) -> None:
    command, translate = CLI[chat.integration_id]
    exe = agents_service.which(PROGRAMS[chat.integration_id])
    if not exe:
        raise ChatError(409, f"O {NAMES[chat.integration_id]} não foi encontrado no PC.")
    args, env = command(chat, model, level)
    if chat.mcp:
        env = {**env, MCP_TOKEN: chat.mcp.token}
    proc = chat.proc = spawn([exe, *args], chat.folder, env)
    errors: list[str] = []
    drain = threading.Thread(target=lambda: errors.extend(list(proc.stderr)[-20:]), daemon=True)
    drain.start()
    timer = threading.Timer(TURN_SECONDS, agents_service._kill_tree, (proc,))
    timer.start()
    try:
        if chat.stopping:
            return
        try:
            proc.stdin.write(text)
            proc.stdin.close()
        except OSError:
            pass  # fechou antes de ler: o motivo está na saída de erro
        for line in proc.stdout:
            try:
                event = json.loads(line)
            except ValueError:
                continue
            if isinstance(event, dict):
                translate(chat, event)
        code = proc.wait(10)
        drain.join(2)
        if code and not chat.stopping:
            detail = _short("".join(errors).strip(), 300)
            raise ChatError(502, detail or "O programa fechou antes de responder.")
    finally:
        timer.cancel()
        agents_service._kill_tree(proc)
        chat.proc = None


# --- Ollama ----------------------------------------------------------------------------------

def _tool_metrics() -> Any:
    from app.services import metrics_service

    return metrics_service.dashboard()


def _tool_processes() -> Any:
    from app.services import process_service

    found = sorted(process_service.list_processes(), key=lambda p: p.get("memoryMb") or 0, reverse=True)
    return found[:15]


def _tool_apps() -> Any:
    from app.services import apps_service

    return [a["displayName"] for a in apps_service.list_apps()][:80]


# Só leitura e sem argumentos: o modelo não escolhe caminho nem comando.
PC_TOOLS: dict[str, tuple[str, Callable[[], Any]]] = {
    "pc_metrics": ("Uso atual de CPU, memória, disco e temperatura do PC.", _tool_metrics),
    "pc_processes": ("Os 15 processos que mais usam memória no PC.", _tool_processes),
    "pc_apps": ("Nomes dos programas instalados no PC.", _tool_apps),
}


def ollama_open(url: str, body: dict, timeout: float = 300) -> Any:
    request = urllib.request.Request(  # noqa: S310 - endereço validado por _address
        url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    return agents_service._opener.open(request, timeout=timeout)


def _ollama_tools(base: str, model: str) -> list[dict]:
    """tools só para modelo que sabe usar; os outros recusam o pedido inteiro."""
    with ollama_open(base + "/api/show", {"model": model}, 15) as r:
        if "tools" not in (json.loads(r.read()).get("capabilities") or []):
            return []
    return [{"type": "function", "function": {
        "name": name, "description": text, "parameters": {"type": "object", "properties": {}}}}
        for name, (text, _) in PC_TOOLS.items()]


def _run_ollama(chat: Chat, text: str, model: str | None, level: str) -> None:
    if not model:
        raise ChatError(422, "Escolha um modelo do Ollama.")
    try:
        base = session_adapters._address("ollama")
        tools = _ollama_tools(base, model)
        if chat.session_id is None:
            chat.session_id = f"local-{chat.id}"
            chat.emit("session.start", sessionId=chat.session_id, model=model, tools=[t["function"]["name"] for t in tools])
        chat.messages.append({"role": "user", "content": text})
        for _ in range(TOOL_ROUNDS):
            reply: dict[str, Any] = {"role": "assistant", "content": ""}
            body = {"model": model, "messages": chat.messages, "stream": True}
            with ollama_open(base + "/api/chat", {**body, "tools": tools} if tools else body) as r:
                for line in r:
                    if chat.stopping:
                        return
                    part = json.loads(line)
                    if part.get("error"):
                        raise ChatError(502, _short(part["error"], 400))
                    message = part.get("message") or {}
                    if message.get("content"):
                        reply["content"] += message["content"]
                        chat.emit("message.delta", text=message["content"])
                    if message.get("tool_calls"):
                        reply.setdefault("tool_calls", []).extend(message["tool_calls"])
                    if part.get("done"):
                        used = (part.get("prompt_eval_count") or 0) + (part.get("eval_count") or 0)
                        chat.usage(used, None, 0, "local")
            chat.messages.append(reply)
            chat.emit("message.end")
            if not reply.get("tool_calls"):
                return
            for call in reply["tool_calls"]:
                name = str((call.get("function") or {}).get("name"))
                call_id = secrets.token_hex(4)
                chat.tool_call(call_id, name, "")
                try:
                    output, ok = _short(PC_TOOLS[name][1](), 6000), True
                except KeyError:
                    output, ok = "Ferramenta desconhecida.", False
                except Exception:  # noqa: BLE001 - o modelo recebe o erro e segue
                    output, ok = "A ferramenta falhou.", False
                chat.tool_result(call_id, ok, output)
                chat.messages.append({"role": "tool", "tool_name": name, "content": output})
        chat.emit("error", text="O modelo pediu ferramentas demais e foi interrompido.")
    except session_adapters.HandshakeError as err:
        raise ChatError(409, str(err)) from None
    except urllib.error.HTTPError as err:
        with err:
            detail = err.read(2000).decode(errors="replace")
        raise ChatError(502, f"O Ollama recusou o pedido: {_short(detail, 200)}") from None
    except (OSError, ValueError):
        raise ChatError(502, "O Ollama não respondeu.") from None


# --- Opções da tela ------------------------------------------------------------------------------

def folders() -> dict[str, Path]:
    """Pastas que o dono do PC liberou em [permissions], mais uma pasta vazia do Paradgma."""
    allowed = get_settings().permissions
    found: dict[str, Path] = {"vazia": _work_dir() / "vazia"}
    found["vazia"].mkdir(exist_ok=True)
    for text in (*allowed.project_folders, *allowed.allowed_folders):
        path = Path(text).expanduser()
        if path.is_dir() and path not in found.values():
            name = path.name
            while name in found:
                name += "'"
            found[name] = path
    return found


def _unlocked() -> list[str]:
    """Níveis liberados em [agents] do config.toml, lido na hora (vale sem reiniciar)."""
    try:
        agents = load_settings().agents
    except ConfigError:
        return []
    return [level for level, on in (("commands", agents.allow_commands), ("full", agents.allow_full)) if on]


def levels(integration_id: str) -> list[str]:
    if integration_id == "ollama":
        return ["read"]
    return [*LEVELS[:2], *_unlocked()]


_models: dict[str, tuple[float, list[str]]] = {}


def models(integration_id: str) -> list[str]:
    """Modelos para escolher; vazio = só o padrão do programa."""
    if integration_id == "claude_code":
        return ["opus", "sonnet", "haiku", "fable"]
    cached = _models.get(integration_id)
    if cached and time.monotonic() - cached[0] < 60:
        return cached[1]
    found: list[str] = []
    try:
        if integration_id == "opencode":
            exe = agents_service.which("opencode")
            found = (agents_service.run([exe, "models"]) or "").split() if exe else []
        else:
            base = session_adapters._address(integration_id)
            if integration_id == "ollama":
                found = [m.get("name") for m in session_adapters.get_json(base + "/api/tags").get("models") or []]
            else:
                link = session_adapters.CodexLink(base)
                try:
                    found = [m.get("model") for m in link.call("model/list", {"limit": 50}).get("data") or []]
                finally:
                    link.close()
    except (session_adapters.HandshakeError, AttributeError):
        found = []
    found = [m for m in found if isinstance(m, str) and MODEL.match(m)]
    _models[integration_id] = (time.monotonic(), found)
    return found


def options(integration_id: str) -> dict:
    name, reason, found = NAMES[integration_id], None, []
    if integration_id != "ollama" and not agents_service.which(PROGRAMS[integration_id]):
        reason = f"O {name} não está instalado no PC."
    else:
        found = models(integration_id)
        if integration_id == "ollama" and not found:
            reason = "Inicie o Ollama e baixe um modelo no PC, por exemplo: ollama pull qwen3:4b"
    return {
        "ready": reason is None, "reason": reason, "models": found, "levels": levels(integration_id),
        "folders": list(folders()), "commandsLocked": integration_id != "ollama" and not _unlocked(),
    }


# --- Conversas (memória do servidor; uma por aparelho e programa) --------------------------------------

_chats: dict[tuple[str, str], Chat] = {}
_lock = threading.Lock()


def current(device_id: str, integration_id: str) -> dict | None:
    chat = _chats.get((device_id, integration_id))
    if chat is None:
        return None
    folder = next((n for n, p in folders().items() if p == chat.folder), None)
    return {"id": chat.id, "sessionId": chat.session_id, "folder": folder, "busy": chat.busy}


def _get(device_id: str, integration_id: str, chat_id: str) -> Chat:
    chat = _chats.get((device_id, integration_id))
    if chat is None or chat.id != chat_id:
        raise ChatError(404, "Essa conversa não existe mais. Comece outra.")
    return chat


def send(device_id: str, integration_id: str, chat_id: str | None, text: str, model: str | None, level: str,
         folder: str | None) -> dict:
    text = text.strip()
    if not text:
        raise ChatError(422, "Escreva uma mensagem.")
    if model and not MODEL.match(model):
        raise ChatError(422, "Nome de modelo inválido.")
    if level not in levels(integration_id):
        raise ChatError(403, "Esse nível está desligado no PC.")
    replaced = None
    with _lock:
        if chat_id:
            chat = _get(device_id, integration_id, chat_id)
        else:
            path = folders().get(folder or "vazia")
            if path is None:
                raise ChatError(422, "Essa pasta não está liberada no PC.")
            old = _chats.get((device_id, integration_id))
            if old and old.busy:
                raise ChatError(409, "Pare a resposta atual antes de começar outra conversa.")
            replaced = old
            chat = Chat(device_id, integration_id, path)
        if chat.busy:
            raise ChatError(409, "Espere a resposta atual terminar ou toque em parar.")
        if sum(c.busy for c in _chats.values()) >= MAX_TURNS:
            raise ChatError(429, "O PC já está respondendo em outras conversas. Aguarde.")
        _chats[(device_id, integration_id)] = chat
        chat.busy, chat.stopping = True, False
    if replaced and replaced.undo:
        replaced.undo.close()
    # O texto da conversa não vai para o histórico, só o fato de ter havido uma.
    labels = {"read": "só leitura", "edit": "editar arquivos", "commands": "arquivos e comandos",
              "full": "acesso completo ao PC"}
    task = history_service.record(device_id, f"Chat com {NAMES[integration_id]} ({labels[level]})")
    chat.emit("user.message", text=text)
    threading.Thread(target=_turn, args=(chat, text, model, level, task), name="chat-turn", daemon=True).start()
    return {"id": chat.id}


def _turn(chat: Chat, text: str, model: str | None, level: str, task: str) -> None:
    error, tracking = None, False
    try:
        if chat.integration_id == "ollama":
            _run_ollama(chat, text, model, level)
        else:
            if chat.integration_id == "codex":
                chat.messages.append({})  # conta as respostas (ids dos itens)
            if level != "read":
                if chat.undo is None:
                    chat.undo = Undo(chat.folder, _work_dir() / "undo" / chat.id)
                chat.undo.begin()
                tracking = True
            _run_cli(chat, text, model, level)
    except ChatError as err:
        error = str(err)
    except Exception:  # noqa: BLE001 - a conversa não pode ficar presa em "respondendo"
        error = "Erro inesperado ao falar com o programa."
    if tracking:
        try:
            _emit_changes(chat)
        except Exception:  # noqa: BLE001 - a resposta vale mesmo sem a lista
            chat.emit("error", text="Não foi possível listar os arquivos alterados. Esta resposta não pode ser revertida.")
    if chat.stopping:
        history_service.finish(task, "cancelled", "Interrompido no celular.")
    else:
        history_service.finish(task, "failed" if error else "completed", error or "Resposta concluída.")
        if error:
            chat.emit("error", text=error)
    with chat.changed:
        chat.busy = False
    chat.emit("turn.end", ok=error is None and not chat.stopping, stopped=chat.stopping)


def _emit_changes(chat: Chat) -> None:
    changes = chat.undo.finish()
    if changes:
        chat.emit(
            "changes", turn=len(chat.undo.turns) - 1, total=len(changes), commands=chat.undo.commands,
            files=[{"path": chat.undo.label(c.path), "kind": c.kind, "can": c.can} for c in changes[:MAX_CHANGES]])


def revert(device_id: str, integration_id: str, chat_id: str, turn: int, files: list[int] | None) -> dict:
    """Volta os arquivos de uma resposta (todos ou só os escolhidos)."""
    with _lock:
        chat = _get(device_id, integration_id, chat_id)
        if chat.busy:
            raise ChatError(409, "Espere a resposta atual terminar ou toque em parar.")
        if chat.undo is None:
            raise ChatError(404, "Essas mudanças não existem mais.")
        chat.busy = True  # nenhuma resposta começa no meio
    try:
        done, failed = chat.undo.revert(turn, files)
        history_service.finish(
            history_service.record(device_id, f"Reverter mudanças do {NAMES[integration_id]}"),
            "completed" if done or not failed else "failed",
            f"{len(done)} arquivo(s) revertido(s), {len(failed)} não.")
        chat.emit("changes.reverted", turn=turn, done=done, failed=failed)
        return {"done": done, "failed": failed}
    except UndoError as err:
        raise ChatError(404, str(err)) from None
    finally:
        with chat.changed:
            chat.busy = False


def read(device_id: str, integration_id: str, chat_id: str, after: int, wait: float) -> dict:
    return _get(device_id, integration_id, chat_id).read(after, wait)


def stop(device_id: str, integration_id: str, chat_id: str) -> None:
    chat = _get(device_id, integration_id, chat_id)
    if chat.busy:
        chat.stopping = True
        if chat.proc:
            agents_service._kill_tree(chat.proc)


def stop_all() -> None:
    for chat in list(_chats.values()):
        chat.stopping = True
        if chat.proc:
            agents_service._kill_tree(chat.proc)
        if chat.undo:
            chat.undo.close()
    _chats.clear()
    _models.clear()
