import http.server
import threading
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.services import agents_service as a

REAL_SERVER_URLS = a.server_urls  # antes da troca feita pela fixture


URLS = {"opencode": "", "langgraph": ""}


@pytest.fixture(autouse=True)
def fresh(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    a.clear_cache()
    URLS.update(opencode="", langgraph="")
    monkeypatch.setattr(a, "server_urls", lambda: (URLS["opencode"], URLS["langgraph"]))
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
    monkeypatch.setattr(a, "probe", lambda url: True)
    fake_cli(monkeypatch, {"--version": "v2.6.4", "service status": "running at http://127.0.0.1:4096\n"}, {"opencode"})
    info = a.detect_opencode()
    assert info["running"] and info["server"] == {"url": "http://127.0.0.1:4096", "online": True, "error": None}


@pytest.fixture
def http_server() -> Iterator[str]:
    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            self.send_response(200 if self.path in ("/", "/ok") else 404)
            self.end_headers()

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
    monkeypatch.setattr(a, "probe", lambda url: probed.append(url) or True)
    URLS["opencode"] = "https://exemplo.com"
    server = a.detect_opencode()["server"]
    assert server["online"] is False and "não permitido" in server["error"] and probed == []


def test_route_and_cache(paired: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    calls = fake_cli(monkeypatch, {"--version": "2.1.353"}, {"claude"})
    items = paired.get("/api/integrations").json()
    assert [i["id"] for i in items] == ["claude_code", "opencode", "langgraph", "python"]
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
    assert items[0] == a._base("claude_code") and len(items) == 4



def test_server_urls_from_config_toml(isolated_config: Path) -> None:
    isolated_config.write_text(
        '[agents]\nopencode_url = "http://127.0.0.1:4096"\nlanggraph_url = "http://127.0.0.1:2024"\n',
        encoding="utf-8",
    )
    assert REAL_SERVER_URLS() == ("http://127.0.0.1:4096", "http://127.0.0.1:2024")
