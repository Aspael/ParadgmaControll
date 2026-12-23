"""Handshake e banner da sessão: um adaptador por programa de IA.

Conectar não é só abrir a porta. O adaptador se apresenta, pergunta quem está do
outro lado e NEGOCIA: o Paradgma pede WANTED e o adaptador diz o que aquele
programa sabe informar. O que ele não informa fica como indisponível, com o
motivo; nada é estimado em silêncio.

Tudo aqui é só LEITURA: nenhum adaptador envia prompt, retoma sessão ou responde
aprovação. Do PC saem o ID da sessão e números; nunca textos, títulos ou pastas.

- Claude Code: `claude agents --json` (estado) + o registro local da sessão
  (modelo, modo de permissão, tokens) + a contagem de regras e hooks.
- Codex: app-server por WebSocket (`initialize` → `initialized`) + o registro da
  sessão (aprovação, sandbox, tokens). Sandbox é um conceito dele.
- OpenCode: `opencode api` (usa o login do próprio programa) ou HTTP com a senha
  de OPENCODE_SERVER_PASSWORD. As permissões vêm das regras do agente.
- Ollama: modelos carregados. Não tem sessão, permissão nem sandbox.
"""

from __future__ import annotations

import base64
import json
import os
import re
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from app import __version__
from app.services import agents_service

WANTED = ("session", "model", "permission", "sandbox", "context", "cost", "state", "approval")
RECONNECT_SECONDS = 60   # depois disso, "reconectando" vira "sem conexão"
MAX_REPLY = 8 * 1024 * 1024
MAX_SESSIONS = 8
_ID = re.compile(r"^[A-Za-z0-9_\-]{8,80}$")


class HandshakeError(Exception):
    """O programa não respondeu como esperado: a mensagem vai para o usuário."""


class Locked(HandshakeError):
    """Está no ar, mas exige uma senha que o Paradgma não tem."""


def _cap(ok: bool, note: str | None = None) -> dict:
    return {"ok": ok, "note": note}


def _banner(integration_id: str, protocol: str, version: str | None, **values: Any) -> dict:
    """Formato único que a tela entende, igual para todos os programas."""
    base: dict[str, Any] = {
        "id": integration_id, "protocol": protocol, "version": version, "state": "idle",
        "sessionId": None, "sessions": [], "model": None, "permission": None, "sandbox": None,
        "context": None, "cost": None, "tokens": None, "extras": [], "note": None,
        "capabilities": {}, "pollSeconds": 5,
    }
    base.update(values)
    base["capabilities"] = [{"id": c, **base["capabilities"].get(c, _cap(False))} for c in WANTED]
    return base


def _choose(sessions: list[dict], wanted: str | None) -> dict | None:
    """A sessão pedida ou a que mais precisa de atenção (a lista já vem da mais recente)."""
    order = {"awaiting_approval": 0, "awaiting_input": 1, "streaming": 2}
    chosen = next((s for s in sessions if s["id"] == wanted), None)
    return chosen or min(sessions, key=lambda s: order.get(s["state"], 3), default=None)


def _public(sessions: list[dict]) -> list[dict]:
    return [{"id": s["id"], "state": s["state"]} for s in sessions]


# --- Registro de sessão em disco (JSONL) ----------------------------------------

class Journal:
    """Lê só o que foi acrescentado desde a última vez (os arquivos têm vários MB)."""

    def __init__(self, path: Path, on_event: Callable[[dict, dict], None], keys: tuple[bytes, ...]) -> None:
        self.path, self.on_event, self.keys = path, on_event, keys
        self.offset = 0
        self.data: dict = {}

    def update(self) -> dict:
        if self.path.stat().st_size < self.offset:  # arquivo refeito
            self.offset, self.data = 0, {}
        with self.path.open("rb") as f:
            f.seek(self.offset)
            for line in f:
                if not line.endswith(b"\n"):
                    break  # ainda sendo escrita
                self.offset += len(line)
                if not any(k in line for k in self.keys):
                    continue
                try:
                    event = json.loads(line)
                except ValueError:
                    continue
                if isinstance(event, dict):
                    self.on_event(self.data, event)
        return self.data


_journals: dict[str, Journal] = {}


def _journal(path: Path, on_event: Callable[[dict, dict], None], keys: tuple[bytes, ...]) -> dict:
    journal = _journals.get(str(path))
    if journal is None:
        if len(_journals) >= 32:
            _journals.clear()
        journal = _journals[str(path)] = Journal(path, on_event, keys)
    try:
        return journal.update()
    except OSError:
        return {}


# --- Claude Code -----------------------------------------------------------------

# US$ por milhão de tokens: entrada, cache 5 min, cache 1 h, cache lido, saída.
# platform.claude.com/docs/en/about-claude/pricing, conferido em 23/12/2026.
CLAUDE_PRICES: dict[str, tuple[float, float, float, float, float]] = {
    "claude-fable-5-2": (8, 10, 16, 0.20, 40),
    "claude-fable-5-1": (10, 12.5, 20, 0.25, 50),
    "claude-fable-5": (10, 12.5, 20, 1, 50),
    "claude-opus-5-6": (4, 5, 8, 0.20, 20),
    "claude-opus-5-5": (4, 5, 8, 0.20, 20),
    "claude-opus-5": (5, 6.25, 10, 0.50, 25),
    "claude-opus-4-8": (5, 6.25, 10, 0.50, 25),
    "claude-opus-4-7": (5, 6.25, 10, 0.50, 25),
    "claude-opus-4-6": (5, 6.25, 10, 0.50, 25),
    "claude-opus-4-5": (5, 6.25, 10, 0.50, 25),
    "claude-sonnet-5-6": (2, 2.5, 4, 0.10, 10),
    "claude-sonnet-5-5": (2, 2.5, 4, 0.10, 10),
    "claude-sonnet-5": (2, 2.5, 4, 0.20, 10),
    "claude-sonnet-4-6": (3, 3.75, 6, 0.30, 15),
    "claude-sonnet-4-5": (3, 3.75, 6, 0.30, 15),
    "claude-haiku-5-5": (0.10, 0.125, 0.20, 0.01, 0.50),
    "claude-haiku-4-5": (1, 1.25, 2, 0.10, 5),
}
CLAUDE_MODES = {
    "default": "ask", "manual": "ask", "acceptEdits": "accept_edits", "plan": "plan",
    "auto": "auto", "dontAsk": "deny", "bypassPermissions": "bypass",
}
_CLAUDE_200K = re.compile(r"^claude-(3|(opus|sonnet)-4(-[0-6])?$|haiku-4)")


def _claude_name(model: str) -> str:
    return re.sub(r"(\[1m\]|-\d{8})+$", "", model)


def claude_price(model: str, usage: dict) -> float | None:
    """Preço de API de uma resposta, ou None se o modelo não está na tabela."""
    price = CLAUDE_PRICES.get(_claude_name(model))
    if price is None or usage.get("speed", "standard") != "standard":
        return None
    fresh, read = usage.get("input_tokens") or 0, usage.get("cache_read_input_tokens") or 0
    written = usage.get("cache_creation_input_tokens") or 0
    hour = (usage.get("cache_creation") or {}).get("ephemeral_1h_input_tokens") or 0
    parts = (fresh, max(0, written - hour), hour, read, usage.get("output_tokens") or 0)
    factor = 5 if _claude_name(model) == "claude-haiku-5-5" and fresh + read + written > 100_000 else 1
    return factor * sum(n * p for n, p in zip(parts, price, strict=True)) / 1_000_000


def claude_window(model: str, requested: str = "") -> int:
    if "[1m]" in model or "[1m]" in requested:
        return 1_000_000
    return 200_000 if _CLAUDE_200K.match(_claude_name(model)) else 1_000_000


def _claude_event(data: dict, event: dict) -> None:
    if event.get("type") == "permission-mode":
        data["mode"] = event.get("permissionMode")
        return
    message = event.get("message")
    if event.get("type") != "assistant" or not isinstance(message, dict):
        return
    usage, model = message.get("usage"), str(message.get("model") or "")
    if not isinstance(usage, dict) or not model.startswith("claude-"):
        return
    # A mesma resposta ocupa várias linhas: vale a última de cada message.id.
    totals = data.setdefault("totals", {"usd": 0.0, "input": 0, "cached": 0, "output": 0, "unpriced": 0})
    price = claude_price(model, usage)
    now = {
        "usd": price or 0.0, "unpriced": int(price is None),
        "input": (usage.get("input_tokens") or 0) + (usage.get("cache_creation_input_tokens") or 0),
        "cached": usage.get("cache_read_input_tokens") or 0, "output": usage.get("output_tokens") or 0,
    }
    seen = data.setdefault("seen", {})
    before = seen.get(message.get("id"), {})
    for key, value in now.items():
        totals[key] += value - before.get(key, 0)
    seen[message.get("id")] = now
    if not event.get("isSidechain"):
        data["model"], data["requested"] = model, str(event.get("requestedModel") or "")
        data["used"] = now["input"] + now["cached"] + now["output"]


def claude_home() -> Path:
    return Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")


def _claude_rules() -> list[dict]:
    """Quantas regras e hooks há nas configurações do usuário (só a contagem)."""
    try:
        settings = json.loads((claude_home() / "settings.json").read_text(encoding="utf-8"))
        rules = settings.get("permissions") or {}
        counts = [f"{len(rules.get(k) or [])} {label}" for k, label in
                  (("allow", "permitir"), ("ask", "perguntar"), ("deny", "negar"))]
        return [{"label": "Regras do usuário", "value": " · ".join(counts)},
                {"label": "Hooks do usuário", "value": str(len(settings.get("hooks") or {}))}]
    except (OSError, ValueError, AttributeError, TypeError):
        return []


def _claude_state(session: dict) -> str:
    if session.get("status") == "waiting":
        asks = session.get("waitingFor") in ("permission prompt", "sandbox request")
        return "awaiting_approval" if asks else "awaiting_input"
    if session.get("state") == "blocked":
        return "awaiting_input"
    return "streaming" if session.get("status") == "busy" or session.get("state") == "working" else "idle"


def claude_banner(session_id: str | None = None) -> dict:
    exe = agents_service.which("claude")
    if not exe:
        raise HandshakeError("O Claude Code não foi encontrado no PC.")
    try:
        found = json.loads(agents_service.run([exe, "agents", "--json"]) or "")
    except ValueError:
        found = None
    if not isinstance(found, list):
        raise HandshakeError("O Claude Code não informou as sessões. Atualize com: claude update")
    found = [s for s in found if isinstance(s, dict) and _ID.match(str(s.get("sessionId") or ""))]
    found.sort(key=lambda s: s.get("startedAt") or 0, reverse=True)
    sessions = [{"id": s["sessionId"], "state": _claude_state(s)} for s in found][:MAX_SESSIONS]
    chosen = _choose(sessions, session_id)
    rules = _claude_rules()
    if chosen is None:
        return _banner("claude_code", "claude agents", None, state="no_session", extras=rules,
                       note="Nenhuma sessão aberta. Abra o Claude Code no PC.",
                       capabilities={c: _cap(c != "sandbox") for c in WANTED})
    path = next((claude_home() / "projects").glob(f"*/{chosen['id']}.jsonl"), None)
    data = _journal(path, _claude_event, (b'"permission-mode"', b'"assistant"')) if path else {}
    totals, model = data.get("totals"), data.get("model")
    unread = None if data else "O registro desta sessão ainda não existe."
    priced = bool(totals) and not totals["unpriced"]
    return _banner(
        "claude_code", "claude agents", None, state=chosen["state"], sessionId=chosen["id"], sessions=_public(sessions),
        model=model,
        permission={"id": CLAUDE_MODES.get(data["mode"], "ask"), "native": data["mode"]} if data.get("mode") else None,
        context={"used": data["used"], "limit": claude_window(model, data["requested"])} if model else None,
        cost={"usd": round(totals["usd"], 4), "kind": "estimated"} if priced else None,
        tokens={k: totals[k] for k in ("input", "cached", "output")} if totals else None,
        extras=rules,
        capabilities={
            "session": _cap(True), "state": _cap(True), "approval": _cap(True),
            "model": _cap(bool(model), unread), "context": _cap(bool(model), unread),
            "permission": _cap(bool(data.get("mode")), unread),
            "cost": _cap(priced, None if priced else unread or "Há um modelo sem preço na tabela."),
            "sandbox": _cap(False, "O Claude Code usa regras de permissão."),
        },
    )


# --- Codex -------------------------------------------------------------------------

class CodexLink:
    """JSON-RPC do `codex app-server` por WebSocket, com o handshake obrigatório."""

    def __init__(self, url: str) -> None:
        from websockets.exceptions import WebSocketException
        from websockets.sync.client import connect

        self._errors = (OSError, WebSocketException, ValueError, TimeoutError)
        try:
            self._connection = connect(url, open_timeout=4, close_timeout=1, proxy=None, max_size=MAX_REPLY)
            self.ws = self._connection.__enter__()
        except self._errors:
            raise HandshakeError("O Codex não aceitou a conexão. Se ele pede um token, isso ainda não é suportado.") from None
        self._next = 0
        try:
            self.info = self.call("initialize", {
                "clientInfo": {"name": "paradgma", "title": "Paradgma", "version": __version__},
                "capabilities": {"experimentalApi": False},
            })
            self.ws.send(json.dumps({"method": "initialized"}))
        except BaseException:
            self.close()
            raise

    def call(self, method: str, params: dict) -> dict:
        self._next += 1
        deadline = time.monotonic() + 5
        try:
            self.ws.send(json.dumps({"id": self._next, "method": method, "params": params}))
            while True:
                reply = json.loads(self.ws.recv(timeout=max(0.01, deadline - time.monotonic())))
                # Avisos e pedidos do servidor (têm "method") são ignorados: aqui só se lê.
                if isinstance(reply, dict) and reply.get("id") == self._next and "method" not in reply:
                    break
        except self._errors:
            raise HandshakeError("O Codex parou de responder.") from None
        if not isinstance(reply.get("result"), dict):
            raise HandshakeError(f"O Codex recusou {method}. Atualize o Codex no PC.")
        return reply["result"]

    def close(self) -> None:
        try:
            self._connection.__exit__(None, None, None)
        except self._errors:
            pass


def _codex_event(data: dict, event: dict) -> None:
    payload = event.get("payload")
    if not isinstance(payload, dict):
        return
    if event.get("type") == "turn_context":
        data["turn"] = {k: payload.get(k) for k in ("approval_policy", "sandbox_policy", "model", "collaboration_mode")}
    elif payload.get("type") == "token_count" and isinstance(payload.get("info"), dict):
        data["usage"] = payload["info"]


def _codex_state(status: Any) -> str:
    status = status if isinstance(status, dict) else {}
    if status.get("type") == "active":
        flags = status.get("activeFlags") or []
        if "waitingOnApproval" in flags:
            return "awaiting_approval"
        return "awaiting_input" if "waitingOnUserInput" in flags else "streaming"
    return "error" if status.get("type") == "systemError" else "idle"


def _codex_permission(turn: dict) -> dict | None:
    policy = turn.get("approval_policy")
    if not policy:
        return None
    native = policy if isinstance(policy, str) else "granular"
    mode = turn.get("collaboration_mode")
    if isinstance(mode, dict) and mode.get("mode") == "plan":
        return {"id": "plan", "native": f"plan, {native}"}
    return {"id": "never" if native == "never" else "ask", "native": native}


def _codex_sandbox(policy: Any) -> dict | None:
    if isinstance(policy, str):
        policy = {"type": policy}
    if not isinstance(policy, dict) or not policy.get("type"):
        return None
    ids = {"read-only": "read_only", "workspace-write": "workspace_write", "danger-full-access": "full_access"}
    native = str(policy["type"])
    network = policy.get("network_access")
    return {"id": ids.get(native, "external"), "native": native,
            "network": native == "danger-full-access" or network is True or network == "enabled"}


def _codex_log(thread: dict, url: str) -> dict:
    """Registro da sessão, só quando o servidor é deste PC."""
    path = Path(str(thread.get("path") or ""))
    local = agents_service._is_loopback(urlsplit(url).hostname)
    if not local or not path.name.startswith("rollout-") or path.suffix != ".jsonl" or str(path).startswith("\\\\"):
        return {}
    return _journal(path, _codex_event, (b'"turn_context"', b'"token_count"'))


def codex_banner(url: str, session_id: str | None = None) -> dict:
    link = CodexLink(url)
    try:
        ids = [i for i in link.call("thread/loaded/list", {}).get("data") or [] if _ID.match(str(i))][:MAX_SESSIONS]
        threads = [link.call("thread/read", {"threadId": i}).get("thread") or {} for i in ids]
        is_open = bool(threads)
        if not threads:
            threads = [t for t in link.call("thread/list", {"limit": 1}).get("data") or [] if _ID.match(str(t.get("id")))]
        config = link.call("config/read", {"includeLayers": False, "excludeOrigins": True}).get("config") or {}
    finally:
        link.close()
    version = agents_service.version_of(str(link.info.get("userAgent") or "").partition("/")[2])
    threads.sort(key=lambda t: t.get("updatedAt") or 0, reverse=True)
    sessions = [{"id": t["id"], "state": _codex_state(t.get("status")), "thread": t} for t in threads if t.get("id")]
    chosen = _choose(sessions, session_id)
    log = _codex_log(chosen["thread"], url) if chosen else {}
    turn = log.get("turn") or {"approval_policy": config.get("approval_policy"), "sandbox_policy": config.get("sandbox_mode")}
    permission, sandbox = _codex_permission(turn), _codex_sandbox(turn.get("sandbox_policy"))
    total, last = ((log.get("usage") or {}).get(k) or {} for k in ("total_token_usage", "last_token_usage"))
    limit = (log.get("usage") or {}).get("model_context_window")
    model = turn.get("model") or (chosen["thread"].get("model") if chosen else None) or config.get("model")
    later = "Aparece depois da primeira resposta da sessão."
    note = None
    if chosen is None:
        note = "Nenhuma sessão ainda. Abra o Codex ligado a este servidor."
    elif not is_open:
        note = "Nenhuma sessão aberta: esta é a última."
    return _banner(
        "codex", "app-server", version, state=chosen["state"] if chosen else "no_session",
        sessionId=chosen["id"] if chosen else None, sessions=_public(sessions), model=model,
        permission=permission, sandbox=sandbox,
        context={"used": last.get("total_tokens") or 0, "limit": limit} if limit else None,
        tokens={"input": (total.get("input_tokens") or 0) - (total.get("cached_input_tokens") or 0),
                "cached": total.get("cached_input_tokens") or 0, "output": total.get("output_tokens") or 0} if total else None,
        note=note,
        capabilities={
            "session": _cap(True), "state": _cap(True), "approval": _cap(True),
            "model": _cap(bool(model), None if model else later),
            "permission": _cap(bool(permission), None if permission else later),
            "sandbox": _cap(bool(sandbox), None if sandbox else later),
            "context": _cap(bool(limit), None if limit else later),
            "cost": _cap(False, "O Codex informa tokens, não o valor."),
        },
    )


# --- HTTP (OpenCode e Ollama) --------------------------------------------------------

def get_json(url: str, password: str | None = None) -> Any:
    request = urllib.request.Request(url)  # noqa: S310 - endereço validado por allowed_url
    if password:
        user = os.environ.get("OPENCODE_SERVER_USERNAME") or "opencode"
        request.add_header("Authorization", "Basic " + base64.b64encode(f"{user}:{password}".encode()).decode())
    try:
        with agents_service._opener.open(request, timeout=5) as r:
            return json.loads(r.read(MAX_REPLY))
    except urllib.error.HTTPError as err:
        err.close()
        if err.code == 401:
            raise Locked("O servidor pede uma senha.") from None
        raise HandshakeError("O servidor respondeu com erro. Atualize o programa no PC.") from None
    except (OSError, ValueError):
        raise HandshakeError("O servidor não respondeu.") from None


# --- OpenCode ------------------------------------------------------------------------

_agents: dict[str, tuple[float, list]] = {}
_usage: dict[str, tuple[Any, dict]] = {}


def _opencode_reader(url: str) -> Callable[[str], Any]:
    """Serviço em segundo plano: pelo comando do OpenCode. Outro servidor: por HTTP."""
    exe = agents_service.which("opencode")
    if exe and agents_service._service_url(exe) == url:
        def by_cli(path: str) -> Any:
            try:
                return json.loads(agents_service.run([exe, "api", "GET", path]) or "")
            except ValueError:
                raise HandshakeError("O OpenCode não respondeu.") from None
        return by_cli
    # A senha só vai para um servidor deste PC, nunca pela rede.
    local = agents_service._is_loopback(urlsplit(url).hostname)
    password = os.environ.get("OPENCODE_SERVER_PASSWORD") if local else None
    return lambda path: get_json(url + path, password)


def _effect(rules: list, *actions: str) -> str:
    """Última regra geral que vale para a ação (é a que o OpenCode aplica)."""
    found = "ask"
    for rule in rules:
        if isinstance(rule, dict) and rule.get("action") in ("*", *actions) and rule.get("resource") == "*":
            found = rule.get("effect")
    return found


def _opencode_permission(agent: str, rules: list) -> dict:
    if agent == "plan":
        return {"id": "plan", "native": "agente plan"}
    edit, shell = _effect(rules, "edit"), _effect(rules, "shell", "bash")
    native = f"editar: {edit}, comandos: {shell}"
    if edit == "allow":
        return {"id": "bypass" if shell == "allow" else "accept_edits", "native": native}
    return {"id": "deny" if edit == shell == "deny" else "ask", "native": native}


def _opencode_state(session: dict, waiting: set[str], active: set[str]) -> str:
    if session["id"] in waiting:
        return "awaiting_approval"
    return "streaming" if session["id"] in active else "idle"


def opencode_banner(url: str, session_id: str | None = None) -> dict:
    read = _opencode_reader(url)
    try:
        # Em paralelo: pelo comando, cada leitura leva mais de um segundo.
        with ThreadPoolExecutor(max_workers=3) as pool:
            jobs = [pool.submit(read, p) for p in
                    (f"/api/session?limit={MAX_SESSIONS}", "/api/session/active", "/api/permission/request")]
            listed, active, pending = (j.result() for j in jobs)
        if url not in _agents or time.monotonic() - _agents[url][0] > 300:
            _agents[url] = (time.monotonic(), read("/api/agent").get("data") or [])
        agents = _agents[url][1]
        version = read("/api/info").get("version") if url not in _versions else _versions[url]
        _versions[url] = version
    except Locked:
        raise Locked(
            "O OpenCode está no ar, mas pede senha. Use Iniciar servidor aqui, ou defina OPENCODE_SERVER_PASSWORD "
            "no PC com a mesma senha e reinicie o Paradgma."
        ) from None
    except AttributeError:
        raise HandshakeError("O OpenCode respondeu em um formato desconhecido. Atualize no PC.") from None
    raw = [s for s in listed.get("data") or [] if _ID.match(str(s.get("id") or ""))]
    waiting = {p.get("sessionID") for p in pending.get("data") or []}
    busy = set(active.get("data") or {})
    sessions = [{"id": s["id"], "state": _opencode_state(s, waiting, busy), "raw": s} for s in raw]
    chosen = _choose(sessions, session_id)
    if chosen is None:
        return _banner("opencode", "HTTP /api", version, state="no_session", pollSeconds=10,
                       note="Nenhuma sessão ainda. Abra o OpenCode no PC.",
                       capabilities={c: _cap(c != "sandbox") for c in WANTED})
    session = chosen["raw"]
    stamp = (session.get("time") or {}).get("updated")
    if _usage.get(chosen["id"], (object(),))[0] != stamp:
        try:
            window = (read(f"/api/experimental/session/{chosen['id']}/context/usage").get("data") or {}).get("window") or {}
        except (HandshakeError, AttributeError):
            window = {}  # rota experimental: pode não existir nesta versão
        if len(_usage) >= 64:
            _usage.clear()
        _usage[chosen["id"]] = (stamp, window)
    window = _usage[chosen["id"]][1]
    agent = str(session.get("agent") or "build")
    rules = next((a.get("permissions") or [] for a in agents if a.get("id") == agent), [])
    tokens, model = session.get("tokens") or {}, session.get("model") or {}
    cost = session.get("cost")
    return _banner(
        "opencode", "HTTP /api", version, state=chosen["state"], sessionId=chosen["id"], sessions=_public(sessions),
        model="/".join(str(model[k]) for k in ("providerID", "id") if model.get(k)) or None,
        permission=_opencode_permission(agent, [*rules, *(session.get("permissions") or [])]),
        context={"used": window.get("measured") or 0, "limit": window["limit"]} if window.get("limit") else None,
        cost={"usd": round(cost, 4), "kind": "reported"} if isinstance(cost, (int, float)) else None,
        tokens={"input": tokens.get("input") or 0, "cached": (tokens.get("cache") or {}).get("read") or 0,
                "output": (tokens.get("output") or 0) + (tokens.get("reasoning") or 0)} if tokens else None,
        extras=[{"label": "Agente", "value": agent}], pollSeconds=10,
        capabilities={
            **{c: _cap(True) for c in ("session", "state", "approval", "permission")},
            "model": _cap(bool(model)), "cost": _cap(cost is not None),
            "context": _cap(bool(window.get("limit")), None if window.get("limit") else "Esta versão não informa."),
            "sandbox": _cap(False, "O OpenCode usa regras por agente."),
        },
    )


_versions: dict[str, str | None] = {}


# --- Ollama ----------------------------------------------------------------------------

def ollama_banner(url: str, session_id: str | None = None) -> dict:
    version, loaded = get_json(url + "/api/version"), get_json(url + "/api/ps")
    if not isinstance(version, dict) or not isinstance(loaded, dict):
        raise HandshakeError("O Ollama respondeu em um formato desconhecido.")
    models = [m for m in loaded.get("models") or [] if isinstance(m, dict)]
    first = models[0] if models else {}
    details, extras = first.get("details") or {}, []
    for label, value in (("Tamanho", details.get("parameter_size")), ("Quantização", details.get("quantization_level"))):
        if value:
            extras.append({"label": label, "value": str(value)})
    if first.get("size"):
        extras.append({"label": "Na placa de vídeo", "value": f"{round(100 * (first.get('size_vram') or 0) / first['size'])}%"})
    if len(models) > 1:
        extras.append({"label": "Modelos carregados", "value": str(len(models))})
    limit = first.get("context_length")
    none = "O Ollama só roda o modelo."
    return _banner(
        "ollama", "HTTP /api", version.get("version"), state="ready" if models else "no_session",
        model=first.get("name"), context={"used": None, "limit": limit} if limit else None,
        cost={"usd": 0, "kind": "local"}, extras=extras,
        note=None if models else "Nenhum modelo carregado. Ele carrega ao receber o primeiro pedido.",
        capabilities={
            "model": _cap(True), "context": _cap(True, "Só o limite, não o uso."), "cost": _cap(True),
            "session": _cap(False, none), "permission": _cap(False, none), "sandbox": _cap(False, none),
            "approval": _cap(False, none), "state": _cap(False, "Não informa se está respondendo."),
        },
    )


# --- Registro e reconexão -----------------------------------------------------------------

ADAPTERS: dict[str, Callable[[str, str | None], dict]] = {
    "claude_code": lambda _url, session: claude_banner(session),
    "codex": codex_banner,
    "opencode": opencode_banner,
    "ollama": ollama_banner,
}
_last: dict[str, tuple[str, float, dict]] = {}  # id → (endereço, quando, banner)
_locks = {key: threading.Lock() for key in ADAPTERS}


def _address(integration_id: str) -> str:
    """O endereço conectado ou, sem ele, o servidor local detectado."""
    if integration_id == "claude_code":
        return ""
    url = agents_service.server_urls().get(integration_id, "").strip().rstrip("/")
    if not url and integration_id == "opencode":
        exe = agents_service.which("opencode")
        url = (agents_service._service_url(exe) if exe else None) or ""
    if not url and integration_id == "ollama":
        url = agents_service.OLLAMA_DEFAULT_URL
    if not url or not agents_service.allowed_url(url, agents_service.schemes_of(integration_id)):
        raise HandshakeError("Conecte ou inicie o servidor para ver a sessão.")
    return url


def handshake(integration_id: str, url: str) -> dict:
    """Apresentação + negociação. HandshakeError se quem atende não fala o protocolo."""
    return ADAPTERS[integration_id](url, None)


def session_banner(integration_id: str, session_id: str | None = None) -> dict:
    """Banner atual. Se a conexão cair, mostra o último por um tempo como "reconectando"."""
    with _locks[integration_id]:
        url, last = "", _last.get(integration_id)
        try:
            url = _address(integration_id)
            banner = ADAPTERS[integration_id](url, session_id)
        except Locked as err:
            _last.pop(integration_id, None)
            return _banner(integration_id, "HTTP /api", None, state="locked", note=str(err), pollSeconds=15)
        except HandshakeError as err:
            if last and url in ("", last[0]) and time.monotonic() - last[1] < RECONNECT_SECONDS:
                return {**last[2], "state": "reconnecting", "note": str(err), "pollSeconds": 3}
            _last.pop(integration_id, None)
            return _banner(integration_id, "", None, state="offline", note=str(err), pollSeconds=15)
        _last[integration_id] = (url, time.monotonic(), banner)
        return banner


def reset() -> None:
    for cache in (_last, _journals, _agents, _usage, _versions):
        cache.clear()
