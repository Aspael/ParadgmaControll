"""Liberação por tempo e desligamento agendado."""

from datetime import timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import __main__ as cli
from app.core.db import connect, iso, now
from app.desktop.panel import PanelApi, PanelError
from app.services import access_service, auth_service, schedule_service
from tests.conftest import ORIGIN, FakeBackend


class FakeServer:
    def state(self) -> str:
        return "stopped"


def device_id() -> str:
    return auth_service.list_devices()[0].id


def redeem(c: TestClient, code: str):  # type: ignore[no-untyped-def]
    return c.post("/api/access/redeem", json={"code": code}, headers=ORIGIN)


def put_schedule(c: TestClient, **ahead: float):  # type: ignore[no-untyped-def]
    return c.put("/api/power/schedule", json={"at": iso(now() + timedelta(**ahead))}, headers=ORIGIN)


def set_at(seconds: float) -> None:
    with connect() as db:
        db.execute("UPDATE shutdown_schedule SET at = ?", (iso(now() + timedelta(seconds=seconds)),))


# --- Liberação ---------------------------------------------------------------

def test_actions_need_grant(paired: TestClient, fake_pc: FakeBackend) -> None:
    assert paired.get("/api/screen/frame.jpg").status_code == 403
    assert paired.get("/api/screen/session").status_code == 403
    assert paired.post("/api/screen/chat", json={"text": "oi"}, headers=ORIGIN).status_code == 403
    assert paired.post("/api/screenshot", headers=ORIGIN).status_code == 403
    assert paired.get("/api/screenshots/x.png").status_code == 403
    assert paired.post("/api/power/shutdown", headers=ORIGIN).status_code == 403
    assert put_schedule(paired, hours=1).status_code == 403
    assert fake_pc.calls == []
    assert paired.get("/api/volume").status_code == 200  # o resto continua igual


def test_request_code_and_expiry(paired: TestClient) -> None:
    assert paired.get("/api/access").json() == {"grantedUntil": None, "pending": False, "hours": 24, "codeMinutes": 5}
    assert paired.post("/api/access/request", headers=ORIGIN).status_code == 204
    assert paired.get("/api/access").json()["pending"] is True
    code, _ = access_service.create_code(device_id(), 5)
    assert redeem(paired, "ERRADO12").status_code == 403
    out = redeem(paired, f"{code[:4]} {code[4:]}".lower())
    assert out.status_code == 200 and out.json()["grantedUntil"] and not out.json()["pending"]
    assert paired.post("/api/screenshot", headers=ORIGIN).status_code == 200
    assert redeem(paired, code).status_code == 403  # uso único
    with connect() as db:
        db.execute("UPDATE access_grants SET expires_at = ?", (iso(now() - timedelta(seconds=5)),))
    assert paired.post("/api/screenshot", headers=ORIGIN).status_code == 403


def test_code_only_for_its_device_and_in_time(paired: TestClient) -> None:
    other, _ = access_service.create_code("outro", 5)
    assert redeem(paired, other).status_code == 403
    late, _ = access_service.create_code(device_id(), -1)
    assert redeem(paired, late).status_code == 403


def test_code_attempts_are_limited(paired: TestClient) -> None:
    assert [redeem(paired, "ERRADO12").status_code for _ in range(6)] == [403] * 5 + [429]


def test_removing_device_removes_grant(granted: TestClient) -> None:
    me = device_id()
    assert auth_service.revoke(me)
    assert access_service.granted_until(me) is None


def test_panel(paired: TestClient) -> None:
    api = PanelApi(FakeServer())  # type: ignore[arg-type]
    me = device_id()
    with pytest.raises(PanelError):
        api.access_authorize(me)
    paired.post("/api/access/request", headers=ORIGIN)
    assert [r["deviceId"] for r in api.access()["requests"]] == [me]
    out = api.access_authorize(me)
    assert out["hours"] == 24 and redeem(paired, out["code"]).status_code == 200
    assert [g["deviceId"] for g in api.access()["grants"]] == [me]
    api.access_revoke(me)
    assert paired.post("/api/screenshot", headers=ORIGIN).status_code == 403
    with pytest.raises(PanelError):
        api.access_revoke(me)


def test_primary_phone_needs_no_code(paired: TestClient) -> None:
    api = PanelApi(FakeServer())  # type: ignore[arg-type]
    me = device_id()
    paired.post("/api/access/request", headers=ORIGIN)
    api.set_primary(me, True)
    assert api.access() == {"requests": [], "grants": [], "primary": me}
    assert paired.get("/api/access").json()["grantedUntil"] == access_service.NO_EXPIRY
    assert paired.post("/api/screenshot", headers=ORIGIN).status_code == 200
    api.set_primary(me, False)
    assert paired.post("/api/screenshot", headers=ORIGIN).status_code == 403
    with pytest.raises(PanelError):
        api.set_primary(me, False)


def test_only_one_primary_phone(paired: TestClient) -> None:
    me = device_id()
    other, _ = auth_service.pair(auth_service.create_pairing_code(5)[0], "Outro")  # type: ignore[misc]
    assert access_service.set_primary(me) and access_service.set_primary(other.id)
    assert paired.post("/api/screenshot", headers=ORIGIN).status_code == 403
    assert not access_service.set_primary("nao-existe")
    # Remover o aparelho tira também o papel de principal.
    auth_service.revoke(other.id)
    assert access_service.primary() is None and access_service.granted_until(other.id) is None


def test_primary_has_no_http_route(paired: TestClient) -> None:
    for path in ("/api/access/primary", "/api/devices/primary"):
        assert paired.post(path, json={"on": True}, headers=ORIGIN).status_code in (404, 405)


def test_cli(paired: TestClient, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], isolated: Path) -> None:
    def run(*args: str) -> str:
        monkeypatch.setattr("sys.argv", ["paradgma", "remote", "access", *args])
        cli.main()
        return capsys.readouterr().out

    with pytest.raises(SystemExit):
        run("authorize")
    paired.post("/api/access/request", headers=ORIGIN)
    line = next(x for x in run("authorize").splitlines() if "Código para" in x)
    assert redeem(paired, line.rsplit(":", 1)[1].strip()).status_code == 200
    assert "Liberado" in run()
    assert "1 aparelho" in run("revoke")
    assert access_service.grants() == []
    access_service.set_primary(device_id())
    assert "celular principal" in run()
    assert "1 aparelho" in run("revoke")
    assert access_service.primary() is None


# --- Desligamento agendado -----------------------------------------------------

def test_schedule_fires_once_at_the_exact_time(granted: TestClient, fake_pc: FakeBackend) -> None:
    r = put_schedule(granted, days=2)
    assert r.status_code == 200 and granted.get("/api/power/schedule").json() == r.json()
    schedule_service.tick()
    assert fake_pc.calls == []  # ainda não está na hora
    set_at(40)
    schedule_service.tick()
    schedule_service.tick()
    assert len(fake_pc.calls) == 1 and 38 <= int(fake_pc.calls[0].split(":")[1]) <= 40
    assert granted.get("/api/power/schedule").json()["warning"] is True
    # Nos segundos finais ainda dá para cancelar.
    assert granted.delete("/api/power/schedule", headers=ORIGIN).status_code == 204
    assert fake_pc.shutdown_pending is False
    assert granted.get("/api/power/schedule").json()["at"] is None


def test_tick_wakes_up_60_seconds_before(granted: TestClient) -> None:
    put_schedule(granted, days=2)
    set_at(63)
    assert 1 <= schedule_service.tick() <= 3


def test_missed_schedule_never_fires_late(granted: TestClient, fake_pc: FakeBackend) -> None:
    put_schedule(granted, hours=1)
    set_at(-30)
    schedule_service.tick()
    assert fake_pc.calls == []
    assert granted.get("/api/power/schedule").json()["at"] is None
    assert granted.get("/api/tasks").json()[0]["status"] == "failed"


def test_schedule_limits_replace_and_cancel(granted: TestClient, fake_pc: FakeBackend) -> None:
    assert put_schedule(granted, minutes=-5).status_code == 422
    assert put_schedule(granted, seconds=60).status_code == 422
    assert put_schedule(granted, days=400).status_code == 422
    naive = granted.put("/api/power/schedule", json={"at": "2030-01-01T10:00:00"}, headers=ORIGIN)
    assert naive.status_code == 422  # sem fuso não dá para saber a hora exata
    put_schedule(granted, hours=1)
    second = put_schedule(granted, hours=3).json()
    assert granted.get("/api/power/schedule").json() == second
    # Cancelar continua possível mesmo depois de a liberação acabar.
    access_service.revoke(device_id())
    assert granted.delete("/api/power/schedule", headers=ORIGIN).status_code == 204
    assert granted.delete("/api/power/schedule", headers=ORIGIN).status_code == 409
    assert fake_pc.calls == []
