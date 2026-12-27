"""A biblioteca de banco. Com PARADGMA_TEST_POSTGRES, os mesmos testes rodam também no Postgres."""

import os
import threading
from pathlib import Path

import pytest

from app import __main__ as cli
from app.core import db as paradgma
from app.core.config import ConfigError, load_settings
from app.dbkit import Database, DatabaseError, IntegrityError, copy, open_database
from app.dbkit.postgres import PostgresDatabase, translate, translate_schema

URL = os.environ.get("PARADGMA_TEST_POSTGRES")
SCHEMA = """
CREATE TABLE IF NOT EXISTS notas (
    id    INTEGER PRIMARY KEY AUTOINCREMENT, -- comentário; com ponto e vírgula
    texto TEXT NOT NULL UNIQUE,
    peso  REAL,
    feita INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS pares (chave TEXT PRIMARY KEY, valor TEXT NOT NULL);
CREATE UNIQUE INDEX IF NOT EXISTS uma_feita ON notas (feita) WHERE feita = 1;
"""


def wipe(url: str) -> None:
    import psycopg

    with psycopg.connect(url, autocommit=True) as conn:
        conn.execute("DROP SCHEMA public CASCADE")
        conn.execute("CREATE SCHEMA public")


@pytest.fixture(params=["sqlite", pytest.param("postgres", marks=pytest.mark.skipif(not URL, reason="sem PARADGMA_TEST_POSTGRES"))])
def database(request: pytest.FixtureRequest, tmp_path: Path):  # noqa: ANN201
    if request.param == "postgres":
        assert URL
        wipe(URL)
    found = open_database(URL if request.param == "postgres" else tmp_path / "a.db", SCHEMA)
    yield found
    found.close()


def count(database: Database) -> int:
    with database.connect() as conn:
        row = conn.execute("SELECT COUNT(*) AS n FROM notas").fetchone()
        assert row
        return row["n"]


def test_same_sql_on_both(database: Database) -> None:
    with database.connect() as conn:
        first = conn.execute("INSERT INTO notas (texto, peso, feita) VALUES (?, ?, ?) RETURNING id", ("100% é? 'sim'", 1.5, True)).fetchone()
        assert first and first["id"] == first[0] == 1
        conn.executemany("INSERT INTO notas (texto) VALUES (?)", [("b",), ("B",), ("a_",)])
        assert conn.execute("UPDATE notas SET peso = 2 WHERE texto = '?' OR texto = ?", ("b",)).rowcount == 1
    with database.connect() as conn:
        rows = conn.execute("SELECT * FROM notas ORDER BY rowid").fetchall()
        assert [r["texto"] for r in rows] == ["100% é? 'sim'", "b", "B", "a_"]
        assert {k: v for k, v in dict(rows[0]).items() if k != "rowid"} == {"id": 1, "texto": "100% é? 'sim'", "peso": 1.5, "feita": 1}
        # Ordena por byte, como o SQLite, e não pelo idioma do servidor.
        assert [t for (t,) in conn.execute("SELECT texto FROM notas ORDER BY texto")] == ["100% é? 'sim'", "B", "a_", "b"]
        for _ in range(2):
            conn.execute("INSERT INTO pares (chave, valor) VALUES (?, ?) ON CONFLICT(chave) DO UPDATE SET valor = excluded.valor", ("k", "v"))
        assert conn.execute("SELECT * FROM pares WHERE chave = ?", ("não",)).fetchone() is None


def test_errors_undo_everything(database: Database) -> None:
    with pytest.raises(IntegrityError), database.connect() as conn:
        conn.execute("INSERT INTO notas (texto) VALUES (?)", ("x",))
        conn.execute("INSERT INTO notas (texto) VALUES (?)", ("x",))
    with pytest.raises(ValueError), database.connect() as conn:
        conn.execute("INSERT INTO notas (texto) VALUES (?)", ("y",))
        raise ValueError
    with pytest.raises(DatabaseError), database.connect() as conn:
        conn.execute("SELECT * FROM nao_existe")
    assert count(database) == 0


def test_partial_index_and_threads(database: Database) -> None:
    results: list[bool] = []

    def grab(n: int) -> None:
        try:
            with database.connect() as conn:
                conn.execute("INSERT INTO notas (texto, feita) VALUES (?, 1)", (str(n),))
            results.append(True)
        except IntegrityError:
            results.append(False)

    threads = [threading.Thread(target=grab, args=(n,)) for n in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(results) == [False] * 7 + [True]


def test_copy_there_and_back(database: Database, tmp_path: Path) -> None:
    source = open_database(tmp_path / "origem.db", SCHEMA)
    with source.connect() as conn:
        conn.executemany("INSERT INTO notas (texto, peso) VALUES (?, ?)", [("um", None), ("dois", 0.1)])
        conn.execute("DELETE FROM notas WHERE texto = 'um'")
    assert copy(source, database) == {"notas": 1, "pares": 0}
    with database.connect() as conn:  # o id continua de onde parou
        row = conn.execute("INSERT INTO notas (texto) VALUES ('três') RETURNING id").fetchone()
        assert row and row["id"] == 3
    with pytest.raises(DatabaseError, match="já tem dados em: notas"):
        copy(source, database)
    back = open_database(tmp_path / "volta.db", SCHEMA)
    assert copy(database, back)["notas"] == 2 and count(back) == 2


def test_translation() -> None:
    assert translate("SELECT '?', a % 2 FROM t WHERE b = ? AND c = 'it''s ?'") == "SELECT '?', a %% 2 FROM t WHERE b = %s AND c = 'it''s ?'"
    made = translate_schema("CREATE TABLE IF NOT EXISTS t (id INTEGER PRIMARY KEY CHECK (id = 1), v REAL)")
    assert "rowid BIGINT GENERATED" in made and "id BIGINT PRIMARY KEY CHECK" in made and "DOUBLE PRECISION" in made


def test_remote_postgres_uses_tls_and_hides_password() -> None:
    far = PostgresDatabase("postgresql://ana@banco.test/app", password="segredo")
    assert far._tls == {"sslmode": "require"} and "segredo" not in far.label and "ana" not in far.label
    assert PostgresDatabase("postgresql://ana@localhost/app")._tls == {}
    assert PostgresDatabase("postgresql://ana@banco.test/app?sslmode=verify-full")._tls == {}


@pytest.mark.parametrize("url", ["mysql://a/b", "postgresql://ana:senha@localhost/app", "postgresql://localhost", "postgresql://h/b?password=x"])
def test_config_refuses(url: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PARADGMA_DATABASE__URL", url)
    with pytest.raises(ConfigError):
        load_settings()


def test_cli_needs_an_address(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.setenv("PARADGMA_DATABASE__URL", "")
    cli.main(["db"])
    assert "SQLite (paradgma.db)" in capsys.readouterr().out
    with pytest.raises(SystemExit):
        cli.main(["db", "to-postgres"])
    assert "[database] url" in capsys.readouterr().err


@pytest.mark.skipif(not URL, reason="sem PARADGMA_TEST_POSTGRES")
def test_cli_moves_everything(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    from app.core.config import get_settings

    assert URL
    wipe(URL)
    monkeypatch.setattr(cli, "_server_running", lambda port: False)
    file = Path(paradgma.sqlite_file())
    with open_database(file, paradgma.SCHEMA).connect() as conn:
        conn.execute("INSERT INTO terminal_control (key, value) VALUES ('a', 'b')")
    monkeypatch.setenv("PARADGMA_DATABASE__URL", URL)
    get_settings.cache_clear()
    paradgma._open.cache_clear()
    cli.main(["db", "to-postgres"])
    assert "1 linhas copiadas, em 1 tabelas" in capsys.readouterr().out and file.is_file()
    cli.main(["db", "to-sqlite"])
    assert "ficou guardado" in capsys.readouterr().out and len(list(file.parent.glob("paradgma.*.db"))) == 1
    with open_database(file).connect() as conn:
        assert conn.execute("SELECT value FROM terminal_control").fetchone()["value"] == "b"  # type: ignore[index]
    with monkeypatch.context() as m, pytest.raises(SystemExit):
        m.setattr(cli, "_server_running", lambda port: True)
        cli.main(["db", "to-sqlite"])


def test_new_column_reaches_an_old_database(database: Database, tmp_path: Path) -> None:
    with database.connect() as conn:
        conn.execute("INSERT INTO notas (texto) VALUES (?)", ("antiga",))
    newer = SCHEMA.replace("    feita INTEGER NOT NULL DEFAULT 0\n", "    feita INTEGER NOT NULL DEFAULT 0,\n    cor TEXT NOT NULL DEFAULT 'a, (b', -- nova\n    nota INTEGER,\n    UNIQUE (id, texto)\n")
    target = URL if database.kind == "postgres" else tmp_path / "a.db"
    assert target
    for _ in range(2):  # abrir de novo não mexe em nada
        found = open_database(target, newer)
        with found.connect() as conn:
            row = conn.execute("SELECT texto, cor, nota FROM notas").fetchone()
            assert row and tuple(row) == ("antiga", "a, (b", None)
        found.close()
