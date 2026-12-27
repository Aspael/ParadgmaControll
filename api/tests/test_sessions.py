"""Painel do modo Ant: resumo, aprovação, bloqueio e eventos ao vivo."""

import asyncio
import json
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.ant import adapters, service, store
from app.routers import sessions
from app.services import access_service, chat_service
from tests.conftest import ORIGIN
from tests.test_ant import ai, new, run, say, wait  # noqa: F401 - ai é fixture


def panel(client: TestClient, plan_id: str) -> dict[str, Any]:
    r = client.get(f"/api/sessions/{plan_id}/painel")
    assert r.status_code == 200, r.text
    return r.json()


def columns(p: dict[str, Any]) -> list[tuple[str, str, int]]:
    return [(t["column"], t["reason"], t["attempts"]) for t in p["tasks"]]


def decide(client: TestClient, plan_id: str, number: int, approved: bool) -> int:
    return client.post(f"/api/sessions/{plan_id}/tasks/{number}/approval", json={"approved": approved}, headers=ORIGIN).status_code


def test_panel_sums_runs(granted: TestClient, ai: dict) -> None:  # noqa: F811
    p = new(granted, budgetUsd=1)
    before = panel(granted, p["id"])
    assert columns(before) == [("livre", "", 0), ("bloqueado", "precisa de T1", 0)] and before["runs"] == 0
    ai["replies"] = []  # falha na 1ª sessão
    run(granted, p["id"])
    failed = panel(granted, p["id"])
    assert failed["tasks"][0]["column"] == "bloqueado" and "falhou" in failed["tasks"][0]["reason"]
    ai["replies"] = [say("ok")]
    run(granted, p["id"])
    done = panel(granted, p["id"])
    assert columns(done) == [("feito", "", 2), ("feito", "", 1)]
    assert done["progress"] == {"done": 2, "total": 2, "percent": 100}
    assert done["columns"] == {"livre": 0, "executando": 0, "aprovacao": 0, "bloqueado": 0, "feito": 2}
    # 100 tokens a US$ 1 + 10 a US$ 10 por milhão, mais US$ 0,03 do programa.
    assert done["cost"]["sessionUsd"] == pytest.approx(0.0302) and done["cost"]["budgetUsd"] == 1
    assert [(m["agent"], m["model"], m["runs"], m["costUsd"]) for m in done["models"]] == [
        ("Anthropic (API)", "claude-haiku-5-5", 2, pytest.approx(0.0002)), ("Claude Code", "", 1, pytest.approx(0.03))]
    assert [(a["worker"], a["doing"], a["runs"]) for a in done["agents"]] == [("api", "Terminou", 2), ("revisor", "Terminou", 1)]
    runs = granted.get(f"/api/sessions/{p['id']}/runs").json()
    assert [(r["number"], r["attempt"], r["status"], r["worker"]) for r in runs] == [
        (2, 1, "done", "revisor"), (1, 2, "done", "api"), (1, 1, "failed", "api")]
    wait(lambda: panel(granted, p["id"])["neurix"]["estimateUsd"] is not None)
    assert granted.get("/api/sessions/nada/painel").status_code == 404


def test_approval_waits_and_other_tasks_go_on(granted: TestClient, ai: dict) -> None:  # noqa: F811
    p = new(granted, tasks=[{"title": "publicar", "worker": "revisor", "approval": True}, {"title": "outra", "worker": "revisor"},
                            {"title": "apagar", "worker": "revisor", "approval": True}])
    assert decide(granted, p["id"], 1, True) == 409  # ainda não pediu
    assert granted.get("/api/sessions/active").json() is None
    granted.post(f"/api/ant/plans/{p['id']}/start", headers=ORIGIN)
    wait(lambda: panel(granted, p["id"])["columns"] == {"livre": 0, "executando": 0, "aprovacao": 2, "bloqueado": 0, "feito": 1})
    live = granted.get("/api/sessions/active").json()
    assert live["id"] == p["id"] and live["status"] == "running" and live["agents"][1]["doing"] == "T1 espera a sua aprovação"
    assert decide(granted, p["id"], 1, True) == 204 and decide(granted, p["id"], 1, True) == 409
    wait(lambda: panel(granted, p["id"])["columns"]["feito"] == 2)
    assert decide(granted, p["id"], 3, False) == 204
    wait(lambda: service._session is None)
    end = panel(granted, p["id"])
    assert columns(end)[2] == ("bloqueado", "precisa de aprovação: você recusou", 0) and end["status"] == "failed"
    kinds = [(e["kind"], e["task"], e["status"]) for e in store.events_after(p["id"], 0)]
    assert ("approval.request", 1, "approval") in kinds and ("task.update", 3, "blocked") in kinds and kinds[-1][0] == "session.update"
    assert len(ai["cli"]) == 2


def test_stop_while_waiting_for_approval(granted: TestClient, ai: dict) -> None:  # noqa: F811
    p = new(granted, tasks=[{"title": "a", "worker": "revisor", "approval": True}])
    granted.post(f"/api/ant/plans/{p['id']}/start", headers=ORIGIN)
    wait(lambda: panel(granted, p["id"])["columns"]["aprovacao"] == 1)
    granted.post(f"/api/ant/plans/{p['id']}/stop", headers=ORIGIN)
    wait(lambda: service._session is None)
    # Aprovar com a sessão parada vale para a próxima.
    assert decide(granted, p["id"], 1, True) == 204
    assert run(granted, p["id"])["status"] == "done"


def test_worker_says_what_it_needs(granted: TestClient, ai: dict) -> None:  # noqa: F811
    ai["replies"] = [say(tool="bloquear_tarefa", precisa="a senha do servidor de teste"), say("parei")]
    p = new(granted)
    run(granted, p["id"])
    assert columns(panel(granted, p["id"])) == [
        ("bloqueado", "precisa: a senha do servidor de teste", 1), ("bloqueado", "precisa de T1", 0)]
    assert ai["cli"] == []


def test_cost_shows_while_running(granted: TestClient, ai: dict, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    def slow(chat: Any, *_: Any) -> None:
        chat.tool_call("1", "Read", "a.txt")
        chat.usage(500, None, 0.03, "estimated")
        wait(lambda: chat.stopping)

    monkeypatch.setattr(chat_service, "_run_cli", slow)
    p = new(granted, tasks=[{"title": "a", "worker": "revisor"}])
    granted.post(f"/api/ant/plans/{p['id']}/start", headers=ORIGIN)
    wait(lambda: panel(granted, p["id"])["cost"]["sessionUsd"] == 0.03)
    now = panel(granted, p["id"])
    assert now["tasks"][0]["column"] == "executando" and now["models"][0]["running"]
    assert now["agents"][1]["doing"] == "T1 · Read a.txt"
    granted.post(f"/api/ant/plans/{p['id']}/stop", headers=ORIGIN)
    wait(lambda: service._session is None)


def test_live_stream(granted: TestClient, ai: dict, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    monkeypatch.setattr(sessions, "TICK", 0.01)
    p = new(granted)
    store.event(p["id"], "um")
    (device,) = {g.device_id for g in access_service.grants()}

    async def read() -> list[str]:
        got = []
        source = sessions.stream(p["id"], device, 0)
        async for text in source:
            got.append(text)
            if len(got) == 2:
                store.claim(p["id"], 1, p["workers"][0], 1, "T1 → api")
            if len(got) == 3:
                monkeypatch.setattr(sessions, "KEEPALIVE", 0)
                access_service.revoke(device)  # perdeu a liberação: a transmissão acaba
        return got

    got = asyncio.run(asyncio.wait_for(read(), 10))
    assert got[0].startswith("retry:") and "event: log\n" in got[1] and "event: task.update\n" in got[2]
    data = json.loads(got[2].split("data: ")[1])
    assert (data["task"], data["status"]) == (1, "running") and f"id: {data['id']}\n" in got[2]


def test_needs_granted_device(paired: TestClient) -> None:
    for path in ("x/painel", "x/runs", "x/events"):
        assert paired.get(f"/api/sessions/{path}").status_code == 403
    assert paired.post("/api/sessions/x/tasks/1/approval", json={"approved": True}, headers=ORIGIN).status_code == 403
    assert paired.get("/api/sessions/active").json() is None
    assert adapters.NAMES
