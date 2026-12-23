from fastapi.testclient import TestClient

from tests.conftest import ORIGIN, FakeBackend


def test_volume(paired: TestClient) -> None:
    assert paired.get("/api/volume").json() == {"level": 40, "muted": False}
    r = paired.put("/api/volume", json={"level": 75}, headers=ORIGIN)
    assert r.json() == {"level": 75, "muted": False}
    assert paired.put("/api/volume", json={"muted": True}, headers=ORIGIN).json()["muted"] is True
    assert paired.put("/api/volume", json={"level": 150}, headers=ORIGIN).status_code == 422
    assert paired.put("/api/volume", json={}, headers=ORIGIN).status_code == 422


def test_lock_and_suspend(paired: TestClient, fake_pc: FakeBackend) -> None:
    assert paired.post("/api/power/lock", headers=ORIGIN).status_code == 204
    assert paired.post("/api/power/suspend", headers=ORIGIN).status_code == 204
    assert fake_pc.calls == ["lock", "suspend"]


def test_shutdown_is_delayed_and_cancellable(paired: TestClient, fake_pc: FakeBackend) -> None:
    assert paired.post("/api/power/shutdown", headers=ORIGIN).status_code == 204
    assert fake_pc.calls == ["shutdown:60"]
    assert paired.post("/api/power/shutdown/cancel", headers=ORIGIN).status_code == 204
    assert paired.post("/api/power/shutdown/cancel", headers=ORIGIN).status_code == 409
    requests = [t["request"] for t in paired.get("/api/tasks").json()]
    assert requests[:2] == ["Cancelar o desligamento", "Desligar o PC"]


def test_screenshot(paired: TestClient) -> None:
    shot = paired.post("/api/screenshot", headers=ORIGIN).json()
    assert shot["url"].startswith("/api/screenshots/")
    img = paired.get(shot["url"])
    assert img.status_code == 200 and img.headers["content-type"] == "image/png"
    assert img.headers["cache-control"] == "no-store"
    assert paired.get("/api/screenshots/nao-existe.png").status_code == 404


def test_screenshot_requires_session(paired: TestClient) -> None:
    url = paired.post("/api/screenshot", headers=ORIGIN).json()["url"]
    paired.cookies.clear()
    assert paired.get(url).status_code == 401


def test_tasks_and_integrations_without_ai(paired: TestClient) -> None:
    task = paired.post("/api/tasks", json={"request": "abra o chrome"}, headers=ORIGIN)
    assert task.status_code == 503
    assert all(i["connected"] is False for i in paired.get("/api/integrations").json())
    r = paired.post("/api/integrations/claude_code/connect", json={"url": "http://127.0.0.1:1"}, headers=ORIGIN)
    assert r.status_code == 501
