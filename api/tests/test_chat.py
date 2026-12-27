"""Chat: tradução dos eventos, limites de ferramentas e regras de acesso.

As linhas vieram das saídas reais (claude 2.1, codex 0.180, opencode 2.6), encurtadas.
"""

import io
import json
import sys
import time
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.services import agents_service as a
from app.services import auth_service
from app.services import chat_service as c
from app.services import session_adapters as s
from tests.conftest import ORIGIN

SID = "66431122-0000-4000-8000-5b72fbd2086f"
CLAUDE = [
    {"type": "system", "subtype": "init", "session_id": SID, "model": "claude-haiku-5-5", "tools": ["Read"]},
    {"type": "stream_event", "event": {"type": "content_block_delta", "delta": {"type": "input_json_delta", "partial_json": "{"}}},
    {"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "t1", "name": "Read", "input": {"file_path": "nota.txt"}}]}},
    {"type": "stream_event", "event": {"type": "message_stop"}},
    {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "t1", "content": "42"}]}},
    {"type": "stream_event", "event": {"type": "content_block_delta", "delta": {"type": "text_delta", "text": "É "}}},
    {"type": "stream_event", "event": {"type": "content_block_delta", "delta": {"type": "text_delta", "text": "42"}}},
    {"type": "assistant", "message": {"content": [{"type": "text", "text": "É 42"}]}},
    {"type": "stream_event", "event": {"type": "message_stop"}},
    {"type": "assistant", "parent_tool_use_id": "x", "message": {"content": [{"type": "tool_use", "id": "t9", "name": "Bash", "input": {}}]}},
    {"type": "result", "is_error": False, "total_cost_usd": 0.05, "permission_denials": [{"tool_name": "Write"}],
     "usage": {"iterations": [{"input_tokens": 2, "cache_read_input_tokens": 98, "output_tokens": 5}]},
     "modelUsage": {"claude-haiku-5-5": {"contextWindow": 1_000_000}}},
]
CODEX = [
    {"type": "thread.started", "thread_id": SID},
    {"type": "item.completed", "item": {"id": "item_0", "type": "error", "message": "aviso", "severity": "warning"}},
    {"type": "item.started", "item": {"id": "item_1", "type": "command_execution", "command": "ls", "status": "in_progress"}},
    {"type": "item.completed", "item": {"id": "item_1", "type": "command_execution", "command": "ls", "aggregated_output": "a", "status": "completed"}},
    {"type": "item.completed", "item": {"id": "item_2", "type": "agent_message", "text": "oi"}},
    {"type": "turn.completed", "usage": {"input_tokens": 1200, "cached_input_tokens": 200, "output_tokens": 30}},
]
OPENCODE = [
    {"type": "step_start", "sessionID": "ses_d5b21a90fffe", "part": {}},
    {"type": "tool_use", "sessionID": "ses_d5b21a90fffe",
     "part": {"id": "c1", "tool": "read", "state": {"status": "completed", "input": {"path": "nota.txt"}, "output": "42"}}},
    {"type": "text", "sessionID": "ses_d5b21a90fffe", "part": {"text": "42"}},
    {"type": "step_finish", "sessionID": "ses_d5b21a90fffe",
     "part": {"cost": 0, "tokens": {"input": 330, "output": 141, "reasoning": 76, "cache": {"read": 1280, "write": 0}}}},
]


@pytest.fixture
def program(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict:
    """Programa falso: guarda o que recebeu e imprime `lines`."""
    state: dict[str, Any] = {"lines": [], "exit": 0, "sleep": 0, "calls": [], "stdin": tmp_path / "stdin.txt"}
    script = tmp_path / "fake.py"
    script.write_text(
        "import sys,time,pathlib\n"
        "sys.stdin.reconfigure(encoding='utf-8');pathlib.Path(sys.argv[1]).write_text(sys.stdin.read(),encoding='utf-8')\n"
        "sys.stdout.buffer.write(pathlib.Path(sys.argv[2]).read_bytes());sys.stdout.flush()\n"
        "time.sleep(float(sys.argv[3]));sys.stderr.write('motivo do erro');sys.exit(int(sys.argv[4]))\n", encoding="utf-8")
    real = c.spawn

    def spawn(args: list[str], cwd: Path, extra_env: dict[str, str]) -> Any:
        state["calls"].append((args, cwd, extra_env))
        out = tmp_path / "out.ndjson"
        out.write_text("lixo que não é json\n" + "".join(json.dumps(x) + "\n" for x in state["lines"]), encoding="utf-8")
        return real([sys.executable, str(script), str(state["stdin"]), str(out), str(state["sleep"]), str(state["exit"])], cwd, {})

    monkeypatch.setattr(c, "spawn", spawn)
    monkeypatch.setattr(a, "which", lambda name: f"C:\\bin\\{name}.exe")
    monkeypatch.setattr(a, "run", lambda args: None)
    return state


def post(client: TestClient, integration: str = "claude_code", **body: Any) -> Any:
    return client.post(f"/api/integrations/{integration}/chat/messages", json={"text": "oi", **body}, headers=ORIGIN)


def collect(client: TestClient, chat: str, integration: str = "claude_code", after: int = 0) -> list[dict]:
    events: list[dict] = []
    for _ in range(60):
        out = client.get(f"/api/integrations/{integration}/chat/events?chat={chat}&after={after}&wait=2").json()
        events += out["events"]
        after = out["next"]
        if events and events[-1]["type"] == "turn.end":
            return events
    raise AssertionError(events)


def types(events: list[dict]) -> list[str]:
    return [e["type"] for e in events]


def test_needs_grant(paired: TestClient) -> None:
    assert paired.get("/api/integrations/claude_code/chat").status_code == 403
    assert post(paired).status_code == 403
    assert paired.get("/api/integrations/claude_code/chat/events?chat=x").status_code == 403


def test_claude_events_and_resume(granted: TestClient, program: dict) -> None:
    program["lines"] = CLAUDE
    chat = post(granted, text='olá "aspas" & calc', model="haiku").json()["id"]
    events = collect(granted, chat)
    assert types(events) == ["user.message", "session.start", "tool.call", "message.end", "tool.result", "message.delta",
                             "message.delta", "message.end", "tool.denied", "usage", "turn.end"]
    assert events[1] == {"type": "session.start", "sessionId": SID, "model": "claude-haiku-5-5", "tools": ["Read"]}
    assert events[2]["input"] == "nota.txt" and events[4]["output"] == "42"
    assert events[9] == {"type": "usage", "used": 105, "limit": 1_000_000, "cost": 0.05, "costKind": "estimated"}
    args = program["calls"][0][0]
    assert "calc" not in " ".join(args)  # o texto vai pela entrada padrão
    assert program["stdin"].read_text(encoding="utf-8") == 'olá "aspas" & calc'
    assert "--strict-mcp-config" in args and "--resume" not in args
    assert args[args.index("--tools") + 1] == "Read,Glob,Grep" and args[args.index("--permission-mode") + 1] == "dontAsk"

    assert post(granted, chat=chat, level="edit").status_code == 200
    more = collect(granted, chat, after=len(events))
    assert more[-2]["cost"] == 0.05  # o total informado já é o da conversa: não soma de novo
    args = program["calls"][1][0]
    assert args[args.index("--resume") + 1] == SID and args[args.index("--permission-mode") + 1] == "acceptEdits"
    assert "olá" not in json.dumps(granted.get("/api/tasks").json(), ensure_ascii=False)
    assert granted.get("/api/integrations/claude_code/chat").json()["current"]["id"] == chat


def test_codex_events(granted: TestClient, program: dict) -> None:
    program["lines"] = CODEX
    chat = post(granted, "codex").json()["id"]
    events = collect(granted, chat, "codex")
    assert types(events) == ["user.message", "session.start", "tool.call", "tool.result", "message.delta", "message.end", "usage", "turn.end"]
    args = program["calls"][0][0]
    assert args[args.index("--sandbox") + 1] == "read-only" and args[-1] == "-"
    post(granted, "codex", chat=chat)
    more = collect(granted, chat, "codex", len(events))
    assert more[2]["type"] == "tool.call" and more[2]["id"] != events[2]["id"]  # item_1 se repete a cada turno
    assert program["calls"][1][0][-3:] == ["resume", SID, "-"]


def test_opencode_events(granted: TestClient, program: dict) -> None:
    program["lines"] = OPENCODE
    chat = post(granted, "opencode").json()["id"]
    events = collect(granted, chat, "opencode")
    assert types(events) == ["user.message", "session.start", "tool.call", "tool.result", "message.delta", "message.end", "usage", "turn.end"]
    assert events[-2]["used"] == 1827
    config = json.loads(program["calls"][0][2]["OPENCODE_CONFIG_CONTENT"])
    assert config["permissions"][0] == {"action": "*", "resource": "*", "effect": "deny"}
    allowed = {r["action"] for r in config["permissions"] if r["effect"] == "allow"}
    assert allowed == {"read", "glob", "grep", "list"}


def test_program_error_is_shown(granted: TestClient, program: dict) -> None:
    program["exit"] = 3
    events = collect(granted, post(granted).json()["id"])
    assert events[-2] == {"type": "error", "text": "motivo do erro"} and events[-1]["ok"] is False
    assert granted.get("/api/tasks").json()[0]["status"] == "failed"


def test_stop_and_busy(granted: TestClient, program: dict) -> None:
    program["sleep"] = 30
    chat = post(granted).json()["id"]
    assert post(granted, chat=chat).status_code == 409
    assert post(granted).status_code == 409
    time.sleep(0.5)
    began = time.monotonic()
    assert granted.post("/api/integrations/claude_code/chat/stop", json={"chat": chat}, headers=ORIGIN).status_code == 204
    events = collect(granted, chat)
    assert time.monotonic() - began < 10 and events[-1]["stopped"] is True and "error" not in types(events)
    assert granted.get("/api/tasks").json()[0]["status"] == "cancelled"


def test_commands_only_when_allowed_on_pc(granted: TestClient, program: dict, isolated_config: Path) -> None:
    program["lines"] = CLAUDE
    assert post(granted, level="commands").status_code == 403
    assert granted.get("/api/integrations/claude_code/chat").json()["levels"] == ["read", "edit"]
    isolated_config.write_text("[agents]\nallow_commands = true\n", encoding="utf-8")
    assert granted.get("/api/integrations/claude_code/chat").json()["levels"] == ["read", "edit", "commands"]
    collect(granted, post(granted, level="commands").json()["id"])
    args = program["calls"][0][0]
    assert args[args.index("--allowedTools") + 1] == "Bash"


def test_full_access_only_when_allowed_on_pc(granted: TestClient, program: dict, isolated_config: Path) -> None:
    assert post(granted, level="full").status_code == 403
    isolated_config.write_text("[agents]\nallow_commands = true\n", encoding="utf-8")
    assert post(granted, level="full").status_code == 403  # comandos não liberam o PC inteiro
    isolated_config.write_text("[agents]\nallow_full = true\n", encoding="utf-8")
    out = granted.get("/api/integrations/claude_code/chat").json()
    assert out["levels"] == ["read", "edit", "full"] and out["commandsLocked"] is False
    assert post(granted, "ollama", level="full", model="qwen3:4b").status_code == 403

    for integration, lines in (("claude_code", CLAUDE), ("codex", CODEX), ("opencode", OPENCODE)):
        program["lines"] = lines
        collect(granted, post(granted, integration, level="full").json()["id"], integration)
    claude, codex, opencode = program["calls"]
    assert claude[0][claude[0].index("--allowedTools") + 1] == "Read,Glob,Grep,Edit,Write,Bash"
    assert codex[0][codex[0].index("--sandbox") + 1] == "danger-full-access"
    rules = json.loads(opencode[2]["OPENCODE_CONFIG_CONTENT"])
    assert rules["permission"]["external_directory"] == "allow" and rules["permission"]["bash"] == "allow"
    assert "acesso completo" in json.dumps(granted.get("/api/tasks").json(), ensure_ascii=False)


def test_invalid_input(granted: TestClient, program: dict) -> None:
    for bad in ("--dangerously-skip-permissions", "x & calc", "a b", ""):
        assert post(granted, model=bad).status_code == (200 if bad == "" else 422), bad
    assert post(granted, folder="C:\\Windows").status_code in (409, 422)
    assert post(granted, "python").status_code == 404
    assert post(granted, text="   ").status_code == 422


def test_folders_come_from_config(granted: TestClient, program: dict, isolated_config: Path, tmp_path: Path) -> None:
    (tmp_path / "projeto").mkdir()
    isolated_config.write_text(f"[permissions]\nproject_folders = ['{tmp_path / 'projeto'}', 'C:\\nao-existe']\nallowed_folders = []\n")
    get_settings.cache_clear()
    assert granted.get("/api/integrations/codex/chat").json()["folders"] == ["vazia", "projeto"]
    program["lines"] = CLAUDE
    collect(granted, post(granted, folder="projeto").json()["id"])
    assert program["calls"][0][1] == tmp_path / "projeto"
    assert post(granted, folder="C:\\nao-existe").status_code == 422


def test_chat_belongs_to_device(granted: TestClient, program: dict) -> None:
    program["lines"] = CLAUDE
    chat = post(granted).json()["id"]
    collect(granted, chat)
    with pytest.raises(c.ChatError):
        c.read("outro-aparelho", "claude_code", chat, 0, 0)
    assert c.current("outro-aparelho", "claude_code") is None
    assert auth_service.list_devices()


# --- Ollama ----------------------------------------------------------------------------------

def test_ollama_tool_loop(granted: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    sent: list[tuple[str, dict]] = []
    rounds = [
        [{"message": {"role": "assistant", "content": "", "tool_calls": [
            {"function": {"name": "pc_metrics", "arguments": {}}}, {"function": {"name": "apagar_tudo", "arguments": {}}}]}},
         {"message": {"content": ""}, "done": True, "prompt_eval_count": 10, "eval_count": 2}],
        [{"message": {"content": "CPU "}}, {"message": {"content": "em 5%"}},
         {"message": {"content": ""}, "done": True, "prompt_eval_count": 20, "eval_count": 4}],
    ]

    def fake_open(url: str, body: dict, timeout: float = 0) -> io.BytesIO:
        sent.append((url, json.loads(json.dumps(body))))
        if url.endswith("/api/show"):
            return io.BytesIO(b'{"capabilities":["completion","tools"]}')
        return io.BytesIO("".join(json.dumps(x) + "\n" for x in rounds.pop(0)).encode())

    monkeypatch.setattr(c, "ollama_open", fake_open)
    monkeypatch.setattr(s, "get_json", lambda url, password=None: {"models": [{"name": "qwen3:4b"}]})
    monkeypatch.setitem(c.PC_TOOLS, "pc_metrics", ("Uso", lambda: {"cpu": 5}))
    assert granted.get("/api/integrations/ollama/chat").json()["models"] == ["qwen3:4b"]
    chat = post(granted, "ollama", model="qwen3:4b").json()["id"]
    events = collect(granted, chat, "ollama")
    assert types(events) == ["user.message", "session.start", "usage", "message.end", "tool.call", "tool.result", "tool.call",
                             "tool.result", "message.delta", "message.delta", "usage", "message.end", "turn.end"]
    assert [e["ok"] for e in events if e["type"] == "tool.result"] == [True, False]  # só as ferramentas da lista
    final = sent[-1][1]
    assert final["stream"] is True and [m["role"] for m in final["messages"]] == ["user", "assistant", "tool", "tool"]
    assert {t["function"]["name"] for t in final["tools"]} == set(c.PC_TOOLS)
    assert post(granted, "ollama", level="edit", model="qwen3:4b").status_code == 403


def test_not_installed(granted: TestClient) -> None:
    out = granted.get("/api/integrations/codex/chat").json()
    assert out["ready"] is False and "não está instalado" in out["reason"]


def test_claude_resumed_total_is_not_counted_twice(tmp_path: Path) -> None:
    chat = c.Chat("a", "claude_code", tmp_path)
    for total in (0.05, 0.07, 0.07):  # o total da conversa, como o Claude Code informa ao retomar
        c.claude_line(chat, {"type": "result", "total_cost_usd": total})
    assert [e["cost"] for e in chat.events] == [0.05, 0.07, 0.07]
    c.claude_line(chat, {"type": "result", "total_cost_usd": 0.01})  # conversa que recomeçou do zero
    assert chat.events[-1]["cost"] == 0.08
