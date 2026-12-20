from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from app.core import db
from app.services import auth_service
from tests.conftest import ORIGIN


def test_protected_routes_require_pairing(client: TestClient) -> None:
    for path in ("/api/dashboard", "/api/apps", "/api/processes", "/api/volume", "/api/tasks", "/api/devices"):
        assert client.get(path).status_code == 401, path


def test_pair_sets_secure_session_cookie(client: TestClient) -> None:
    code, _ = auth_service.create_pairing_code(5)
    r = client.post("/api/pair", json={"code": code.lower()}, headers=ORIGIN)
    assert r.status_code == 204
    cookie = r.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=strict" in cookie
    assert client.get("/api/devices").status_code == 200


def test_cookie_is_secure_outside_loopback() -> None:
    from app.main import create_app

    c = TestClient(create_app(), base_url="https://meu-pc.tail1234.ts.net")
    code, _ = auth_service.create_pairing_code(5)
    r = c.post("/api/pair", json={"code": code}, headers={"Origin": "https://meu-pc.tail1234.ts.net"})
    assert r.status_code == 204
    assert "secure" in r.headers["set-cookie"].lower()


def test_code_is_single_use(client: TestClient) -> None:
    code, _ = auth_service.create_pairing_code(5)
    assert client.post("/api/pair", json={"code": code}, headers=ORIGIN).status_code == 204
    other = TestClient(client.app, base_url="http://127.0.0.1")
    assert other.post("/api/pair", json={"code": code}, headers=ORIGIN).status_code == 400


def test_expired_code_rejected(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    code, _ = auth_service.create_pairing_code(5)
    later = db.now() + timedelta(minutes=6)
    monkeypatch.setattr(auth_service, "now", lambda: later)
    assert client.post("/api/pair", json={"code": code}, headers=ORIGIN).status_code == 400


def test_only_hashes_stored(client: TestClient) -> None:
    code, _ = auth_service.create_pairing_code(5)
    client.post("/api/pair", json={"code": code}, headers=ORIGIN)
    token = client.cookies.get(auth_service.COOKIE_NAME)
    with db.connect() as conn:
        dump = "".join(str(tuple(r)) for t in ("devices", "pairing_codes") for r in conn.execute(f"SELECT * FROM {t}"))
    assert token and token not in dump
    assert code not in dump


def test_pair_rate_limit(client: TestClient) -> None:
    codes = [client.post("/api/pair", json={"code": "AAAAAAAA"}, headers=ORIGIN).status_code for _ in range(6)]
    assert codes[:5] == [400] * 5
    assert codes[5] == 429


def test_session_expires_after_inactivity(paired: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    later = db.now() + timedelta(days=31)
    monkeypatch.setattr(auth_service, "now", lambda: later)
    assert paired.get("/api/devices").status_code == 401


def test_devices_and_revoke(paired: TestClient) -> None:
    devices = paired.get("/api/devices").json()
    assert len(devices) == 1
    assert devices[0]["current"] is True
    assert devices[0]["name"] == "Smartphone (Chrome Android)"
    r = paired.delete(f"/api/devices/{devices[0]['id']}", headers=ORIGIN)
    assert r.status_code == 204
    assert paired.get("/api/devices").status_code == 401


def test_state_change_requires_same_origin(paired: TestClient) -> None:
    # CSRF: um site aberto no navegador do PC tentando desligar o PC.
    assert paired.post("/api/power/shutdown").status_code == 403
    assert paired.post("/api/power/shutdown", headers={"Origin": "https://evil.example.com"}).status_code == 403
    assert paired.post("/api/power/lock", headers=ORIGIN).status_code == 204


def test_origin_from_local_proxy_forwarded_host(paired: TestClient) -> None:
    # next dev / tailscale serve repassam com X-Forwarded-Host = endereço original.
    headers = {"Origin": "http://192.168.0.10:3000", "X-Forwarded-Host": "192.168.0.10:3000"}
    assert paired.post("/api/power/lock", headers=headers).status_code == 204


def test_user_agent_names() -> None:
    name = auth_service.device_name_from_user_agent
    assert name("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0) Version/17.0 Mobile Safari/604.1") == "Smartphone (Safari iOS)"
    assert name("Mozilla/5.0 (Windows NT 10.0) Chrome/130 Safari/537 Edg/130") == "Computador (Edge Windows)"
    assert name("") == "Aparelho (navegador)"
