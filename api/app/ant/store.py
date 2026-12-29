"""Plano, tarefas (tasks), tentativas (runs), quadro e eventos no banco. É a fonte da
verdade: o state do grafo, os arquivos .md e a tela só espelham o que está aqui."""

from __future__ import annotations

import json
import secrets
from typing import Any

from app.core.db import connect, iso, now
from app.dbkit import Connection, IntegrityError, Row
from app.services import notice_service, ntfy_service

MAX_EVENTS = 300  # por plano

version = 0  # sobe a cada evento: quem transmite ao vivo só vai ao banco quando muda


def _stamp() -> str:
    return iso(now())


def create(plan: dict[str, Any]) -> str:
    project_id = secrets.token_hex(4)
    with connect() as db:
        db.execute(
            "INSERT INTO ant_projects (id, name, objective, libraries, orchestrator, folder, level, budget_usd, repeat_times, end_time, created_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (project_id, plan["name"], plan["objective"], json.dumps(plan["libraries"], ensure_ascii=False),
             json.dumps(plan["orchestrator"]), plan["folder"], plan["level"], plan["budgetUsd"],
             plan["repeat"], plan["endTime"], _stamp()))
        db.executemany(
            "INSERT INTO ant_workers (project_id, name, role, executor, model, area, after, mcps) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            [(project_id, w["name"], w["role"], w["executor"], w["model"], w["area"], json.dumps(w["after"]), json.dumps(w["mcps"])) for w in plan["workers"]])
        db.executemany(
            "INSERT INTO ant_tasks (project_id, number, title, worker, depends, approval) VALUES (?, ?, ?, ?, ?, ?)",
            [(project_id, t["number"], t["title"], t["worker"], json.dumps(t["depends"]), "needed" if t["approval"] else "")
             for t in plan["tasks"]])
    return project_id


def list_projects() -> list[dict[str, Any]]:
    with connect() as db:
        rows = db.execute(
            "SELECT p.id, p.name, p.status, p.created_at, p.repeat_times, p.round, COUNT(t.number) AS total, COUNT(CASE WHEN t.status = 'done' THEN 1 END) AS done"
            " FROM ant_projects p LEFT JOIN ant_tasks t ON t.project_id = p.id"
            " GROUP BY p.id, p.name, p.status, p.created_at, p.repeat_times, p.round, p.rowid ORDER BY p.created_at DESC, p.rowid DESC LIMIT 50").fetchall()
    return [{"id": r["id"], "name": r["name"], "status": r["status"], "createdAt": r["created_at"],
             "repeat": r["repeat_times"], "round": r["round"], "total": r["total"], "done": r["done"]} for r in rows]


def load(project_id: str) -> dict[str, Any] | None:
    with connect() as db:
        p = db.execute("SELECT * FROM ant_projects WHERE id = ?", (project_id,)).fetchone()
        if p is None:
            return None

        def rows(sql: str) -> list[Row]:
            return db.execute(sql, (project_id,)).fetchall()

        workers = rows("SELECT * FROM ant_workers WHERE project_id = ? ORDER BY rowid")
        tasks = rows("SELECT * FROM ant_tasks WHERE project_id = ? ORDER BY number")
        runs = rows("SELECT * FROM ant_runs WHERE project_id = ? ORDER BY id")
        events = rows("SELECT * FROM ant_events WHERE project_id = ? ORDER BY id")
    return {
        "id": p["id"], "name": p["name"], "objective": p["objective"], "libraries": json.loads(p["libraries"]),
        "orchestrator": json.loads(p["orchestrator"]), "folder": p["folder"], "level": p["level"],
        "budgetUsd": p["budget_usd"], "status": p["status"], "session": p["session"], "createdAt": p["created_at"],
        "repeat": p["repeat_times"], "round": p["round"], "endTime": p["end_time"],
        "workers": [{**{k: w[k] for k in ("name", "role", "executor", "model", "area")}, "after": json.loads(w["after"]), "mcps": json.loads(w["mcps"])} for w in workers],
        "tasks": [{"number": t["number"], "title": t["title"], "worker": t["worker"],
                   "depends": json.loads(t["depends"]), "status": t["status"], "approval": t["approval"], "reason": t["reason"]} for t in tasks],
        "runs": [_run(r) for r in runs],
        "entries": entries(project_id),
        "estimateUsd": p["estimate_usd"], "events": [_event(e) for e in events],
    }


def _run(r: Row) -> dict[str, Any]:
    return {"id": r["id"], "number": r["number"], "attempt": r["attempt"], "round": r["round"], "session": r["session"], "worker": r["worker"],
            "executor": r["executor"], "model": r["model"], "status": r["status"], "text": r["text"],
            "inputTokens": r["input_tokens"], "outputTokens": r["output_tokens"], "costUsd": r["cost_usd"],
            "startedAt": r["started_at"], "finishedAt": r["finished_at"]}


def _event(e: Row) -> dict[str, Any]:
    return {"id": e["id"], "kind": e["kind"], "task": e["task"], "status": e["status"], "text": e["text"], "createdAt": e["created_at"]}


def delete(project_id: str) -> None:
    with connect() as db:
        db.execute("DELETE FROM ant_projects WHERE id = ?", (project_id,))
        for table in ("workers", "tasks", "runs", "entries", "events"):
            db.execute(f"DELETE FROM ant_{table} WHERE project_id = ?", (project_id,))  # noqa: S608 - nomes fixos


def _emit(db: Connection, project_id: str, kind: str, text: str, task: int | None = None, status: str | None = None) -> None:
    db.execute("INSERT INTO ant_events (project_id, kind, task, status, text, created_at) VALUES (?, ?, ?, ?, ?, ?)",
               (project_id, kind, task, status, text[:300], _stamp()))


def _changed() -> None:
    """Depois do commit: antes dele, quem lesse não veria o evento."""
    global version
    version += 1


def event(project_id: str, text: str, task: int | None = None) -> None:
    with connect() as db:
        _emit(db, project_id, "log", text, task)
        db.execute(
            "DELETE FROM ant_events WHERE project_id = ? AND id NOT IN"
            " (SELECT id FROM ant_events WHERE project_id = ? ORDER BY id DESC LIMIT ?)",
            (project_id, project_id, MAX_EVENTS))
    _changed()


def events_after(project_id: str, after: int) -> list[dict[str, Any]]:
    with connect() as db:
        rows = db.execute("SELECT * FROM ant_events WHERE project_id = ? AND id > ? ORDER BY id LIMIT 500", (project_id, after)).fetchall()
    return [_event(e) for e in rows]


def last_event(project_id: str) -> int:
    with connect() as db:
        row = db.execute("SELECT COALESCE(MAX(id), 0) AS n FROM ant_events WHERE project_id = ?", (project_id,)).fetchone()
    return row["n"] if row else 0


def entries(project_id: str) -> list[dict[str, Any]]:
    with connect() as db:
        rows = db.execute("SELECT * FROM ant_entries WHERE project_id = ? ORDER BY number", (project_id,)).fetchall()
    return [{"number": e["number"], "kind": e["kind"], "author": e["author"], "task": e["task"], "title": e["title"],
             "content": e["content"], "basedOn": json.loads(e["based_on"]), "createdAt": e["created_at"]} for e in rows]


def publish(project_id: str, kind: str, author: str, task: int | None, title: str, content: str, based_on: list[int]) -> int:
    for attempt in range(10):
        try:
            with connect() as db:
                row = db.execute(
                    "INSERT INTO ant_entries (project_id, number, kind, author, task, title, content, based_on, created_at)"
                    " VALUES (?, (SELECT COALESCE(MAX(number), 0) + 1 FROM ant_entries WHERE project_id = ?), ?, ?, ?, ?, ?, ?, ?)"
                    " RETURNING number",
                    (project_id, project_id, kind, author, task, title, content, json.dumps(based_on), _stamp())).fetchone()
                assert row is not None
                return row["number"]
        except IntegrityError:  # no Postgres, dois agentes ao mesmo tempo podem pegar o mesmo número
            if attempt == 9:
                raise
    raise AssertionError


def set_status(project_id: str, status: str, text: str) -> None:
    with connect() as db:
        db.execute("UPDATE ant_projects SET status = ? WHERE id = ?", (status, project_id))
        _emit(db, project_id, "session.update", text, status=status)
    _changed()


def set_estimate(project_id: str, usd: float) -> None:
    with connect() as db:
        db.execute("UPDATE ant_projects SET estimate_usd = ? WHERE id = ?", (usd, project_id))


def begin_session(project_id: str) -> int:
    """Nova sessão. Execuções que ficaram abertas (o servidor caiu) são soltas, e o que parou volta para a fila."""
    with connect() as db:
        db.execute("UPDATE ant_runs SET finished_at = ?, status = 'abandoned' WHERE project_id = ? AND finished_at IS NULL",
                   (_stamp(), project_id))
        db.execute("UPDATE ant_tasks SET status = 'pending', reason = '' WHERE project_id = ?"
                   " AND status IN ('running', 'failed', 'blocked', 'approval')", (project_id,))
        row = db.execute("UPDATE ant_projects SET status = 'running', session = session + 1 WHERE id = ? RETURNING session",
                         (project_id,)).fetchone()
        assert row is not None
        _emit(db, project_id, "session.update", f"Sessão {row['session']} iniciada", status="running")
    _changed()
    return row["session"]


def next_round(project_id: str) -> None:
    """Todas prontas e ainda há repetição: volta tudo para a fila, e o que precisa de aprovação pede de novo."""
    with connect() as db:
        row = db.execute("UPDATE ant_projects SET round = round + 1 WHERE id = ? AND round < repeat_times RETURNING round, repeat_times",
                         (project_id,)).fetchone()
        if row is None:
            return
        db.execute("UPDATE ant_tasks SET status = 'pending', reason = '', approval = CASE WHEN approval = 'granted' THEN 'needed' ELSE approval END"
                   " WHERE project_id = ?", (project_id,))
        _emit(db, project_id, "session.update", f"Rodada {row['round']} de {row['repeat_times']} iniciada", status="running")
    _changed()


# --- Aprovação ---------------------------------------------------------------------

def ask_approval(project_id: str, number: int, title: str) -> None:
    with connect() as db:
        asked = db.execute("UPDATE ant_tasks SET status = 'approval' WHERE project_id = ? AND number = ?"
                           " AND status = 'pending' AND approval = 'needed'", (project_id, number)).rowcount
        plan = db.execute("SELECT name FROM ant_projects WHERE id = ?", (project_id,)).fetchone()
        if asked:
            _emit(db, project_id, "approval.request", f"T{number} espera a sua aprovação: {title}", number, "approval")
    _changed()
    if asked:
        ntfy_service.notify("Modo Ant: aprovar tarefa", f"T{number} espera a sua aprovação.")
        notice_service.publish("approval", project_id, plan=plan["name"] if plan else "", task=number, title=title)


def decide(project_id: str, number: int, approved: bool) -> bool:
    """Só vale uma vez, e só enquanto a tarefa espera."""
    status, approval, reason = ("pending", "granted", "") if approved else ("blocked", "needed", "precisa de aprovação: você recusou")
    with connect() as db:
        decided = db.execute("UPDATE ant_tasks SET status = ?, approval = ?, reason = ? WHERE project_id = ? AND number = ?"
                             " AND status = 'approval'", (status, approval, reason, project_id, number)).rowcount == 1
        if decided:
            _emit(db, project_id, "task.update", f"T{number} {'aprovada' if approved else 'recusada'}", number, status)
    _changed()
    return decided


def edit_task(project_id: str, number: int, title: str, worker: str, depends: list[int], done: bool) -> bool:
    """Mudança feita à mão no plan.md. Só vale para tarefa que ainda não começou."""
    with connect() as db:
        return db.execute(
            "UPDATE ant_tasks SET title = ?, worker = ?, depends = ?, status = ? WHERE project_id = ? AND number = ? AND status = 'pending'",
            (title, worker, json.dumps(depends), "done" if done else "pending", project_id, number)).rowcount == 1


def set_level(project_id: str, level: str) -> None:
    with connect() as db:
        db.execute("UPDATE ant_projects SET level = ? WHERE id = ?", (level, project_id))


def set_schedule(project_id: str, repeat: int, end_time: str) -> None:
    """Um plano concluído que ganhou repetições volta a ter o que fazer, e o contrário."""
    with connect() as db:
        left = db.execute("SELECT COUNT(*) AS n FROM ant_tasks WHERE project_id = ? AND status <> 'done'", (project_id,)).fetchone()
        db.execute("UPDATE ant_projects SET repeat_times = ?, end_time = ?, estimate_usd = NULL WHERE id = ?", (repeat, end_time, project_id))
        if left and left["n"] == 0:
            db.execute("UPDATE ant_projects SET status = CASE WHEN round < repeat_times THEN 'stopped' ELSE 'done' END WHERE id = ?", (project_id,))


def add_tasks(project_id: str, tasks: list[dict[str, Any]]) -> None:
    """Tarefas novas, já numeradas e conferidas. Um plano concluído volta a ter o que fazer."""
    with connect() as db:
        db.executemany(
            "INSERT INTO ant_tasks (project_id, number, title, worker, depends, approval) VALUES (?, ?, ?, ?, ?, ?)",
            [(project_id, t["number"], t["title"], t["worker"], json.dumps(t["depends"]), "needed" if t["approval"] else "") for t in tasks])
        db.execute("UPDATE ant_projects SET estimate_usd = NULL, status = CASE WHEN status = 'done' THEN 'stopped' ELSE status END WHERE id = ?",
                   (project_id,))
        _emit(db, project_id, "log", f"{len(tasks)} tarefa(s) acrescentada(s) ao plano")
    _changed()


def add_task(project_id: str, title: str, worker: str, depends: list[int]) -> int:
    with connect() as db:
        number = db.execute("SELECT COALESCE(MAX(number), 0) + 1 AS n FROM ant_tasks WHERE project_id = ?", (project_id,)).fetchone()["n"]
        db.execute("INSERT INTO ant_tasks (project_id, number, title, worker, depends) VALUES (?, ?, ?, ?, ?)",
                   (project_id, number, title, worker, json.dumps([d for d in depends if d < number])))
    return number


# --- Tentativas (runs) -----------------------------------------------------------------

def claim(project_id: str, number: int, worker: dict[str, Any], session: int, text: str) -> int | None:
    """Reserva a tarefa e abre a tentativa. None = outro laço já pegou (o índice único do banco decide)."""
    try:
        with connect() as db:
            row = db.execute(
                "INSERT INTO ant_runs (project_id, number, round, attempt, session, worker, executor, model, started_at)"
                " SELECT p.id, ?, p.round, (SELECT COUNT(*) + 1 FROM ant_runs r WHERE r.project_id = p.id AND r.number = ? AND r.round = p.round),"
                " ?, ?, ?, ?, ? FROM ant_projects p WHERE p.id = ? RETURNING id",
                (number, number, session, worker["name"], worker["executor"], worker["model"], _stamp(), project_id)).fetchone()
            taken = db.execute("UPDATE ant_tasks SET status = 'running', reason = '' WHERE project_id = ? AND number = ? AND status = 'pending'",
                               (project_id, number)).rowcount
            if not taken or row is None:
                raise IntegrityError("a tarefa não está na fila")  # desfaz a reserva
            _emit(db, project_id, "task.update", text, number, "running")
    except IntegrityError:
        return None
    _changed()
    return row["id"]


def open_run(project_id: str) -> dict[str, Any] | None:
    with connect() as db:
        row = db.execute("SELECT * FROM ant_runs WHERE project_id = ? AND finished_at IS NULL ORDER BY id DESC LIMIT 1",
                         (project_id,)).fetchone()
    return dict(row) if row else None


def progress(run_id: int, input_tokens: int, output_tokens: int, cost: float | None) -> None:
    """O gasto até agora, para o painel mostrar durante a execução."""
    with connect() as db:
        db.execute("UPDATE ant_runs SET input_tokens = ?, output_tokens = ?, cost_usd = ? WHERE id = ? AND finished_at IS NULL",
                   (input_tokens, output_tokens, cost, run_id))
    _changed()


ENDING = {"done": "pronta", "stopped": "interrompida", "failed": "falhou", "blocked": "bloqueada"}


def finish(run: dict[str, Any], status: str, text: str, input_tokens: int, output_tokens: int, cost: float | None, reason: str = "") -> None:
    """Fecha a tentativa e muda a tarefa numa transação só. status: done | failed | blocked | stopped."""
    with connect() as db:
        closed = db.execute(
            "UPDATE ant_runs SET finished_at = ?, status = ?, text = ?, input_tokens = ?, output_tokens = ?, cost_usd = ?"
            " WHERE id = ? AND finished_at IS NULL",
            (_stamp(), status, text, input_tokens, output_tokens, cost, run["id"])).rowcount
        if not closed:
            return  # a tarefa já não é deste laço
        after = "pending" if status == "stopped" else status
        db.execute("UPDATE ant_tasks SET status = ?, reason = ? WHERE project_id = ? AND number = ?",
                   (after, reason[:300], run["project_id"], run["number"]))
        _emit(db, run["project_id"], "task.update", f"T{run['number']} {ENDING[status]}{': ' + reason if reason else ''}", run["number"], after)
    _changed()


def spent(project_id: str, session: int) -> float:
    with connect() as db:
        row = db.execute("SELECT COALESCE(SUM(cost_usd), 0) AS s FROM ant_runs WHERE project_id = ? AND session = ?",
                         (project_id, session)).fetchone()
    return row["s"] if row else 0.0


def list_runs(project_id: str) -> list[dict[str, Any]]:
    with connect() as db:
        rows = db.execute("SELECT * FROM ant_runs WHERE project_id = ? ORDER BY id DESC LIMIT 200", (project_id,)).fetchall()
    return [_run(r) for r in rows]


# --- Resumo do painel ---------------------------------------------------------------------

def summary(project_id: str) -> dict[str, Any] | None:
    """Os números do painel, somados pelo banco (COUNT e SUM) numa transação só."""
    with connect() as db:
        p = db.execute("SELECT * FROM ant_projects WHERE id = ?", (project_id,)).fetchone()
        if p is None:
            return None

        def rows(sql: str, *more: Any) -> list[dict[str, Any]]:
            return [dict(r) for r in db.execute(sql, (project_id, *more)).fetchall()]

        totals = "COUNT(*) AS runs, SUM(cost_usd) AS cost, SUM(input_tokens) AS input, SUM(output_tokens) AS output"
        return {
            "project": dict(p),
            "last_event": rows("SELECT COALESCE(MAX(id), 0) AS n FROM ant_events WHERE project_id = ?")[0]["n"],
            "workers": rows("SELECT * FROM ant_workers WHERE project_id = ? ORDER BY rowid"),
            "tasks": rows("SELECT * FROM ant_tasks WHERE project_id = ? ORDER BY number"),
            "total": rows(f"SELECT {totals} FROM ant_runs WHERE project_id = ?")[0],
            "session": rows(f"SELECT {totals}, COUNT(CASE WHEN cost_usd IS NULL AND status <> 'running' THEN 1 END) AS unpriced"
                            " FROM ant_runs WHERE project_id = ? AND session = ?", p["session"])[0],
            # As tentativas são da rodada atual; o custo soma todas.
            "attempts": rows("SELECT number, COUNT(*) AS n FROM ant_runs WHERE project_id = ? AND round = ? GROUP BY number", p["round"]),
            "by_task": rows(f"SELECT number, {totals} FROM ant_runs WHERE project_id = ? GROUP BY number"),
            "by_worker": rows(f"SELECT worker, {totals} FROM ant_runs WHERE project_id = ? GROUP BY worker"),
            "by_model": rows(f"SELECT executor, model, {totals}, COUNT(CASE WHEN cost_usd IS NULL AND status <> 'running' THEN 1 END) AS unpriced,"
                             " COUNT(CASE WHEN status = 'running' THEN 1 END) AS running"
                             " FROM ant_runs WHERE project_id = ? GROUP BY executor, model ORDER BY executor, model"),
            # O que cada tarefa aberta está fazendo agora: o último registro dela.
            "doing": rows("SELECT task, text FROM ant_events WHERE id IN (SELECT MAX(id) FROM ant_events"
                          " WHERE project_id = ? AND task IS NOT NULL GROUP BY task)"),
        }
