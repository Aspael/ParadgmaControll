"""Terminal remoto: desligado por padrão, senha gerada no PC, sessão limitada."""

import queue
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.__main__ import main as cli
from app.core.config import get_settings
from app.main import create_app
from app.routers import terminal as terminal_router
from app.services import auth_service, terminal_service
from tests.conftest import ORIGIN, FakeIndicator


class FakePty:
    """Faz de conta que é o cmd: devolve o que recebe, sem executar nada."""

    def __init__(self, shell: str, cols: int, rows: int) -> None:
        self.shell, self.size = shell, (cols, rows)
        self.out: queue.Queue[str | None] = queue.Queue()
        self.out.put("Microsoft Windows\r\nC:\\Users\\voce>")
        self.written: list[str] = []
        self.alive = True

    def read(self, size: int) -> str:
        item = self.out.get()
        if item is None:
            raise EOFError
        return item

    def write(self, data: str) -> None:
        self.written.append(data)
        self.out.put(data)

    def setwinsize(self, rows: int, cols: int) -> None:
        self.size = (cols, rows)

    def isalive(self) -> bool:
        return self.alive

    def terminate(self, force: bool = False) -> None:
        if self.alive:
            self.alive = False
            self.out.put(None)


@pytest.fixture
def ptys(monkeypatch: pytest.MonkeyPatch) -> list[FakePty]:
    created: list[FakePty] = []

    def spawn(shell: str, cols: int, rows: int) -> FakePty:
        pty = FakePty(shell, cols, rows)
        created.append(pty)
        return pty

    manager = terminal_service.TerminalManager(spawner=spawn)
    manager.indicator = FakeIndicator()  # type: ignore[assignment]
    monkeypatch.setattr(terminal_service, "manager", manager)
    monkeypatch.setattr(terminal_router, "manager", manager)
    terminal_router.code_attempts.reset()
    terminal_router.code_failures.reset()
    yield created
    manager.close_all("fim do teste")


@pytest.fixture
def enabled(isolated: Path) -> Path:
    isolated.write_text("[terminal]\nenabled = true\n", encoding="utf-8")
    get_settings.cache_clear()
    return isolated


def device_id(client: TestClient) -> str:
    return auth_service.list_devices()[0].id


def authorize(client: TestClient) -> str:
    assert client.post("/api/terminal/request", headers=ORIGIN).status_code == 204
    code, _ = terminal_service.create_code(device_id(client), 5)
    return code


def open_session(client: TestClient) -> dict[str, str]:
    r = client.post("/api/terminal/open", json={"code": authorize(client), "cols": 60, "rows": 20}, headers=ORIGIN)
    assert r.status_code == 200, r.text
    return {**ORIGIN, "X-Terminal-Token": r.json()["token"]}


def test_disabled_by_default(paired: TestClient, ptys: list[FakePty]) -> None:
    status = paired.get("/api/terminal/status").json()
    assert status["enabled"] is False and status["shell"] == "cmd"
    r = paired.post("/api/terminal/request", headers=ORIGIN)
    assert r.status_code == 403 and "desativado" in r.json()["detail"]
    assert paired.post("/api/terminal/open", json={"code": "ABCD2345"}, headers=ORIGIN).status_code == 403
    assert ptys == []


def test_requires_paired_device(client: TestClient, enabled: Path) -> None:
    assert client.get("/api/terminal/status").status_code == 401
    assert client.post("/api/terminal/request", headers=ORIGIN).status_code == 401


def test_request_then_code_opens_cmd(paired: TestClient, enabled: Path, ptys: list[FakePty]) -> None:
    assert paired.post("/api/terminal/request", headers=ORIGIN).status_code == 204
    assert paired.get("/api/terminal/status").json()["pending"] is True
    headers = open_session(paired)
    assert ptys[0].shell == "cmd" and ptys[0].size == (60, 20)
    assert paired.get("/api/terminal/status").json()["pending"] is False

    out = paired.get("/api/terminal/output", params={"after": 0, "wait": 2}, headers=headers).json()
    assert "Microsoft Windows" in out["data"] and not out["closed"]

    assert paired.post("/api/terminal/input", json={"data": "dir\r"}, headers=headers).status_code == 204
    assert ptys[0].written == ["dir\r"]
    more = paired.get("/api/terminal/output", params={"after": out["next"], "wait": 2}, headers=headers).json()
    assert more["data"] == "dir\r"

    assert paired.post("/api/terminal/resize", json={"cols": 100, "rows": 30}, headers=headers).status_code == 204
    assert ptys[0].size == (100, 30)

    assert paired.post("/api/terminal/close", headers=headers).status_code == 204
    assert not ptys[0].alive
    history = [t["request"] for t in paired.get("/api/tasks").json()]
    assert "Abrir o terminal remoto (cmd)" in history and "Fechar o terminal remoto" in history


def test_code_is_single_use_and_bound_to_device(paired: TestClient, enabled: Path, ptys: list[FakePty]) -> None:
    code = authorize(paired)
    other = TestClient(create_app(), base_url="http://127.0.0.1", client=("127.0.0.1", 50001))
    pair_code, _ = auth_service.create_pairing_code(5)
    assert other.post("/api/pair", json={"code": pair_code}, headers=ORIGIN).status_code == 204
    # Outro aparelho pareado não consegue usar a senha gerada para este.
    assert other.post("/api/terminal/open", json={"code": code}, headers=ORIGIN).status_code == 403
    assert paired.post("/api/terminal/open", json={"code": code}, headers=ORIGIN).status_code == 200
    # Uso único.
    assert paired.post("/api/terminal/open", json={"code": code}, headers=ORIGIN).status_code == 403


def test_wrong_codes_are_rate_limited(paired: TestClient, enabled: Path, ptys: list[FakePty]) -> None:
    statuses = [
        paired.post("/api/terminal/open", json={"code": "ZZZZ9999"}, headers=ORIGIN).status_code for _ in range(6)
    ]
    assert statuses[:5] == [403] * 5 and statuses[5] == 429


def test_token_is_required_and_bound(paired: TestClient, enabled: Path, ptys: list[FakePty]) -> None:
    open_session(paired)
    assert paired.get("/api/terminal/output", params={"wait": 0}).status_code == 401
    bad = {**ORIGIN, "X-Terminal-Token": "inventado"}
    assert paired.post("/api/terminal/input", json={"data": "x"}, headers=bad).status_code == 401


def test_input_needs_same_origin(paired: TestClient, enabled: Path, ptys: list[FakePty]) -> None:
    headers = open_session(paired)
    evil = {"Origin": "https://evil.example.com", "X-Terminal-Token": headers["X-Terminal-Token"]}
    assert paired.post("/api/terminal/input", json={"data": "del *\r"}, headers=evil).status_code == 403
    assert ptys[0].written == []


def test_pc_shows_banner_while_open(paired: TestClient, enabled: Path, ptys: list[FakePty]) -> None:
    headers = open_session(paired)
    indicator = terminal_service.manager.indicator
    assert indicator.shown[-1] == ["Smartphone (Chrome Android)"]  # type: ignore[attr-defined]
    paired.post("/api/terminal/close", headers=headers)
    assert indicator.shown[-1] == []  # type: ignore[attr-defined]


def test_idle_and_max_time_close_session(paired: TestClient, enabled: Path, ptys: list[FakePty]) -> None:
    headers = open_session(paired)
    session = terminal_service.manager.get(headers["X-Terminal-Token"], device_id(paired))
    session.last_input -= 11 * 60
    terminal_service.manager.reap()
    out = paired.get("/api/terminal/output", params={"wait": 0}, headers=headers)
    assert out.status_code == 401  # sessão já removida
    assert not ptys[0].alive

    headers = open_session(paired)
    session = terminal_service.manager.get(headers["X-Terminal-Token"], device_id(paired))
    session.started -= 31 * 60
    terminal_service.manager.reap()
    assert not ptys[1].alive


def test_pc_command_closes_all(paired: TestClient, enabled: Path, ptys: list[FakePty]) -> None:
    open_session(paired)
    time.sleep(1.1)  # o horário guardado tem precisão de segundos
    terminal_service.request_close_all()
    terminal_service.manager.reap()
    assert not ptys[0].alive


def test_revoked_device_loses_terminal(paired: TestClient, enabled: Path, ptys: list[FakePty]) -> None:
    open_session(paired)
    auth_service.revoke(device_id(paired))
    terminal_service.manager.reap()
    assert not ptys[0].alive


def test_shell_exit_is_reported(paired: TestClient, enabled: Path, ptys: list[FakePty]) -> None:
    headers = open_session(paired)
    ptys[0].terminate()
    deadline = time.monotonic() + 3
    while terminal_service.manager.active_count() and time.monotonic() < deadline:
        time.sleep(0.05)
    assert terminal_service.manager.active_count() == 0


def test_clean_env_hides_paradgma_vars(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PARADGMA_OPENAI_API_KEY", "sk-segredo")
    monkeypatch.setenv("PATH_TESTE", "ok")
    env = terminal_service._clean_env()
    assert "PARADGMA_OPENAI_API_KEY" not in env and env["PATH_TESTE"] == "ok"


# --- comando paradgma remote terminal ---


def test_cli_disabled(capsys: pytest.CaptureFixture[str]) -> None:
    cli(["remote", "terminal"])
    assert "desativado" in capsys.readouterr().out
    with pytest.raises(SystemExit):
        cli(["remote", "terminal", "authorize"])


def test_cli_authorize_flow(paired: TestClient, enabled: Path, capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit):
        cli(["remote", "terminal", "authorize"])  # ninguém pediu ainda
    assert "Nenhum pedido" in capsys.readouterr().err

    terminal_service.request_access(device_id(paired), "Smartphone (Chrome Android)")
    cli(["remote", "terminal"])
    assert "Smartphone (Chrome Android)" in capsys.readouterr().out

    cli(["remote", "terminal", "authorize"])
    out = capsys.readouterr().out
    code = out.split(":  ", 1)[1].split("\n", 1)[0].replace(" ", "")
    assert len(code) == 8
    assert terminal_service.consume_code(device_id(paired), code)


def test_cli_authorize_asks_id_when_many(enabled: Path, capsys: pytest.CaptureFixture[str]) -> None:
    terminal_service.request_access("aaa", "Celular A")
    terminal_service.request_access("bbb", "Celular B")
    with pytest.raises(SystemExit):
        cli(["remote", "terminal", "authorize"])
    err = capsys.readouterr().err
    assert "authorize aaa" in err and "authorize bbb" in err
    cli(["remote", "terminal", "authorize", "bbb"])
    assert "Celular B" in capsys.readouterr().out
