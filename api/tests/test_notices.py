"""Avisos: a cifra do Web Push, quem recebe o quê e o arquivo compartilhado."""

import asyncio
import json
from pathlib import Path

import pytest
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature
from fastapi.testclient import TestClient

from app.ant import service, store
from app.core.db import connect
from app.routers import notices
from app.services import access_service, auth_service, notice_service, push_service

ORIGIN = {"Origin": "http://127.0.0.1"}
ENDPOINT = "https://fcm.googleapis.com/fcm/send/abc"
# RFC 8291, seção 5 e apêndice A.
P256DH = "BCVxsr7N_eNgVRqvHtD0zTZsEc6-VV-JvLexhqUzORcxaOzi6-AYWXvTBHm4bjyPjs7Vd8pZGH6SRpkNtoIAiw4"
AUTH = "BTBZMqHH6r4Tts7J_aSIgg"
SUBSCRIPTION = {"endpoint": ENDPOINT, "keys": {"p256dh": P256DH, "auth": AUTH}, "language": "en"}
PLAN = {"name": "Loja", "objective": "x", "libraries": [], "orchestrator": None, "folder": "", "level": "edit", "budgetUsd": None, "repeat": 1, "endTime": "",
        "references": [], "workers": [{"name": "ant", "role": "", "executor": "claude_code", "model": "", "area": "", "after": [], "mcps": None}],
        "tasks": [{"title": "Publicar o site", "worker": "ant", "depends": [], "approval": True}]}


@pytest.fixture
def sent(monkeypatch: pytest.MonkeyPatch) -> list[dict]:
    found: list[dict] = []
    monkeypatch.setattr(push_service, "deliver", lambda sub, message: found.append(message))
    monkeypatch.setattr(notice_service.threading, "Thread", Now)
    return found


class Now:
    """Roda na hora, para o teste ver o efeito."""

    def __init__(self, target, args, **_) -> None:  # type: ignore[no-untyped-def]
        self.start = lambda: target(*args)


def test_encryption_matches_the_rfc() -> None:
    private = int.from_bytes(push_service._unb64("yfWPiYE-n46HLnH0KqZOF1fJJU3MYrct3AELtAQ-oRw"))
    body = push_service.encrypt(b"When I grow up, I want to be a watermelon", P256DH, AUTH,
                                ec.derive_private_key(private, ec.SECP256R1()), push_service._unb64("DGv6ra1nlYgDCS1FRnbzlw"))
    assert push_service._b64(body) == (
        "DGv6ra1nlYgDCS1FRnbzlwAAEABBBP4z9KsN6nGRTbVYI_c7VJSPQTBtkgcy27mlmlMoZIIgDll6e3vCYLocInmYWAmS6TlzAC8wEqKK6PBru3jl7A_yl95bQpu6cVPTpK4Mqgkf1CXztLVBSt2Ks3oZwbuwXPXLWyouBWLVWGNWQexSgSxsj_Qulcy4a-fN")


def test_request_is_signed_with_the_pc_key() -> None:
    token = push_service._authorization(ENDPOINT).split("t=")[1].split(",")[0]
    head, claims, signature = token.split(".")
    raw = push_service._unb64(signature)
    key = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), push_service._unb64(push_service.public_key()))
    key.verify(encode_dss_signature(int.from_bytes(raw[:32]), int.from_bytes(raw[32:])), f"{head}.{claims}".encode(), ec.ECDSA(hashes.SHA256()))
    assert json.loads(push_service._unb64(claims))["aud"] == "https://fcm.googleapis.com"


def test_only_browser_services_are_accepted(paired: TestClient) -> None:
    for bad in ("https://127.0.0.1/fcm/send/abc", "http://fcm.googleapis.com/fcm/send", "https://fcm.googleapis.com.evil.net/x",
                "https://evilpush.apple.com/aaaaaaa", "https://fcm.googleapis.com:8443/fcm/send"):
        assert paired.post("/api/push", json={**SUBSCRIPTION, "endpoint": bad}, headers=ORIGIN).status_code == 422, bad
    assert paired.post("/api/push", json={**SUBSCRIPTION, "keys": {"p256dh": "A" * 87, "auth": AUTH}}, headers=ORIGIN).status_code == 422
    assert paired.post("/api/push", json=SUBSCRIPTION, headers=ORIGIN).status_code == 204
    assert len(push_service.subscriptions()) == 1


def test_push_needs_a_paired_device(client: TestClient) -> None:
    assert client.get("/api/push").status_code == 401
    assert client.post("/api/push", json=SUBSCRIPTION, headers=ORIGIN).status_code == 401
    assert client.get("/api/notices/events").status_code == 401
    assert client.get("/api/update").status_code == 401


def test_approval_goes_only_to_granted_devices(paired: TestClient, sent: list[dict]) -> None:
    device = auth_service.list_devices()[0].id
    paired.post("/api/push", json=SUBSCRIPTION, headers=ORIGIN)
    plan = store.create(service.check(json.loads(json.dumps(PLAN))))
    before = notice_service.last_id

    store.ask_approval(plan, 1, "Publicar o site")
    assert sent == [] and notice_service.after(before, device, "pt") == []

    access_service.grant(device, 24)
    with connect() as db:
        db.execute("UPDATE ant_tasks SET status = 'pending'")
    store.ask_approval(plan, 1, "Publicar o site")
    (message,) = sent
    assert message["title"] == "Approve T1? · Loja" and message["body"] == "Publicar o site"
    assert (message["plan"], message["task"], message["labels"]["deny"]) == (plan, 1, "Deny")
    assert notice_service.after(before, device, "pt")[-1]["title"] == "Aprovar a T1? · Loja"

    # O botão da notificação usa a rota de sempre: vale uma vez só.
    url = f"/api/sessions/{plan}/tasks/1/approval"
    assert paired.post(url, json={"approved": True}, headers=ORIGIN).status_code == 204
    assert paired.post(url, json={"approved": True}, headers=ORIGIN).status_code == 409


def test_names_with_braces_do_not_break_the_text() -> None:
    notice = {"id": 1, "kind": "approval", "plan": "a", "skip": None, "values": {"plan": "{x}", "task": 2, "title": "usar {0}"}}
    assert notice_service.render(notice, "es")["title"] == "¿Aprobar la T2? · {x}"


def test_pairing_warns_the_other_devices_only(paired: TestClient, sent: list[dict]) -> None:
    paired.post("/api/push", json=SUBSCRIPTION, headers=ORIGIN)
    code, _ = auth_service.create_pairing_code(5)
    before = notice_service.last_id
    old = auth_service.list_devices()[0].id
    assert paired.post("/api/pair", json={"code": code}, headers=ORIGIN).status_code == 204
    new = next(d.id for d in auth_service.list_devices() if d.id != old)
    assert [m["kind"] for m in sent] == ["paired"]
    assert len(notice_service.after(before, old, "pt")) == 1 and notice_service.after(before, new, "pt") == []


def test_removed_device_stops_receiving(paired: TestClient) -> None:
    paired.post("/api/push", json=SUBSCRIPTION, headers=ORIGIN)
    auth_service.revoke(auth_service.list_devices()[0].id)
    with connect() as db:
        assert db.execute("SELECT COUNT(*) AS n FROM push_subscriptions").fetchone()["n"] == 0


def test_stream_sends_what_happens_next(paired: TestClient, sent: list[dict]) -> None:
    device = auth_service.list_devices()[0].id

    async def read() -> str:
        source = notices.stream(device, notice_service.last_id, "en")
        await anext(source)
        notice_service.publish("paired", device="Tablet")
        text = await asyncio.wait_for(anext(source), 5)
        await source.aclose()
        return text

    text = asyncio.run(read())
    assert "event: notice" in text and "Tablet was paired" in text


def test_test_notice_needs_a_subscription(paired: TestClient, sent: list[dict]) -> None:
    assert paired.post("/api/push/test", headers=ORIGIN).status_code == 502
    paired.post("/api/push", json=SUBSCRIPTION, headers=ORIGIN)
    assert paired.post("/api/push/test", headers=ORIGIN).status_code == 204
    assert sent[0]["title"] == "Notifications are on"
    paired.post("/api/push/off", json={"endpoint": ENDPOINT}, headers=ORIGIN)
    assert push_service.subscriptions() == []


def test_shared_files_stay_in_the_plan_folder(granted: TestClient, tmp_path: Path) -> None:
    plan = store.create(service.check(json.loads(json.dumps(PLAN))))

    def send(name: str, data: bytes = b"%PDF") -> str:
        r = granted.put(f"/api/ant/plans/{plan}/files/{name}", content=data, headers=ORIGIN)
        assert r.status_code == 200, r.text
        return r.json()["path"]

    assert send("quadro.pdf") == "recebidos/quadro.pdf"
    assert send("quadro.pdf", b"outro") == "recebidos/quadro (2).pdf"
    assert send("..%5C..%5Cfora.txt") == "recebidos/_.._fora.txt"
    assert send("con.txt") == "recebidos/_con.txt"
    assert send(".env") == "recebidos/env"
    folder = next((tmp_path / "planos").iterdir()) / "trabalho" / "recebidos"
    assert (folder / "quadro.pdf").read_bytes() == b"%PDF" and len(list(folder.iterdir())) == 5
    assert not list(tmp_path.rglob("fora.txt"))


def test_shared_file_limits(paired: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    plan = store.create(service.check(json.loads(json.dumps(PLAN))))
    url = f"/api/ant/plans/{plan}/files/a.txt"
    assert paired.put(url, content=b"x", headers=ORIGIN).status_code == 403  # falta liberar o aparelho
    access_service.grant(auth_service.list_devices()[0].id, 24)
    monkeypatch.setattr("app.routers.ant.MAX_FILE", 10)
    assert paired.put(url, content=b"x" * 11, headers=ORIGIN).status_code == 413
    assert paired.put(url, content=b"x").status_code == 403  # outro site não manda arquivo


def test_share_without_worker_asks_to_retry(client: TestClient) -> None:
    r = client.post("/share/", data={"text": "oi"}, follow_redirects=False)
    assert (r.status_code, r.headers["location"]) == (303, "/share/?retry=1")


def test_update_tells_both_versions(paired: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.services.update_service.available", lambda: "9.0.0")
    assert paired.get("/api/update").json()["latest"] == "9.0.0"
