"""O contrato que cada motor cumpre."""

from __future__ import annotations

import re
from collections.abc import Iterable, Iterator, Sequence
from contextlib import AbstractContextManager
from typing import Any, Protocol


class DatabaseError(Exception):
    """O banco não abriu ou recusou o comando."""


class IntegrityError(DatabaseError):
    """Violou PRIMARY KEY, UNIQUE, NOT NULL ou CHECK."""


class Row:
    """Uma linha: row["coluna"], row[0], dict(row) e desempacotar, nos dois motores."""

    __slots__ = ("_names", "_values")

    def __init__(self, names: Sequence[str], values: Sequence[Any]) -> None:
        self._names, self._values = names, tuple(values)

    def keys(self) -> list[str]:
        return list(self._names)

    def __getitem__(self, key: str | int) -> Any:
        if isinstance(key, int):
            return self._values[key]
        try:
            return self._values[self._names.index(key)]
        except ValueError:
            raise KeyError(key) from None

    def __iter__(self) -> Iterator[Any]:
        return iter(self._values)

    def __len__(self) -> int:
        return len(self._values)

    def __repr__(self) -> str:
        return f"Row({dict(zip(self._names, self._values, strict=True))})"


class Cursor(Protocol):
    @property
    def rowcount(self) -> int: ...
    def fetchone(self) -> Row | None: ...
    def fetchall(self) -> list[Row]: ...
    def __iter__(self) -> Iterator[Row]: ...


class Connection(Protocol):
    def execute(self, sql: str, params: Sequence[Any] = ()) -> Cursor: ...
    def executemany(self, sql: str, rows: Iterable[Sequence[Any]]) -> None: ...


class Database(Protocol):
    kind: str       # "sqlite" | "postgres"
    label: str      # para mostrar à pessoa: nunca traz a senha
    schema: str

    def connect(self) -> AbstractContextManager[Connection]: ...
    def close(self) -> None: ...


_COMMENT = re.compile(r"--[^\n]*")
_CONSTRAINT = re.compile(r"(PRIMARY KEY|UNIQUE|CHECK|FOREIGN KEY|CONSTRAINT)\b")


def statements(schema: str) -> list[str]:
    """Os comandos do schema, sem comentários (que podem ter `;`)."""
    return [s.strip() for s in _COMMENT.sub("", schema).split(";") if s.strip()]


def columns(schema: str) -> dict[str, dict[str, str]]:
    """Tabela → coluna → definição ("nome TEXT NOT NULL..."), como está no schema."""
    found: dict[str, dict[str, str]] = {}
    for statement in statements(schema):
        m = re.match(r"CREATE TABLE IF NOT EXISTS (\w+)\s*\((.*)\)$", statement, re.DOTALL)
        if not m:
            continue
        parts, depth, quoted = [""], 0, False
        for char in m[2]:
            quoted ^= char == "'"
            if not quoted:
                depth += (char == "(") - (char == ")")
            if char == "," and not depth and not quoted:
                parts.append("")
            else:
                parts[-1] += char
        found[m[1]] = {p.split()[0]: " ".join(p.split()) for p in parts if not _CONSTRAINT.match(p.strip())}
    return found


def missing_columns(schema: str, existing: dict[str, set[str]]) -> list[tuple[str, str]]:
    """(tabela, definição) do que o schema ganhou depois que o banco foi criado."""
    return [(table, definition) for table, wanted in columns(schema).items() if table in existing
            for name, definition in wanted.items() if name not in existing[table]]


def tables(schema: str) -> list[str]:
    return re.findall(r"CREATE TABLE IF NOT EXISTS (\w+)", _COMMENT.sub("", schema))
