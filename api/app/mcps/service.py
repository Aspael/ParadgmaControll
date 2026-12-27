"""A lista de MCPs, ligar e desligar, acrescentar, e o Hub que serve uma tarefa.

Um MCP de fora só é aberto quando um agente usa uma ferramenta dele, e fecha no fim da
tarefa. A lista de ferramentas é a que foi vista no teste: se o programa mudar depois, o
que apareceu de novo não chega aos agentes até a pessoa testar outra vez.
"""

from __future__ import annotations

import json
import re
import shutil
import threading
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlsplit

from app.core.config import ConfigError, data_dir, load_settings
from app.core.db import connect, iso, now
from app.dbkit import IntegrityError
from app.mcps import builtin, client
from app.services import history_service, neurix_service, tailscale_service

MAX_CUSTOM = 20
MAX_ANSWER = 12_000
COMMAND_LEVELS = ("commands", "full")
PLAYWRIGHT = ["npx", "-y", "@playwright/mcp@0.0.88", "--browser", "msedge", "--headless", "--isolated"]
NAME = re.compile(r"[^A-Za-z0-9_-]+")


class McpsError(Exception):
    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status


def _no_tailscale() -> str | None:
    return None if tailscale_service.find_tailscale() else "O Tailscale não está instalado no PC."


def _no_npx() -> str | None:
    return None if shutil.which("npx") else "Precisa do Node.js 20 ou mais novo no PC."


@dataclass(frozen=True)
class Ready:
    """Um MCP que já vem com o Paradgma."""

    name: str
    about: str
    tools: tuple[builtin.BuiltinTool, ...] = ()
    command: tuple[str, ...] = ()       # vazio = feito pelo próprio Paradgma
    commands: bool = True               # só nos níveis com comandos (que já alcançam a internet)
    enabled: bool = False
    hint: str = ""                      # só para o modelo
    missing: Callable[[], str | None] = lambda: None


READY: dict[str, Ready] = {
    "memoria": Ready("Memória", "Guarda decisões e lições no arquivo lessons.md. Os agentes consultam antes de decidir, e o que aprendem vale para os próximos planos.",
                     builtin.MEMORY, commands=False, enabled=True),
    "web": Ready("Páginas da web (fetch)", "Lê páginas e APIs públicas da internet e entrega o texto aos agentes. Leve: não abre navegador.", builtin.WEB, enabled=True),
    "tailscale": Ready("Tailscale", "Mostra os aparelhos da sua tailnet, quais estão online, e testa se respondem. Só consulta, não muda nada.",
                       builtin.TAILSCALE, commands=False, missing=_no_tailscale),
    "playwright": Ready("Playwright", "Controla um navegador de verdade: abre sites, clica, preenche e testa telas. Usa o Edge do PC, sem janela, e bastante memória.",
                        command=tuple(PLAYWRIGHT), missing=_no_npx,
                        hint=" Para ler a página, chame playwright_browser_snapshot depois de abrir ou clicar; em página longa, use depth ou target."),
}


# --- Banco -------------------------------------------------------------------------

def _rows() -> dict[str, dict[str, Any]]:
    with connect() as db:
        return {r["id"]: dict(r) for r in db.execute("SELECT * FROM mcp_servers ORDER BY rowid").fetchall()}


def _save(mcp_id: str, **values: Any) -> None:
    """Um MCP que já vem pronto só ganha linha quando a pessoa mexe nele."""
    with connect() as db:
        db.execute("INSERT INTO mcp_servers (id, created_at) VALUES (?, ?) ON CONFLICT(id) DO NOTHING", (mcp_id, iso(now())))
        db.execute(f"UPDATE mcp_servers SET {', '.join(f'{k} = ?' for k in values)} WHERE id = ?", (*values.values(), mcp_id))  # noqa: S608 - nomes fixos


def _entry(mcp_id: str, row: dict[str, Any] | None) -> dict[str, Any]:
    """O MCP como o resto do módulo usa: pronto ou da pessoa, no mesmo formato."""
    ready = READY.get(mcp_id)
    assert ready or row
    seen = json.loads(row["tools"]) if row else []
    if ready:
        return {"id": mcp_id, "kind": "own" if ready.tools else "ready", "name": ready.name, "about": ready.about, "command": list(ready.command),
                "url": "", "env": [], "commands": ready.commands, "enabled": bool(row["enabled"]) if row else ready.enabled,
                "error": row["error"] if row else "", "missing": ready.missing(),
                "tools": [{"name": t.name, "description": t.description} for t in ready.tools] or seen}
    assert row
    return {"id": mcp_id, "kind": "custom", "name": row["name"], "about": row["about"], "command": json.loads(row["command"]), "url": row["url"],
            "env": json.loads(row["env"]), "commands": True, "enabled": bool(row["enabled"]), "error": row["error"], "missing": None, "tools": seen}


def entries() -> list[dict[str, Any]]:
    rows = _rows()
    return [*(_entry(i, rows.get(i)) for i in READY), *(_entry(i, r) for i, r in rows.items() if i not in READY)]


def _find(mcp_id: str) -> dict[str, Any]:
    row = _rows().get(mcp_id)
    if row is None and mcp_id not in READY:
        raise McpsError(404, "MCP não encontrado.")
    return _entry(mcp_id, row)


# --- Tela ------------------------------------------------------------------------------

_checking: set[str] = set()
_lock = threading.Lock()


def _shown(e: dict[str, Any]) -> dict[str, Any]:
    state = "checking" if e["id"] in _checking else "on" if e["enabled"] else "off"
    return {"id": e["id"], "name": e["name"], "about": e["about"], "kind": e["kind"], "state": state, "error": e["error"] or None,
            "missing": e["missing"], "commands": e["commands"], "run": e["url"] or " ".join(e["command"]), "env": e["env"],
            "tools": [{"name": t["name"], "description": str(t.get("description") or "")[:300]} for t in e["tools"]]}


def listing() -> dict[str, Any]:
    neurix = neurix_service.status()
    return {"servers": [_shown(e) for e in entries()], "canAdd": commands_allowed(),
            "neurix": {"available": neurix["available"], "reason": neurix["reason"]}}


def choices() -> list[dict[str, Any]]:
    """Os ligados, para o formulário do plano."""
    return [{"id": e["id"], "name": e["name"], "commands": e["commands"]} for e in entries() if e["enabled"]]


def commands_allowed() -> bool:
    """Um MCP de fora é um programa rodando no PC: segue a mesma chave do terminal do modo Ant."""
    try:
        return load_settings().ant.allow_commands
    except ConfigError:
        return False


def _need_commands() -> None:
    if not commands_allowed():
        raise McpsError(403, "Os comandos do modo Ant estão desligados no config.toml do PC ([ant] allow_commands).")


def switch(device_id: str, mcp_id: str, on: bool) -> dict[str, Any]:
    e = _find(mcp_id)
    if not on:
        _save(mcp_id, enabled=0, error="")
    elif e["missing"]:
        raise McpsError(409, e["missing"])
    elif e["kind"] == "own":
        _save(mcp_id, enabled=1, error="")
    else:
        _need_commands()
        _check(e)
    history_service.record(device_id, f"MCP: {'ligar' if on else 'desligar'} {e['name']}", "completed")
    return _shown(_find(mcp_id))


def _open(e: dict[str, Any], stopped: Callable[[], bool] = client.never) -> client._Client:
    if e["url"]:
        opened: client._Client = client.HttpClient(e["url"], e["env"][0] if e["env"] else "", stopped)
    else:
        opened = client.StdioClient(e["command"], e["env"], data_dir() / "mcp" / e["id"], stopped)
    try:
        opened.start()
    except BaseException:
        opened.close()
        raise
    return opened


def _check(e: dict[str, Any]) -> None:
    """Abre, pergunta as ferramentas e liga. Em segundo plano: a primeira vez pode baixar o pacote."""
    with _lock:
        if e["id"] in _checking:
            return
        if _checking:
            raise McpsError(409, "Outro MCP está sendo testado. Espere terminar.")
        _checking.add(e["id"])

    def work() -> None:
        try:
            opened = _open(e)
            try:
                found = opened.tools()
            finally:
                opened.close()
            if not found:
                raise client.McpError("Ele abriu, mas não oferece nenhuma ferramenta.")
            tools = [{"name": t["name"], "description": str(t.get("description") or "")[:2000],
                      "schema": t["inputSchema"] if isinstance(t.get("inputSchema"), dict) else {"type": "object", "properties": {}},
                      "reads": bool((t.get("annotations") or {}).get("readOnlyHint"))} for t in found]
            values = {"tools": json.dumps(tools, ensure_ascii=False), "enabled": 1, "error": ""}
        except client.McpError as err:
            values = {"enabled": 0, "error": str(err)[:500]}
        except Exception as err:  # noqa: BLE001 - o teste não pode ficar preso em "testando"
            values = {"enabled": 0, "error": f"Erro inesperado: {type(err).__name__}"}
        try:
            if e["id"] in READY or e["id"] in _rows():  # pode ter sido apagado no meio
                _save(e["id"], **values)
        finally:
            _checking.discard(e["id"])

    try:
        threading.Thread(target=work, name="mcp-teste", daemon=True).start()
    except BaseException:
        _checking.discard(e["id"])
        raise


def split_command(text: str) -> list[str]:
    """Separa por espaços, respeitando aspas. Não passa por shell; `\\` é só parte do caminho."""
    if text.count('"') % 2:
        raise McpsError(422, "Falta fechar as aspas no comando.")
    parts = [m[1] if m[1] is not None else m[0] for m in re.finditer(r'"([^"]*)"|\S+', text.strip())]
    # npx.cmd é aberto pelo cmd.exe, que trataria estes sinais como comandos.
    if not parts or any(re.search(r'[&|<>^%!"\x00-\x1f]', p) for p in parts):
        raise McpsError(422, "O comando não pode ter & | < > ^ % ! nem aspas no meio de uma palavra.")
    return parts


def _check_url(url: str) -> str:
    try:
        parts = urlsplit(url)
        _ = parts.port
    except ValueError:
        raise McpsError(422, "Endereço inválido.") from None
    if parts.scheme not in ("http", "https") or not parts.hostname or "@" in parts.netloc or any(c.isspace() for c in url):
        raise McpsError(422, "Use um endereço http:// ou https://, sem usuário e senha.")
    if parts.scheme == "http" and parts.hostname not in ("127.0.0.1", "localhost", "::1"):
        raise McpsError(422, "Fora deste PC, o endereço precisa ser https://.")
    return url


def add(device_id: str, name: str, about: str, command: str, url: str, env: list[str]) -> dict[str, Any]:
    _need_commands()
    if bool(command.strip()) == bool(url.strip()):
        raise McpsError(422, "Diga o comando ou o endereço, um dos dois.")
    if any(n.upper().startswith("PARADGMA_") for n in env):
        raise McpsError(422, "As variáveis PARADGMA_ são do Paradgma e não vão para outros programas.")
    if url.strip() and len(env) > 1:
        raise McpsError(422, "Um endereço usa só uma variável: a do token.")
    mcp_id = NAME.sub("-", name.strip().lower()).strip("-")[:30]
    rows = _rows()
    if not mcp_id:
        raise McpsError(422, "O nome precisa ter letras ou números.")
    if mcp_id in READY or mcp_id in rows or mcp_id == "neurix":
        raise McpsError(409, "Já existe um MCP com esse nome.")
    if sum(i not in READY for i in rows) >= MAX_CUSTOM:
        raise McpsError(409, f"O limite é {MAX_CUSTOM} MCPs acrescentados.")
    values = (json.dumps(split_command(command) if command.strip() else [], ensure_ascii=False), _check_url(url.strip()) if url.strip() else "")
    try:
        with connect() as db:
            db.execute("INSERT INTO mcp_servers (id, name, about, command, url, env, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                       (mcp_id, name.strip(), about.strip(), *values, json.dumps(env), iso(now())))
    except IntegrityError:
        raise McpsError(409, "Já existe um MCP com esse nome.") from None
    history_service.record(device_id, f"MCP: acrescentar {name.strip()}", "completed")
    try:
        _check(_find(mcp_id))
    except McpsError:
        pass  # outro teste em andamento: fica desligado, e a pessoa liga depois
    return _shown(_find(mcp_id))


def remove(device_id: str, mcp_id: str) -> None:
    e = _find(mcp_id)
    if mcp_id in READY:
        raise McpsError(409, "Esse já vem com o Paradgma: dá para desligar, não apagar.")
    with connect() as db:
        db.execute("DELETE FROM mcp_servers WHERE id = ?", (mcp_id,))
    history_service.record(device_id, f"MCP: apagar {e['name']}", "completed")


# --- O Hub de uma tarefa ----------------------------------------------------------------------

@dataclass(frozen=True)
class HubTool:
    name: str
    description: str
    schema: dict[str, Any]
    reads: bool
    server: str
    original: str


class Hub:
    """Os MCPs ligados que valem para um worker, durante UMA tarefa."""

    def __init__(self, level: str, wanted: list[str] | None, who: str, stopped: Callable[[], bool]) -> None:
        self.who, self._stopped = who, stopped
        self._entries = {e["id"]: e for e in entries() if e["enabled"] and (wanted is None or e["id"] in wanted)
                         and (not e["commands"] or level in COMMAND_LEVELS) and (e["kind"] == "own" or commands_allowed())}
        self._open: dict[str, client._Client] = {}
        self._lock = threading.Lock()
        self._closed = False
        self.tools: dict[str, HubTool] = {}
        for e in self._entries.values():
            if e["kind"] == "own":
                for t in READY[e["id"]].tools:
                    schema = {"type": "object", "properties": t.properties, "required": list(t.required)}
                    self.tools[t.name] = HubTool(t.name, t.description, schema, t.reads, e["id"], t.name)
                continue
            for t in e["tools"]:
                # Até 50 letras: os programas põem um prefixo e o limite deles é 64.
                name = NAME.sub("_", t["name"] if t["name"].startswith((f"{e['id']}_", f"{e['id']}-")) else f"{e['id']}_{t['name']}")[:50]
                if name not in self.tools:
                    self.tools[name] = HubTool(name, t["description"], t["schema"], t["reads"], e["id"], t["name"])

    def names(self) -> list[str]:
        return [f"{e['name']}: {e['about']}{READY[e['id']].hint if e['id'] in READY else ''}" for e in self._entries.values()]

    def call(self, name: str, args: dict[str, Any]) -> tuple[str, bool]:
        tool = self.tools[name]
        e = self._entries[tool.server]
        try:
            if e["kind"] == "own":
                text = next(t for t in READY[e["id"]].tools if t.name == name).run(self.who, **args)
            else:
                text = self._client(e).call(tool.original, args)
        except builtin.ToolFail as err:
            return f"Erro: {err}", False
        except client.McpError as err:
            return f"Erro: {err}", False
        return (text if len(text) <= MAX_ANSWER else text[:MAX_ANSWER] + "\n… (cortado)"), True

    def _client(self, e: dict[str, Any]) -> client._Client:
        with self._lock:
            if self._closed:
                raise client.McpError("A tarefa já terminou.")
            if e["id"] not in self._open:
                self._open[e["id"]] = _open(e, self._stopped)
            return self._open[e["id"]]

    def close(self) -> None:
        with self._lock:
            self._closed = True
            for opened in self._open.values():
                opened.close()
            self._open = {}
