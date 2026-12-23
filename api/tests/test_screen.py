import io

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.main import create_app
from app.services import access_service, auth_service, screen_service
from tests.conftest import ORIGIN, FakeChatWindow, FakeIndicator


@pytest.fixture
def second(granted: TestClient) -> TestClient:
    """Outro aparelho pareado (ex.: o notebook), com sessão própria."""
    other = TestClient(create_app(), base_url="http://127.0.0.1", client=("127.0.0.1", 50001))
    code, _ = auth_service.create_pairing_code(5)
    ua = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0) Firefox/130.0"}
    assert other.post("/api/pair", json={"code": code}, headers={**ORIGIN, **ua}).status_code == 204
    for d in auth_service.list_devices():
        access_service.grant(d.id, 24)
    return other


def test_frame_is_downscaled_jpeg(granted: TestClient) -> None:
    r = granted.get("/api/screen/frame.jpg")
    assert r.status_code == 200 and r.headers["content-type"] == "image/jpeg"
    assert r.headers["cache-control"] == "no-store"
    img = Image.open(io.BytesIO(r.content))
    assert img.size == (1280, 720)


def test_viewing_shows_indicator_on_pc_and_history(granted: TestClient, fake_indicator: FakeIndicator) -> None:
    granted.get("/api/screen/frame.jpg")
    assert fake_indicator.shown[-1] == ["Smartphone (Chrome Android)"]
    granted.get("/api/screen/frame.jpg")
    history = [t["request"] for t in granted.get("/api/tasks").json()]
    assert history.count("Ver a tela remotamente") == 1  # registra só a entrada
    assert granted.post("/api/screen/leave", headers=ORIGIN).status_code == 204
    assert fake_indicator.shown[-1] == []


def test_view_only_no_input_routes(granted: TestClient) -> None:
    for path in ("/api/screen/click", "/api/screen/input", "/api/screen/keyboard", "/api/screen/mouse"):
        assert granted.post(path, json={}, headers=ORIGIN).status_code == 404


def test_requires_session(client: TestClient) -> None:
    assert client.get("/api/screen/frame.jpg").status_code == 401
    assert client.get("/api/screen/session").status_code == 401


def test_chat_between_devices(granted: TestClient, second: TestClient) -> None:
    granted.get("/api/screen/session")
    second.get("/api/screen/session")

    sent = granted.post("/api/screen/chat", json={"text": "Oi do celular"}, headers=ORIGIN).json()
    assert sent["mine"] is True

    s = second.get("/api/screen/session").json()
    assert {v["name"] for v in s["viewers"]} == {"Smartphone (Chrome Android)", "Computador (Firefox Windows)"}
    assert s["messages"][-1]["text"] == "Oi do celular"
    assert s["messages"][-1]["mine"] is False
    assert s["messages"][-1]["deviceName"] == "Smartphone (Chrome Android)"

    # Só as mensagens novas depois do último id.
    assert second.get(f"/api/screen/session?after={sent['id']}").json()["messages"] == []


def test_chat_text_is_cleaned(granted: TestClient) -> None:
    msg = granted.post("/api/screen/chat", json={"text": "  ok\u202e\x07  "}, headers=ORIGIN).json()
    assert msg["text"] == "ok"
    assert granted.post("/api/screen/chat", json={"text": "\u200b"}, headers=ORIGIN).status_code == 422
    assert granted.post("/api/screen/chat", json={"text": "x" * 501}, headers=ORIGIN).status_code == 422


def test_chat_requires_same_origin(granted: TestClient) -> None:
    assert granted.post("/api/screen/chat", json={"text": "oi"}).status_code == 403


def test_viewer_expires(monkeypatch: pytest.MonkeyPatch) -> None:
    room = screen_service.ScreenRoom()
    clock = [100.0]
    monkeypatch.setattr(screen_service.time, "monotonic", lambda: clock[0])
    room.touch("a", "A")
    clock[0] += screen_service.VIEWER_TIMEOUT + 1
    assert room.viewers() == []


def test_icon_route(granted: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    from app.services import apps_service
    from app.services.apps_service import CatalogEntry

    entry = CatalogEntry(id="0123456789abcdef", name="X", shortcut="x.lnk", target=r"C:\x.exe", publisher=None, category="other")
    monkeypatch.setattr(apps_service, "scan", lambda: [entry])
    apps_service.catalog.invalidate()
    calls: list[str] = []
    monkeypatch.setattr(apps_service.winfiles, "extract_icon_png", lambda exe: calls.append(exe) or b"\x89PNGicon")
    assert granted.get("/api/apps").json()[0]["iconUrl"] == "/api/apps/0123456789abcdef/icon"
    for _ in range(2):
        r = granted.get("/api/apps/0123456789abcdef/icon")
        assert r.status_code == 200 and r.content == b"\x89PNGicon"
    assert calls == [r"C:\x.exe"]  # segunda vez vem do cache em disco
    assert granted.get("/api/apps/../../etc/icon").status_code == 404
    assert granted.get("/api/apps/zzzz/icon").status_code == 404


def test_banner_text() -> None:
    assert screen_service.banner_text([]) == ""
    assert "Smartphone" in screen_service.banner_text(["Smartphone"])
    assert "2 aparelhos" in screen_service.banner_text(["A", "B"])


def test_primary_monitor_is_chosen() -> None:
    from app.services.pc_service import primary_monitor

    all_, second, main = {"left": 0}, {"left": 1920, "is_primary": False}, {"left": 0, "is_primary": True}
    assert primary_monitor([all_, second, main]) is main
    assert primary_monitor([all_, {"left": 5}]) == {"left": 5}


def test_chat_goes_to_pc_window_and_pc_can_reply(granted: TestClient, fake_chat_window: FakeChatWindow) -> None:
    granted.get("/api/screen/session")
    granted.post("/api/screen/chat", json={"text": "dir & del C:\\x"}, headers=ORIGIN)
    # Vai para a janela do PC como TEXTO (a janela só exibe, não executa).
    assert fake_chat_window.shown == [
        "* Smartphone (Chrome Android) entrou",  # a janela do PC abre logo que alguém começa a ver
        "Smartphone (Chrome Android): dir & del C:\\x",
    ]

    # Resposta digitada no PC vira mensagem para os aparelhos.
    screen_service.room.post(screen_service.PC_DEVICE_ID, "PC (MEU-PC)", "Oi, estou aqui!")
    msgs = granted.get("/api/screen/session").json()["messages"]
    assert msgs[-1]["deviceName"] == "PC (MEU-PC)" and msgs[-1]["mine"] is False


def test_pc_window_closes_when_nobody_watches(granted: TestClient, fake_chat_window: FakeChatWindow) -> None:
    granted.get("/api/screen/session")
    granted.post("/api/screen/leave", headers=ORIGIN)
    assert fake_chat_window.closed >= 1


def test_pc_replies_become_chat_messages() -> None:
    class Proc:
        stdout = iter(['{"text": "Oi do PC"}\n', "lixo\n", '{"text": ["não é texto"]}\n'])

    screen_service.PcChatWindow()._replies(Proc())  # type: ignore[arg-type]
    texts = [(m.device_id, m.text) for m in screen_service.room.recent()]
    assert texts == [(screen_service.PC_DEVICE_ID, "Oi do PC")]
