"""Motor SQLite: um arquivo, uma conexão por operação."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterable, Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from app.dbkit.base import Connection, Cursor, DatabaseError, IntegrityError, Row, missing_columns, tables


@contextmanager
def _errors() -> Iterator[None]:
    try:
        yield
    except sqlite3.IntegrityError as err:
        raise IntegrityError(str(err)) from err
    except sqlite3.Error as err:
        raise DatabaseError(str(err)) from err


def _row(cursor: sqlite3.Cursor, values: tuple[Any, ...]) -> Row:
    return Row([c[0] for c in cursor.description], values)


class _Connection:
    def __init__(self, raw: sqlite3.Connection) -> None:
        self._raw = raw

    def execute(self, sql: str, params: Sequence[Any] = ()) -> Cursor:
        with _errors():
            return self._raw.execute(sql, params)

    def executemany(self, sql: str, rows: Iterable[Sequence[Any]]) -> None:
        with _errors():
            self._raw.executemany(sql, rows)


class SqliteDatabase:
    kind = "sqlite"

    def __init__(self, path: Path, schema: str = "") -> None:
        self.path, self.schema = path, schema
        self.label = f"SQLite ({path.name})"
        self._ready = False

    def _upgrade(self, raw: sqlite3.Connection) -> None:
        """Uma vez por programa aberto: põe as colunas que o schema ganhou."""
        def missing() -> list[tuple[str, str]]:
            return missing_columns(self.schema, {t: {r["name"] for r in raw.execute(f"PRAGMA table_info({t})")} for t in tables(self.schema)})

        if not self._ready and missing():
            raw.execute("BEGIN IMMEDIATE")  # outro processo pode estar fazendo o mesmo: confere de novo com a trava
            for table, definition in missing():
                raw.execute(f"ALTER TABLE {table} ADD COLUMN {definition}")
            raw.commit()
        self._ready = True

    @contextmanager
    def connect(self) -> Iterator[Connection]:
        with _errors():
            self.path.parent.mkdir(parents=True, exist_ok=True)
            raw = sqlite3.connect(self.path, timeout=10)
        try:
            raw.row_factory = _row
            with _errors():
                raw.executescript(self.schema)
                self._upgrade(raw)
            yield _Connection(raw)
            with _errors():
                raw.commit()
        finally:
            raw.close()  # sem commit, desfaz

    def close(self) -> None:
        pass
