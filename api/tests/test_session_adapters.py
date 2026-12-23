"""Handshake, negociação e banner. Respostas copiadas dos programas reais (sem dados pessoais)."""

import json
import threading
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from websockets.sync.server import ServerConnection, serve

from app.services import agents_service as a
from app.services import session_adapters as s
from tests.conftest import ORIGIN

SID = "66431122-0000-4000-8000-5b72fbd2086f"
SID2 = "77431122-0000-4000-8000-5b72fbd2086f"


def caps(banner: dict) -> set[str]:
    return {c["id"] for c in banner["capabilities"] if c["ok"]}


def cli(monkeypatch: pytest.MonkeyPatch, answers: dict[str, Any]) -> list[str]:
    calls: list[str] = []

    def run(args: list[str]) -> str | None:
        key = " ".join(args[1:])
        calls.append(key)
        value = answers.get(key)
        return value if value is None or isinstance(value, str) else json.dumps(value)

    monkeypatch.setattr(a, "which", lambda name: f"C:\\bin\\{name}.exe")
    monkeypatch.setattr(a, "run", run)
    return calls


# --- Claude Code -----------------------------------------------------------------

def reply(mid: str, output: int, model: str = "claude-opus-5-6", **extra: Any) -> dict:
    usage = {"input_tokens": 1000, "cache_creation_input_tokens": 3000, "cache_read_input_tokens": 100_000,
             "cache_creation": {"ephemeral_1h_input_tokens": 2000, "ephemeral_5m_input_tokens": 1000},
             "output_tokens": output, "speed": "standard"}
    return {"type": "assistant", "message": {"id": mid, "model": model, "usage": usage, "content": "segredo"}, **extra}


def transcript(tmp_path: Path, *events: dict, sid: str = SID) -> Path:
    folder = tmp_path / "claude" / "projects" / "C--projeto"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{sid}.jsonl"
    with path.open("a", encoding="utf-8", newline="\n") as f:
        f.writelines(json.dumps(e) + "\n" for e in events)
    return path


def test_claude_banner(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    cli(monkeypatch, {"agents --json": [{"sessionId": SID, "status": "busy", "name": "segredo", "cwd": "C:\\segredo"}]})
    path = transcript(tmp_path, {"type": "permission-mode", "permissionMode": "acceptEdits"},
                      reply("m1", 10), reply("m1", 500))  # mesma resposta em duas linhas
    (tmp_path / "claude" / "settings.json").write_text('{"permissions":{"allow":["a","b"],"deny":["c"]},"hooks":{"Stop":[]}}')
    b = s.session_banner("claude_code")
    assert (b["state"], b["sessionId"], b["model"]) == ("streaming", SID, "claude-opus-5-6")
    assert b["permission"] == {"id": "accept_edits", "native": "acceptEdits"}
    assert b["context"] == {"used": 104_500, "limit": 1_000_000}
    # 1000×4 + 1000×5 + 2000×8 + 100000×0,20 + 500×20, por milhão
    assert b["cost"] == {"usd": pytest.approx(0.055), "kind": "estimated"}
    assert caps(b) == set(s.WANTED) - {"sandbox"}
    assert [e["value"] for e in b["extras"]] == ["2 permitir · 0 perguntar · 1 negar", "1"]
    assert "segredo" not in json.dumps(b)

    # Só o que foi acrescentado é lido; linha pela metade espera a próxima vez.
    transcript(tmp_path, {"type": "permission-mode", "permissionMode": "plan"})
    with path.open("a", encoding="utf-8") as f:
        f.write('{"type":"permission-mode","permissionMode":"au')
    assert s.session_banner("claude_code")["permission"]["id"] == "plan"
    with path.open("a", encoding="utf-8") as f:
        f.write('to"}\n')
    assert s.session_banner("claude_code")["permission"]["id"] == "auto"


def test_claude_unknown_price_hides_cost(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    cli(monkeypatch, {"agents --json": [{"sessionId": SID, "status": "idle"}]})
    transcript(tmp_path, reply("m1", 1), reply("m2", 1, model="claude-novo-9"))
    b = s.session_banner("claude_code")
    assert b["cost"] is None and "cost" not in caps(b) and b["tokens"]["output"] == 2


@pytest.mark.parametrize(("session", "state"), [
    ({"status": "waiting", "waitingFor": "permission prompt"}, "awaiting_approval"),
    ({"status": "waiting", "waitingFor": "input needed"}, "awaiting_input"),
    ({"status": "idle"}, "idle"), ({"state": "working"}, "streaming"), ({"state": "blocked"}, "awaiting_input"),
])
def test_claude_states(session: dict, state: str) -> None:
    assert s._claude_state(session) == state


def test_claude_picks_session_that_needs_attention(monkeypatch: pytest.MonkeyPatch) -> None:
    cli(monkeypatch, {"agents --json": [
        {"sessionId": SID, "status": "busy", "startedAt": 2},
        {"sessionId": SID2, "status": "waiting", "waitingFor": "permission prompt", "startedAt": 1},
        {"sessionId": "../../fora", "status": "waiting"},
    ]})
    b = s.session_banner("claude_code")
    assert b["sessionId"] == SID2 and len(b["sessions"]) == 2
    assert s.session_banner("claude_code", SID)["sessionId"] == SID


def test_claude_windows() -> None:
    assert s.claude_window("claude-sonnet-4-6") == s.claude_window("claude-opus-4-5-20251101") == 200_000
    assert s.claude_window("claude-sonnet-4-6", "claude-sonnet-4-6[1m]") == 1_000_000
    assert s.claude_window("claude-opus-4-7") == s.claude_window("claude-haiku-5-5") == 1_000_000


# --- Codex -------------------------------------------------------------------------

class FakeCodex:
    def __init__(self, tmp_path: Path) -> None:
        self.methods: list[str] = []
        self.speaks = True
        self.status: dict = {"type": "active", "activeFlags": ["waitingOnApproval"]}
        self.loaded = [SID]
        self.log = tmp_path / f"rollout-2026-{SID}.jsonl"
        self.server = serve(self.handle, "127.0.0.1", 0)
        self.url = "ws://127.0.0.1:%d" % self.server.socket.getsockname()[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def handle(self, ws: ServerConnection) -> None:
        ready = False
        for raw in ws:
            msg = json.loads(raw)
            self.methods.append(msg["method"])
            if msg["method"] == "initialized":
                ready = True
                continue
            if not self.speaks:
                ws.send(json.dumps({"id": msg["id"], "error": {"code": -1, "message": "?"}}))
                continue
            if msg["method"] != "initialize" and not ready:
                ws.send(json.dumps({"id": msg["id"], "error": {"code": -32600, "message": "Not initialized"}}))
                continue
            # Avisos e pedidos do servidor no meio não podem confundir a resposta.
            ws.send(json.dumps({"method": "remoteControl/status/changed", "params": {}}))
            ws.send(json.dumps({"id": msg["id"], "method": "item/commandExecution/requestApproval", "params": {}}))
            thread = {"id": SID, "model": "gpt-6.3-astra", "status": self.status, "path": str(self.log), "preview": "segredo"}
            ws.send(json.dumps({"id": msg["id"], "result": {
                "initialize": {"userAgent": "paradgma/0.180.0 (Windows)"},
                "thread/loaded/list": {"data": self.loaded},
                "thread/read": {"thread": thread},
                "thread/list": {"data": [{**thread, "status": {"type": "notLoaded"}}]},
                "config/read": {"config": {"approval_policy": None, "sandbox_mode": "read-only"}},
            }[msg["method"]]}))


@pytest.fixture
def codex(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[FakeCodex]:
    fake = FakeCodex(tmp_path)
    monkeypatch.setattr(a, "server_urls", lambda: {"codex": fake.url})
    yield fake
    fake.server.shutdown()


def test_codex_handshake_and_banner(codex: FakeCodex) -> None:
    b = s.session_banner("codex")
    assert codex.methods[:2] == ["initialize", "initialized"]
    assert not {"thread/resume", "thread/start", "turn/start"} & set(codex.methods)  # só leitura
    assert (b["state"], b["version"], b["model"]) == ("awaiting_approval", "0.180.0", "gpt-6.3-astra")
    assert b["sandbox"]["id"] == "read_only" and b["permission"] is None  # sem registro: só o config
    assert "context" not in caps(b)

    usage = {"input_tokens": 1200, "cached_input_tokens": 200, "output_tokens": 30, "total_tokens": 1230}
    codex.log.write_text("".join(json.dumps(e) + "\n" for e in (
        {"type": "turn_context", "payload": {"approval_policy": "on-request", "model": "gpt-6.3-astra",
                                             "sandbox_policy": {"type": "workspace-write", "network_access": False}}},
        {"type": "event_msg", "payload": {"type": "token_count", "info": {
            "total_token_usage": usage, "last_token_usage": usage, "model_context_window": 121_600}}},
    )), encoding="utf-8")
    b = s.session_banner("codex")
    assert b["permission"] == {"id": "ask", "native": "on-request"}
    assert b["sandbox"] == {"id": "workspace_write", "native": "workspace-write", "network": False}
    assert b["context"] == {"used": 1230, "limit": 121_600}
    assert b["tokens"] == {"input": 1000, "cached": 200, "output": 30}
    assert b["cost"] is None and caps(b) == set(s.WANTED) - {"cost"}
    assert "segredo" not in json.dumps(b)


def test_codex_without_open_session_shows_the_last(codex: FakeCodex) -> None:
    codex.loaded = []
    b = s.session_banner("codex")
    assert b["state"] == "idle" and b["sessionId"] == SID and "última" in b["note"]


def test_codex_reads_only_session_logs_of_this_pc(tmp_path: Path) -> None:
    other = tmp_path / "outro.jsonl"
    other.write_text('{"type":"turn_context","payload":{"model":"x"}}\n')
    assert s._codex_log({"path": str(other)}, "ws://127.0.0.1:1") == {}
    good = tmp_path / "rollout-1.jsonl"
    good.write_text('{"type":"turn_context","payload":{"model":"x"}}\n')
    assert s._codex_log({"path": str(good)}, "ws://127.0.0.1:1")["turn"]["model"] == "x"
    assert s._codex_log({"path": str(good)}, "ws://100.64.0.1:1") == {}


def test_connect_requires_handshake(paired: TestClient, codex: FakeCodex, monkeypatch: pytest.MonkeyPatch) -> None:
    """Porta aberta que não fala o protocolo não conecta nem é salva."""
    saved: list[str] = []
    monkeypatch.setattr(a, "probe", lambda integration_id, url: True)
    monkeypatch.setattr(a, "_save", lambda integration_id, url: saved.append(url) or a._base(integration_id))
    codex.speaks = False
    r = paired.post("/api/integrations/codex/connect", json={"url": codex.url}, headers=ORIGIN)
    assert r.status_code == 409 and "initialize" in r.json()["detail"] and saved == []
    codex.speaks = True
    assert paired.post("/api/integrations/codex/connect", json={"url": codex.url}, headers=ORIGIN).status_code == 200
    assert saved == [codex.url]


def test_reconnecting_then_offline(codex: FakeCodex, monkeypatch: pytest.MonkeyPatch) -> None:
    assert s.session_banner("codex")["state"] == "awaiting_approval"
    codex.speaks = False
    b = s.session_banner("codex")
    assert b["state"] == "reconnecting" and b["sessionId"] == SID  # mantém o último banner
    monkeypatch.setattr(s, "RECONNECT_SECONDS", -1)
    b = s.session_banner("codex")
    assert b["state"] == "offline" and b["sessionId"] is None
    codex.speaks = True
    assert s.session_banner("codex")["state"] == "awaiting_approval"


# --- OpenCode ------------------------------------------------------------------------

OC = "http://127.0.0.1:28894"
OC_SID = "ses_d742544a4ffdlX9QNdM2ZHc75u"


def opencode_answers(**session: Any) -> dict[str, Any]:
    data = {"id": OC_SID, "agent": "build", "model": {"id": "deepseek", "providerID": "opencode"}, "cost": 0.1234,
            "tokens": {"input": 10, "output": 5, "reasoning": 2, "cache": {"read": 7, "write": 0}},
            "time": {"updated": 1}, "title": "segredo", "location": {"directory": "C:\\segredo"}, **session}
    allow, plan = {"action": "*", "resource": "*", "effect": "allow"}, {"action": "edit", "resource": "*", "effect": "deny"}
    return {
        "service status": OC, "api GET /api/session?limit=8": {"data": [data]},
        "api GET /api/session/active": {"data": {OC_SID: {}}}, "api GET /api/permission/request": {"data": []},
        "api GET /api/agent": {"data": [{"id": "build", "permissions": [allow]}, {"id": "plan", "permissions": [allow, plan]}]},
        "api GET /api/info": {"version": "2.6.4"},
        f"api GET /api/experimental/session/{OC_SID}/context/usage": {"data": {"window": {"measured": 76, "limit": 200}}},
    }


def test_opencode_banner_uses_its_own_cli(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = cli(monkeypatch, opencode_answers())
    b = s.session_banner("opencode")
    assert (b["state"], b["version"], b["model"]) == ("streaming", "2.6.4", "opencode/deepseek")
    assert b["permission"]["id"] == "bypass" and b["sandbox"] is None
    assert b["context"] == {"used": 76, "limit": 200} and b["cost"] == {"usd": 0.1234, "kind": "reported"}
    assert b["tokens"] == {"input": 10, "cached": 7, "output": 7} and "segredo" not in json.dumps(b)
    calls.clear()
    s.session_banner("opencode")
    assert sum(c.startswith("api") for c in calls) == 3  # o que não mudou não é relido


def test_opencode_plan_approval_and_missing_route(monkeypatch: pytest.MonkeyPatch) -> None:
    answers = opencode_answers(agent="plan")
    answers["api GET /api/permission/request"] = {"data": [{"sessionID": OC_SID}]}
    del answers[f"api GET /api/experimental/session/{OC_SID}/context/usage"]
    cli(monkeypatch, answers)
    b = s.session_banner("opencode")
    assert b["state"] == "awaiting_approval" and b["permission"]["id"] == "plan"
    assert b["context"] is None and "context" not in caps(b)


@pytest.mark.parametrize(("rules", "mode"), [
    ([("*", "ask")], "ask"), ([("*", "ask"), ("edit", "allow")], "accept_edits"),
    ([("*", "allow"), ("bash", "ask")], "accept_edits"), ([("*", "deny")], "deny"), ([("*", "allow")], "bypass"),
])
def test_opencode_permission(rules: list, mode: str) -> None:
    assert s._opencode_permission("build", [{"action": x, "resource": "*", "effect": e} for x, e in rules])["id"] == mode


def test_opencode_password(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(a, "which", lambda name: None)
    sent: list[tuple[str, str | None]] = []

    def locked(url: str, password: str | None = None) -> Any:
        sent.append((url, password))
        raise s.Locked("senha")

    monkeypatch.setattr(s, "get_json", locked)
    monkeypatch.setenv("OPENCODE_SERVER_PASSWORD", "abc")
    monkeypatch.setattr(a, "server_urls", lambda: {"opencode": "http://127.0.0.1:4096"})
    assert s.session_banner("opencode")["state"] == "locked" and {p for _, p in sent} == {"abc"}
    sent.clear()
    monkeypatch.setattr(a, "server_urls", lambda: {"opencode": "http://100.64.0.1:4096"})
    s.session_banner("opencode")
    assert {p for _, p in sent} == {None}  # a senha não sai do PC


# --- Ollama e rota -----------------------------------------------------------------------

def test_ollama_banner(monkeypatch: pytest.MonkeyPatch) -> None:
    models: list[dict] = []
    monkeypatch.setattr(a, "server_urls", dict)
    monkeypatch.setattr(s, "get_json", lambda url, password=None: {"version": "0.40.12"} if url.endswith("version") else {"models": models})
    assert s.session_banner("ollama")["state"] == "no_session"
    models.append({"name": "qwen3:4b", "size": 100, "size_vram": 50, "context_length": 4096,
                   "details": {"parameter_size": "4.0B", "quantization_level": "Q4_K_M"}})
    b = s.session_banner("ollama")
    assert (b["state"], b["model"], b["context"]) == ("ready", "qwen3:4b", {"used": None, "limit": 4096})
    assert b["cost"]["kind"] == "local" and caps(b) == {"model", "context", "cost"}
    assert [e["value"] for e in b["extras"]] == ["4.0B", "Q4_K_M", "50%"]


def test_route(client: TestClient, paired: TestClient) -> None:
    assert paired.get("/api/integrations/claude_code/session").json()["state"] == "offline"
    assert paired.get("/api/integrations/python/session").status_code == 404
    assert paired.get("/api/integrations/codex/session?session=../x").status_code == 422
    paired.cookies.clear()
    assert client.get("/api/integrations/codex/session").status_code == 401
