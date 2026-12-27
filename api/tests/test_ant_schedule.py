"""Repetir o plano, horário para terminar e a ordem entre os agentes."""

from datetime import datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.ant import board, service, store
from app.core import db
from app.services import chat_service
from tests.conftest import ORIGIN
from tests.test_ant import ai, folder, new, plan, run, wait  # noqa: F401 - ai é fixture

DEV = {"name": "dev", "executor": "claude_code"}
REV = {"name": "rev", "executor": "claude_code"}


def panel(client: TestClient, plan_id: str) -> dict[str, Any]:
    return client.get(f"/api/sessions/{plan_id}/painel").json()


def change(client: TestClient, plan_id: str, **values: Any) -> Any:
    return client.patch(f"/api/ant/plans/{plan_id}", json=values, headers=ORIGIN)


def test_plan_repeats(granted: TestClient, ai: dict) -> None:  # noqa: F811
    p = new(granted, workers=[DEV], tasks=[{"title": "a", "worker": "dev"}, {"title": "b", "worker": "dev", "depends": [1]}], repeat=3)
    assert (p["repeat"], p["round"], p["endTime"], p["endsAt"]) == (3, 1, "", None)
    out = run(granted, p["id"])
    assert (out["status"], out["round"]) == ("done", 3) and all(t["status"] == "done" for t in out["tasks"])
    assert [(r["round"], r["number"], r["attempt"]) for r in out["runs"]] == [(r, n, 1) for r in (1, 2, 3) for n in (1, 2)]
    assert "Esta é a rodada" not in ai["cli"][1][1] and "Esta é a rodada 2 de 3" in ai["cli"][2][1]
    assert [e["text"] for e in out["events"] if e["text"].startswith("Rodada")] == ["Rodada 2 de 3 iniciada", "Rodada 3 de 3 iniciada"]
    assert "Rodada 3 de 3" in (folder(p["id"]) / "plan.md").read_text(encoding="utf-8")
    now = panel(granted, p["id"])
    assert (now["round"], now["repeat"], now["runs"]) == (3, 3, 6) and [t["attempts"] for t in now["tasks"]] == [1, 1]
    listed = granted.get("/api/ant/plans").json()[0]
    assert (listed["round"], listed["repeat"], listed["done"]) == (3, 3, 2)
    # Concluído: mais repetições devolvem o que fazer; menos que as já feitas não dá.
    url = f"/api/ant/plans/{p['id']}"
    assert granted.post(f"{url}/start", headers=ORIGIN).status_code == 409
    assert change(granted, p["id"], repeat=2).status_code == 422
    assert change(granted, p["id"], repeat=4).json()["status"] == "stopped"
    assert change(granted, p["id"], repeat=3).json()["status"] == "done"
    change(granted, p["id"], repeat=4)
    assert run(granted, p["id"])["round"] == 4 and len(ai["cli"]) == 8


def test_round_starts_even_with_the_copy_locked(granted: TestClient, ai: dict, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    """Os [x] que sobraram no plan.md da rodada 1 não podem pular a rodada 2."""
    p = new(granted, workers=[DEV], tasks=[{"title": "a", "worker": "dev"}], repeat=2)
    real = board.write
    monkeypatch.setattr(board, "write", lambda i: store.load(i)["round"] == 1 and real(i))  # type: ignore[index]
    assert run(granted, p["id"])["status"] == "done" and len(ai["cli"]) == 2


def test_failure_does_not_start_another_round(granted: TestClient, ai: dict) -> None:  # noqa: F811
    p = new(granted, tasks=[{"title": "a", "worker": "api"}], repeat=5)  # sem resposta: o modelo falha
    out = run(granted, p["id"])
    assert (out["status"], out["round"], len(out["runs"])) == ("failed", 1, 1)


def test_approval_is_asked_again_each_round(granted: TestClient, ai: dict) -> None:  # noqa: F811
    p = new(granted, workers=[DEV], tasks=[{"title": "a", "worker": "dev", "approval": True}], repeat=2)
    granted.post(f"/api/ant/plans/{p['id']}/start", headers=ORIGIN)
    for number in (1, 2):
        wait(lambda n=number: (now := panel(granted, p["id"]))["round"] == n and now["columns"]["aprovacao"] == 1)
        granted.post(f"/api/sessions/{p['id']}/tasks/1/approval", json={"approved": True}, headers=ORIGIN)
    wait(lambda: service._session is None)
    assert len(ai["cli"]) == 2


def test_budget_covers_all_rounds(granted: TestClient, ai: dict) -> None:  # noqa: F811
    p = new(granted, workers=[DEV], tasks=[{"title": "a", "worker": "dev"}], repeat=10, budgetUsd=0.05)
    out = run(granted, p["id"])
    assert (out["status"], len(out["runs"]), out["round"]) == ("budget", 2, 3)
    left = granted.get(f"/api/ant/plans/{p['id']}/estimate").json()
    assert left["tasks"][0]["times"] == 8 and left["usd"] == pytest.approx(0.24)


def test_stops_at_the_end_time(granted: TestClient, ai: dict, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    monkeypatch.setattr(chat_service, "_run_cli", lambda chat, *_: wait(lambda: chat.stopping))
    p = new(granted, workers=[DEV], tasks=[{"title": "a", "worker": "dev"}], repeat=100, endTime="18:00")
    end = datetime.now() + timedelta(seconds=1)
    monkeypatch.setattr(service, "_next", lambda _: end)
    out = run(granted, p["id"])
    assert datetime.now() >= end
    assert (out["status"], out["tasks"][0]["status"], out["runs"][0]["status"]) == ("time", "pending", "stopped")
    assert "18:00" in out["events"][-1]["text"]


def test_next_end_time() -> None:
    now = datetime.now()
    for minutes in (-2, 2):
        wanted = now + timedelta(minutes=minutes)
        found = service._next(wanted.strftime("%H:%M"))
        assert found and now < found <= now + timedelta(days=1) and (found.hour, found.minute) == (wanted.hour, wanted.minute)


def test_agent_waits_for_another_to_end(granted: TestClient, ai: dict) -> None:  # noqa: F811
    tasks = [{"title": "conferir", "worker": "rev"}, {"title": "a", "worker": "dev"}, {"title": "b", "worker": "dev"}]
    p = new(granted, workers=[{**REV, "after": ["dev"]}, DEV], tasks=tasks, repeat=2)
    assert p["workers"][0]["after"] == ["dev"]
    before = panel(granted, p["id"])["tasks"]
    assert [(t["column"], t["reason"]) for t in before] == [("bloqueado", "espera dev encerrar"), ("livre", ""), ("livre", "")]
    text = (folder(p["id"]) / "plan.md").read_text(encoding="utf-8")
    assert "- rev: geral (depois de: dev)" in text and "- Repetir: 2" in text
    assert [r["number"] for r in run(granted, p["id"])["runs"]] == [2, 3, 1, 2, 3, 1]


def test_waits_through_an_agent_without_tasks(granted: TestClient, ai: dict) -> None:  # noqa: F811
    team = [{**REV, "after": ["meio"]}, {"name": "meio", "executor": "codex", "after": ["dev"]}, DEV]
    p = new(granted, workers=team, tasks=[{"title": "x", "worker": "rev"}, {"title": "a", "worker": "dev"}])
    assert [r["number"] for r in run(granted, p["id"])["runs"]] == [2, 1]


@pytest.mark.parametrize("values", [
    {"workers": [{**DEV, "after": ["dev"]}]}, {"workers": [{**DEV, "after": ["ninguem"]}]},
    {"workers": [{**DEV, "after": ["rev"]}, {**REV, "after": ["dev"]}]},
    # dev só depois de rev, mas a tarefa de rev depende da de dev
    {"workers": [{**DEV, "after": ["rev"]}, REV], "tasks": [{"title": "a", "worker": "dev"}, {"title": "b", "worker": "rev", "depends": [1]}]},
    {"repeat": 0}, {"repeat": 101}, {"endTime": "24:00"}, {"endTime": "6pm"},
])
def test_schedule_is_checked(granted: TestClient, ai: dict, values: dict) -> None:  # noqa: F811
    body = plan(**{"tasks": [{"title": "a", "worker": "dev"}], "workers": [DEV], **values})
    assert granted.post("/api/ant/plans", json=body, headers=ORIGIN).status_code == 422


def test_change_schedule_later(granted: TestClient, ai: dict) -> None:  # noqa: F811
    p = new(granted, workers=[{**DEV, "after": ["rev"]}, REV], tasks=[{"title": "a", "worker": "dev"}])
    r = change(granted, p["id"], endTime="06:30").json()
    assert (r["endTime"], r["repeat"], r["level"]) == ("06:30", 1, p["level"]) and r["endsAt"].endswith("Z")
    assert "- Terminar até: 06:30" in (folder(p["id"]) / "plan.md").read_text(encoding="utf-8")
    assert change(granted, p["id"], endTime="").json()["endsAt"] is None
    assert change(granted, p["id"], endTime="7h").status_code == 422
    # Uma tarefa nova também não pode travar a ordem dos agentes.
    bad = {"tasks": [{"title": "b", "worker": "rev", "depends": [1]}]}
    assert granted.post(f"/api/ant/plans/{p['id']}/tasks", json=bad, headers=ORIGIN).status_code == 422


def test_database_from_before_gets_the_columns(granted: TestClient, ai: dict) -> None:  # noqa: F811
    p = new(granted, workers=[DEV], tasks=[{"title": "a", "worker": "dev"}])
    run(granted, p["id"])
    before = granted.get(f"/api/ant/plans/{p['id']}").json()
    with db.connect() as conn:
        for table, column in (("projects", "repeat_times"), ("projects", "round"), ("projects", "end_time"), ("workers", "after"), ("runs", "round")):
            conn.execute(f"ALTER TABLE ant_{table} DROP COLUMN {column}")
    db.database().close()
    db._open.cache_clear()
    assert granted.get(f"/api/ant/plans/{p['id']}").json() == before
    again = new(granted, workers=[DEV], tasks=[{"title": "a", "worker": "dev"}], repeat=2)
    assert run(granted, again["id"])["round"] == 2
