import http.server
import threading
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.services import agents_service as a
from tests.conftest import ORIGIN

REAL_SERVER_URLS = a.server_urls  # antes da troca feita pela fixture


URLS: dict[str, str] = {}


@pytest.fixture(autouse=True)
def fresh(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    a.clear_cache()
    URLS.clear()
    monkeypatch.setattr(a, "server_urls", lambda: dict(URLS))
    yield
    a.clear_cache()


def fake_cli(monkeypatch: pytest.MonkeyPatch, outputs: dict[str, str | None], installed: set[str]) -> list[list[str]]:
    calls: list[list[str]] = []
    monkeypatch.setattr(a, "which", lambda name: f"C:\\bin\\{name}.exe" if name in installed else None)

    def run(args: list[str]) -> str | None:
        calls.append(args)
        return outputs.get(" ".join(args[1:]))

    monkeypatch.setattr(a, "run", run)
    return calls


def test_claude_code_sessions_count_only(monkeypatch: pytest.MonkeyPatch) -> None:
    fake_cli(monkeypatch, {
        "--version": "2.1.353 (Claude Code)\n",
        "agents --json": '[{"name": "segredo", "cwd": "C:\\\\x", "status": "busy"}, {"status": "idle"}]',
    }, {"claude"})
    info = a.detect_claude_code()
    assert info["installed"] and info["version"] == "2.1.353"
    assert (info["sessions"], info["busySessions"], info["running"]) == (2, 1, True)
    assert "segredo" not in str(info)  # nomes e pastas das sessões não saem do PC


def test_not_installed(monkeypatch: pytest.MonkeyPatch) -> None:
    fake_cli(monkeypatch, {}, set())
    assert a.detect_claude_code()["installed"] is False
    assert a.detect_opencode()["installed"] is False


def test_opencode_service(monkeypatch: pytest.MonkeyPatch) -> None:
    fake_cli(monkeypatch, {"--version": "opencode v2.6.4", "service status": "stopped\n"}, {"opencode"})
    info = a.detect_opencode()
    assert info["version"] == "2.6.4" and info["running"] is False and info["server"] is None

    a.clear_cache()
    monkeypatch.setattr(a, "probe", lambda integration_id, url: True)
    fake_cli(monkeypatch, {"--version": "v2.6.4", "service status": "running at http://127.0.0.1:4096\n"}, {"opencode"})
    info = a.detect_opencode()
    assert info["running"] and info["server"] == {"url": "http://127.0.0.1:4096", "online": True, "error": None}


# Respostas dos servidores de verdade (OpenCode 2.6.4 com senha, Codex e Ollama).
RESPONSES = {
    "/ok": (200, "{}"),
    "/api/health": (401, '{"_tag":"UnauthorizedError","message":"Authentication required"}'),
    "/readyz": (200, ""),
    "/api/version": (200, '{"version":"0.40.12"}'),
}


@pytest.fixture
def http_server() -> Iterator[str]:
    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            status, body = RESPONSES.get(self.path, (404, "{}"))
            self.send_response(status)
            if status == 302:
                self.send_header("Location", "/readyz")
            self.end_headers()
            self.wfile.write(body.encode())

        def log_message(self, *args: object) -> None:
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


def test_remote_servers_from_config(monkeypatch: pytest.MonkeyPatch, http_server: str) -> None:
    fake_cli(monkeypatch, {}, set())
    URLS.update(opencode=http_server + "/", langgraph=http_server)
    assert a.detect_opencode()["server"] == {"url": http_server, "online": True, "error": None}
    lg = a.detect_langgraph()
    assert lg["server"]["online"] and lg["running"]

    URLS["opencode"] = "http://127.0.0.1:1"  # nada escutando
    assert a.detect_opencode()["server"]["online"] is False


@pytest.mark.parametrize(("url", "ok"), [
    ("http://127.0.0.1:4096", True),
    ("http://localhost:2024", True),
    ("https://meu-pc.tailXXXX.ts.net", True),
    ("http://100.101.102.103:4096", True),  # IP da tailnet
    ("http://192.168.0.10:4096", False),
    ("https://exemplo.com", False),
    ("file:///C:/Windows", False),
    ("ftp://127.0.0.1", False),
])
def test_allowed_url(url: str, ok: bool) -> None:
    assert a.allowed_url(url) is ok


def test_disallowed_url_is_not_probed(monkeypatch: pytest.MonkeyPatch) -> None:
    fake_cli(monkeypatch, {}, set())
    probed: list[str] = []
    monkeypatch.setattr(a, "probe", lambda integration_id, url: probed.append(url) or True)
    URLS["opencode"] = "https://exemplo.com"
    server = a.detect_opencode()["server"]
    assert server["online"] is False and "não permitido" in server["error"] and probed == []


def test_route_and_cache(paired: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    calls = fake_cli(monkeypatch, {"--version": "2.1.353"}, {"claude"})
    items = paired.get("/api/integrations").json()
    assert [i["id"] for i in items] == ["claude_code", "codex", "opencode", "ollama", "langgraph", "python"]
    assert items[0]["installed"] and items[0]["connected"] is False
    n = len(calls)
    paired.get("/api/integrations")
    assert len(calls) == n  # cache
    paired.get("/api/integrations?refresh=true")
    assert len(calls) > n


def test_one_failure_does_not_break_list(monkeypatch: pytest.MonkeyPatch) -> None:
    def boom() -> dict:
        raise RuntimeError("x")

    monkeypatch.setitem(a.DETECTORS, "claude_code", boom)
    fake_cli(monkeypatch, {}, set())
    items = a.detect_all(refresh=True)
    assert items[0] == a._base("claude_code") and len(items) == len(a.DETECTORS)



def test_server_urls_from_config_toml(isolated_config: Path) -> None:
    isolated_config.write_text(
        '[agents]\nopencode_url = "http://127.0.0.1:4096"\ncodex_url = "ws://127.0.0.1:4500"\n',
        encoding="utf-8",
    )
    assert REAL_SERVER_URLS() == {
        "opencode": "http://127.0.0.1:4096", "codex": "ws://127.0.0.1:4500", "ollama": "", "langgraph": "",
    }


@pytest.fixture
def real_config(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(a, "server_urls", REAL_SERVER_URLS)


@pytest.mark.parametrize("integration_id", ["opencode", "codex", "ollama"])
def test_connect_and_disconnect(
    paired: TestClient, isolated_config: Path, http_server: str, real_config: None, integration_id: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(a, "handshake", lambda integration_id, url: None)  # ver test_session_adapters.py
    isolated_config.write_text("[agents]\n# meu comentário\n", encoding="utf-8")
    url = http_server.replace("http", "ws") if integration_id == "codex" else http_server
    r = paired.post(f"/api/integrations/{integration_id}/connect", json={"url": f" {url}/ "}, headers=ORIGIN)
    assert r.status_code == 200, r.text
    assert r.json()["connected"] and r.json()["server"] == {"url": url, "online": True, "error": None}
    text = isolated_config.read_text(encoding="utf-8")
    assert f'{integration_id}_url = "{url}"' in text and "# meu comentário" in text
    listed = {i["id"]: i for i in paired.get("/api/integrations").json()}
    assert listed[integration_id]["connected"]

    r = paired.post(f"/api/integrations/{integration_id}/disconnect", headers=ORIGIN)
    assert r.status_code == 200 and r.json()["connected"] is False
    assert REAL_SERVER_URLS()[integration_id] == ""


@pytest.mark.parametrize(("integration_id", "url"), [
    ("opencode", "https://exemplo.com"),
    ("opencode", "http://192.168.0.10:4096"),
    ("opencode", "http://user:senha@127.0.0.1:4096"),
    ("opencode", "http://127.0.0.1:99999"),
    ("opencode", "ws://127.0.0.1:4096"),
    ("opencode", "http://127.0.0.1:4096/x"),
    ("codex", "http://127.0.0.1:4500"),
    ("codex", "ws://exemplo.com:4500"),
])
def test_connect_refuses_address_without_request(
    paired: TestClient, isolated_config: Path, monkeypatch: pytest.MonkeyPatch, integration_id: str, url: str
) -> None:
    monkeypatch.setattr(a, "fetch", lambda url: pytest.fail("não deveria testar"))
    r = paired.post(f"/api/integrations/{integration_id}/connect", json={"url": url}, headers=ORIGIN)
    assert r.status_code == 409 and not isolated_config.exists()


def test_connect_refuses_other_server(
    paired: TestClient, isolated_config: Path, monkeypatch: pytest.MonkeyPatch, http_server: str
) -> None:
    monkeypatch.setitem(RESPONSES, "/api/health", (200, "<html>outro site</html>"))
    monkeypatch.setitem(RESPONSES, "/api/version", (302, ""))  # redirecionamento não é seguido
    monkeypatch.setitem(RESPONSES, "/readyz", (200, "<html>outro site</html>"))
    for integration_id in ("opencode", "ollama", "codex"):
        url = http_server.replace("http", "ws") if integration_id == "codex" else http_server
        r = paired.post(f"/api/integrations/{integration_id}/connect", json={"url": url}, headers=ORIGIN)
        assert r.status_code == 409 and "não respondeu" in r.json()["detail"]
    assert not isolated_config.exists()


def test_connect_needs_pairing_and_known_id(client: TestClient, paired: TestClient) -> None:
    body = {"url": "http://127.0.0.1:4096"}
    assert paired.post("/api/integrations/claude_code/connect", json=body, headers=ORIGIN).status_code == 501
    assert paired.post("/api/integrations/x/connect", json=body, headers=ORIGIN).status_code == 404
    client.cookies.clear()
    assert client.post("/api/integrations/opencode/connect", json=body, headers=ORIGIN).status_code == 401


# ------------------------------------------------------- iniciar / parar
class FakeProc:
    def __init__(self, code: int | None = None) -> None:
        self.code, self.pid = code, 0

    def poll(self) -> int | None:
        return self.code

    def wait(self, timeout: float | None = None) -> int:
        return 0


class FakePc:
    """OpenCode e Ollama de mentira: nenhum programa real é aberto."""

    def __init__(self) -> None:
        self.url: str | None = None  # serviço do OpenCode
        self.start_url = "http://127.0.0.1:28894"
        self.config = "{}"
        self.ollama_up = False
        self.ollama_exits = False
        self.spawned: list[tuple[list[str], dict[str, str] | None]] = []

    def run(self, args: list[str]) -> str | None:
        cmd = " ".join(args[1:])
        if cmd == "service status":
            return self.url or "stopped"
        if cmd == "service get":
            return self.config
        if cmd == "service stop":
            self.url = None
        return ""

    def spawn(self, args: list[str], extra_env: dict[str, str] | None = None) -> FakeProc:
        self.spawned.append((args, extra_env))
        if args[1:] == ["serve"]:
            self.ollama_up = not self.ollama_exits
            return FakeProc(1 if self.ollama_exits else None)
        self.url = self.start_url
        return FakeProc(0)

    def kill(self, proc: FakeProc) -> None:
        proc.code, self.ollama_up = 1, False

    def probe(self, integration_id: str, url: str) -> bool:
        return self.ollama_up if integration_id == "ollama" else url == self.url


@pytest.fixture
def pc(monkeypatch: pytest.MonkeyPatch, isolated_config: Path) -> FakePc:
    fake = FakePc()
    monkeypatch.setattr(a, "which", lambda name: f"C:\\bin\\{name}.exe")
    for attr in ("run", "spawn", "probe"):
        monkeypatch.setattr(a, attr, getattr(fake, attr))
    monkeypatch.setattr(a, "_kill_tree", fake.kill)
    monkeypatch.setattr(a, "_ollama", None)
    monkeypatch.setattr(a, "_opencode_url", None)
    monkeypatch.setattr(a, "server_urls", REAL_SERVER_URLS)
    isolated_config.write_text("[agents]\nallow_start = true\n", encoding="utf-8")
    return fake


def post(client: TestClient, path: str) -> object:
    return client.post(f"/api/integrations/{path}", headers=ORIGIN)


@pytest.mark.parametrize(("integration_id", "command"), [("opencode", ["service", "start"]), ("ollama", ["serve"])])
def test_start_and_stop(paired: TestClient, pc: FakePc, integration_id: str, command: list[str]) -> None:
    assert a.DETECTORS[integration_id]()["start"] == "ready"
    r = post(paired, f"{integration_id}/start")
    assert r.status_code == 200, r.text
    assert r.json()["server"]["online"] and r.json()["canStop"] and r.json()["start"] is None
    assert [args[1:] for args, _ in pc.spawned] == [command]
    assert post(paired, f"{integration_id}/start").status_code == 409  # já está aberto

    r = post(paired, f"{integration_id}/stop")
    assert r.status_code == 200 and r.json()["running"] is False and r.json()["start"] == "ready"
    history = [(t["request"].split()[0], t["status"]) for t in paired.get("/api/tasks").json()]
    assert history == [("Parar", "completed"), ("Iniciar", "failed"), ("Iniciar", "completed")]


def test_start_is_off_by_default(paired: TestClient, pc: FakePc, isolated_config: Path) -> None:
    isolated_config.write_text("", encoding="utf-8")
    assert a.detect_ollama()["start"] == "disabled"
    assert post(paired, "ollama/start").status_code == 403 and pc.spawned == []


def test_ollama_only_listens_on_this_pc(paired: TestClient, pc: FakePc, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(a, "OLLAMA_DEFAULT_URL", "http://127.0.0.1:11434")
    post(paired, "ollama/start")
    assert pc.spawned[0][1] == {"OLLAMA_HOST": "127.0.0.1:11434"}


def test_opencode_configured_for_network_is_refused(paired: TestClient, pc: FakePc) -> None:
    pc.config = '{"hostname": "0.0.0.0"}'
    assert post(paired, "opencode/start").status_code == 409 and pc.spawned == []
    pc.config = "{}"
    pc.start_url = "http://100.101.102.103:4096"
    assert post(paired, "opencode/start").status_code == 409 and pc.url is None  # foi parado


def test_start_failure_is_reported(paired: TestClient, pc: FakePc) -> None:
    pc.ollama_exits = True
    r = post(paired, "ollama/start")
    assert r.status_code == 409 and "não respondeu" in r.json()["detail"]


def test_does_not_stop_server_opened_by_user(paired: TestClient, pc: FakePc) -> None:
    pc.url, pc.ollama_up = "http://127.0.0.1:4096", True
    for integration_id in ("opencode", "ollama"):
        assert post(paired, f"{integration_id}/stop").status_code == 409
    assert pc.url and pc.ollama_up


def test_saved_address_blocks_start(paired: TestClient, pc: FakePc, isolated_config: Path) -> None:
    isolated_config.write_text('[agents]\nallow_start = true\nopencode_url = "http://127.0.0.1:1"\n', encoding="utf-8")
    assert a.detect_opencode()["start"] == "address"
    assert post(paired, "opencode/start").status_code == 409 and pc.spawned == []


def test_start_routes_guard(client: TestClient, paired: TestClient, pc: FakePc) -> None:
    assert post(paired, "codex/start").status_code == 501
    assert post(paired, "x/start").status_code == 404
    assert client.post("/api/integrations/ollama/start").status_code == 403  # sem Origin (CSRF)
    client.cookies.clear()
    assert post(client, "ollama/start").status_code == 401
    assert pc.spawned == []


def test_spawn_does_not_leak_paradgma_env(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict = {}
    monkeypatch.setenv("PARADGMA_OPENAI_API_KEY", "segredo")
    monkeypatch.setattr(a.subprocess, "Popen", lambda args, **kw: seen.update(kw, args=args))
    a.spawn(["x"], {"OLLAMA_HOST": "127.0.0.1:1"})
    assert not any(k.upper().startswith("PARADGMA_") for k in seen["env"])
    assert seen["env"]["OLLAMA_HOST"] == "127.0.0.1:1" and not seen.get("shell")
