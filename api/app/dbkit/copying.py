"""Leva os dados de um banco para outro com o mesmo schema."""

from __future__ import annotations

import re

from app.dbkit.base import Database, DatabaseError, tables


def copy(source: Database, target: Database) -> dict[str, int]:
    """Copia todas as tabelas do schema, numa transação só. O destino precisa estar vazio.

    Devolve quantas linhas foram em cada tabela, já conferidas no destino."""
    names = tables(source.schema)
    copied: dict[str, int] = {}
    with source.connect() as origin, target.connect() as dest:
        full = [n for n in names if dest.execute(f"SELECT 1 FROM {n} LIMIT 1").fetchone()]  # noqa: S608 - nomes do schema
        if full:
            raise DatabaseError(f"O destino já tem dados em: {', '.join(full)}. Nada foi copiado.")
        for name in names:
            rows = origin.execute(f"SELECT * FROM {name} ORDER BY rowid").fetchall()  # noqa: S608
            if rows:
                columns = [c for c in rows[0].keys() if c != "rowid"]
                dest.executemany(
                    f"INSERT INTO {name} ({', '.join(columns)}) VALUES ({', '.join('?' * len(columns))})",  # noqa: S608
                    [[row[c] for c in columns] for row in rows])
            found = dest.execute(f"SELECT COUNT(*) AS n FROM {name}").fetchone()  # noqa: S608
            if found is None or found["n"] != len(rows):
                raise DatabaseError(f"A tabela {name} não chegou inteira. Nada foi copiado.")
            copied[name] = len(rows)
            if target.kind == "postgres" and rows and re.search(rf"CREATE TABLE IF NOT EXISTS {name} \(\s*id\s+INTEGER PRIMARY KEY AUTOINCREMENT", source.schema):
                # Os ids vieram prontos: a sequência continua do maior.
                dest.execute(f"SELECT setval(pg_get_serial_sequence('{name}', 'id'), (SELECT MAX(id) FROM {name}))")  # noqa: S608
    return copied
