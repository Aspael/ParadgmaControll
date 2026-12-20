"""Histórico: tarefas da IA e ações diretas dos botões (bloquear, desligar, parar processo...).

Toda ação é registrada ANTES de executar (docs/pt/mvp.md, regras de energia).
"""

from __future__ import annotations

import uuid

from app.core.db import connect, iso, now

MAX_HISTORY = 50


def record(device_id: str | None, request: str, status: str = "running", result: str | None = None) -> str:
    task_id = uuid.uuid4().hex[:12]
    with connect() as db:
        db.execute(
            "INSERT INTO tasks (id, device_id, request, status, result, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (task_id, device_id, request[:300], status, result, iso(now())),
        )
    return task_id


def finish(task_id: str, status: str, result: str) -> None:
    with connect() as db:
        db.execute("UPDATE tasks SET status = ?, result = ? WHERE id = ?", (status, result[:500], task_id))


def list_tasks() -> list[dict]:
    with connect() as db:
        rows = db.execute(
            "SELECT id, request, status, result, created_at FROM tasks ORDER BY created_at DESC, rowid DESC LIMIT ?",
            (MAX_HISTORY,),
        ).fetchall()
    return [
        {"id": r["id"], "request": r["request"], "status": r["status"], "result": r["result"], "createdAt": r["created_at"]}
        for r in rows
    ]
