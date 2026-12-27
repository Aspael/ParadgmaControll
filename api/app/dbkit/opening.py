from __future__ import annotations

from pathlib import Path

from app.dbkit.base import Database
from app.dbkit.postgres import PostgresDatabase
from app.dbkit.sqlite import SqliteDatabase


def open_database(target: str | Path, schema: str = "", password: str | None = None) -> Database:
    """Caminho de arquivo → SQLite. postgresql://... → Postgres."""
    if isinstance(target, str) and target.startswith(("postgresql://", "postgres://")):
        return PostgresDatabase(target, schema, password)
    return SqliteDatabase(Path(target), schema)
