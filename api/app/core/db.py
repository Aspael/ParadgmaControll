"""O banco do Paradgma: SQLite local (%APPDATA%\\Paradgma\\paradgma.db) ou, com
[database] url, um Postgres. Quem fala com cada um é a biblioteca app/dbkit; o SQL daqui
e dos serviços é um só (ver as regras em app/dbkit/__init__.py).
"""

from __future__ import annotations

import os
from contextlib import AbstractContextManager
from datetime import UTC, datetime
from functools import lru_cache

from app.core.config import DB_PASSWORD_VAR, data_dir, get_settings
from app.dbkit import Connection, Database, open_database

SCHEMA = """
CREATE TABLE IF NOT EXISTS devices (
    id           TEXT PRIMARY KEY,
    name         TEXT NOT NULL,
    token_hash   TEXT NOT NULL UNIQUE,   -- só o hash do token de sessão
    created_at   TEXT NOT NULL,
    last_seen_at TEXT NOT NULL
);
-- Web Push: para onde mandar os avisos de cada aparelho (ver push_service).
CREATE TABLE IF NOT EXISTS push_subscriptions (
    endpoint   TEXT PRIMARY KEY,
    device_id  TEXT NOT NULL,
    p256dh     TEXT NOT NULL,
    auth       TEXT NOT NULL,
    language   TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS pairing_codes (
    code_hash  TEXT PRIMARY KEY,
    expires_at TEXT NOT NULL,
    used       INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS tasks (
    id         TEXT PRIMARY KEY,
    device_id  TEXT,
    request    TEXT NOT NULL,
    status     TEXT NOT NULL,
    result     TEXT,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS app_overrides (
    app_id   TEXT PRIMARY KEY,
    category TEXT NOT NULL
);
-- Terminal remoto: pedidos do celular, senhas geradas no PC (só o hash) e
-- o pedido "encerrar todas as sessões" feito pelo comando do PC.
CREATE TABLE IF NOT EXISTS terminal_requests (
    device_id    TEXT PRIMARY KEY,
    device_name  TEXT NOT NULL,
    requested_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS terminal_codes (
    code_hash  TEXT PRIMARY KEY,
    device_id  TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    used       INTEGER NOT NULL DEFAULT 0
);
-- Liberação por tempo (ver tela, captura, desligar, agendar): pedidos, códigos (só o hash) e liberações.
CREATE TABLE IF NOT EXISTS access_requests (
    device_id    TEXT PRIMARY KEY,
    device_name  TEXT NOT NULL,
    requested_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS access_codes (
    code_hash  TEXT PRIMARY KEY,
    device_id  TEXT NOT NULL,
    expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS access_grants (
    device_id  TEXT PRIMARY KEY,
    expires_at TEXT NOT NULL
);
-- Celular principal: liberado sem código e sem prazo, no máximo um. Só o painel do PC escolhe.
CREATE TABLE IF NOT EXISTS primary_device (
    id        INTEGER PRIMARY KEY CHECK (id = 1),
    device_id TEXT NOT NULL
);
-- Desligamento agendado: no máximo um.
CREATE TABLE IF NOT EXISTS shutdown_schedule (
    id        INTEGER PRIMARY KEY CHECK (id = 1),
    at        TEXT NOT NULL,
    device_id TEXT
);
-- Ligar computador: endereço do equipamento da pessoa, no máximo um.
CREATE TABLE IF NOT EXISTS wake_device (
    id  INTEGER PRIMARY KEY CHECK (id = 1),
    url TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS terminal_control (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
-- Modo Ant (app/ant): a fonte da verdade do plano. Os .md da pasta são cópia.
CREATE TABLE IF NOT EXISTS ant_projects (
    id           TEXT PRIMARY KEY,
    name         TEXT NOT NULL,
    objective    TEXT NOT NULL,
    libraries    TEXT NOT NULL,             -- JSON: lista de nomes
    orchestrator TEXT NOT NULL,             -- JSON: {executor, model} ou null
    folder       TEXT NOT NULL,             -- nome da pasta liberada; vazio = a do projeto
    level        TEXT NOT NULL,
    budget_usd   REAL,                      -- limite por sessão; NULL = sem limite
    estimate_usd REAL,                      -- última estimativa do Neurix para o que falta
    status       TEXT NOT NULL DEFAULT 'draft',
    session      INTEGER NOT NULL DEFAULT 0,
    repeat_times INTEGER NOT NULL DEFAULT 1, -- quantas vezes o plano inteiro roda
    round        INTEGER NOT NULL DEFAULT 1, -- a rodada atual, de 1 a repeat_times
    end_time     TEXT NOT NULL DEFAULT '',  -- HH:MM no relógio do PC; vazio = sem horário para terminar
    created_at   TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS ant_workers (
    project_id TEXT NOT NULL,
    name       TEXT NOT NULL,
    role       TEXT NOT NULL,
    executor   TEXT NOT NULL,
    model      TEXT NOT NULL,
    area       TEXT NOT NULL,
    after      TEXT NOT NULL DEFAULT '[]',  -- JSON: só começa depois que estes workers encerrarem
    mcps       TEXT NOT NULL DEFAULT 'null', -- JSON: ids dos MCPs que ele usa; null = todos os ligados
    PRIMARY KEY (project_id, name)
);
CREATE TABLE IF NOT EXISTS ant_tasks (
    project_id TEXT NOT NULL,
    number     INTEGER NOT NULL,
    title      TEXT NOT NULL,
    worker     TEXT NOT NULL,
    depends    TEXT NOT NULL,               -- JSON: números de tarefas anteriores
    status     TEXT NOT NULL DEFAULT 'pending', -- pending | running | approval | blocked | failed | done
    approval   TEXT NOT NULL DEFAULT '',    -- '' = não precisa | needed | granted
    reason     TEXT NOT NULL DEFAULT '',    -- por que está bloqueada
    PRIMARY KEY (project_id, number)
);
-- Cada tentativa de uma tarefa: quem fez, quanto custou e como terminou.
CREATE TABLE IF NOT EXISTS ant_runs (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id    TEXT NOT NULL,
    number        INTEGER NOT NULL,
    attempt       INTEGER NOT NULL,         -- 1 = primeira tentativa na rodada
    round         INTEGER NOT NULL DEFAULT 1,
    session       INTEGER NOT NULL,
    worker        TEXT NOT NULL,
    executor      TEXT NOT NULL,
    model         TEXT NOT NULL,
    status        TEXT NOT NULL DEFAULT 'running', -- running | done | failed | blocked | stopped | abandoned
    text          TEXT NOT NULL DEFAULT '',
    input_tokens  INTEGER NOT NULL DEFAULT 0,
    output_tokens INTEGER NOT NULL DEFAULT 0,
    cost_usd      REAL,                     -- NULL = preço desconhecido
    started_at    TEXT NOT NULL,
    finished_at   TEXT
);
-- No máximo uma execução aberta por tarefa: dois laços nunca pegam a mesma.
CREATE UNIQUE INDEX IF NOT EXISTS ant_run_open ON ant_runs (project_id, number) WHERE finished_at IS NULL;
-- O quadro (blackboard): o que cada agente descobriu e em que publicações se baseou.
CREATE TABLE IF NOT EXISTS ant_entries (
    project_id TEXT NOT NULL,
    number     INTEGER NOT NULL,
    kind       TEXT NOT NULL,
    author     TEXT NOT NULL,               -- worker, ou "você" (o formulário)
    task       INTEGER,                     -- NULL = publicado pela pessoa
    title      TEXT NOT NULL,
    content    TEXT NOT NULL,
    based_on   TEXT NOT NULL,               -- JSON: números de publicações
    created_at TEXT NOT NULL,
    PRIMARY KEY (project_id, number)
);
-- MCPs acrescentados pela pessoa, e os que já vêm prontos depois que ela mexe neles.
CREATE TABLE IF NOT EXISTS mcp_servers (
    id         TEXT PRIMARY KEY,
    name       TEXT NOT NULL DEFAULT '',
    about      TEXT NOT NULL DEFAULT '',    -- para que serve
    command    TEXT NOT NULL DEFAULT '[]',  -- JSON: programa e argumentos
    url        TEXT NOT NULL DEFAULT '',    -- ou o endereço HTTP
    env        TEXT NOT NULL DEFAULT '[]',  -- JSON: só os NOMES das variáveis do Windows, nunca o valor
    enabled    INTEGER NOT NULL DEFAULT 0,
    tools      TEXT NOT NULL DEFAULT '[]',  -- JSON: as ferramentas vistas no último teste
    error      TEXT NOT NULL DEFAULT '',    -- por que o último teste falhou
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS ant_events (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id TEXT NOT NULL,
    kind       TEXT NOT NULL,               -- log | task.update | approval.request | session.update
    task       INTEGER,
    status     TEXT,                        -- estado novo da tarefa ou da sessão
    text       TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""


def now() -> datetime:
    return datetime.now(UTC)


def iso(dt: datetime) -> str:
    return dt.isoformat(timespec="seconds").replace("+00:00", "Z")


def parse_iso(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _rename_old_tables(target: str, password: str | None) -> None:
    """O modo Ant já se chamou Aspael: os planos daquela época continuam valendo."""
    old = open_database(target, "", password)
    try:
        catalog = "SELECT name FROM sqlite_master WHERE type = 'table'" if old.kind == "sqlite" else (
            "SELECT table_name AS name FROM information_schema.tables WHERE table_schema = current_schema()")
        with old.connect() as conn:
            if old.kind == "sqlite":
                conn.execute("BEGIN IMMEDIATE")
            names = {r["name"] for r in conn.execute(catalog).fetchall()}
            if "aspael_projects" not in names or "ant_projects" in names:
                return
            conn.execute("DROP INDEX IF EXISTS aspael_run_open")  # o schema cria o novo
            for table in ("projects", "workers", "tasks", "runs", "entries", "events"):
                if f"aspael_{table}" in names:
                    conn.execute(f"ALTER TABLE aspael_{table} RENAME TO ant_{table}")
    finally:
        old.close()


@lru_cache(maxsize=4)
def _open(target: str, password: str | None) -> Database:
    _rename_old_tables(target, password)
    return open_database(target, SCHEMA, password)


def sqlite_file() -> str:
    return str(data_dir() / "paradgma.db")


def database() -> Database:
    url = get_settings().database.url
    return _open(url, os.environ.get(DB_PASSWORD_VAR)) if url else _open(sqlite_file(), None)


def connect() -> AbstractContextManager[Connection]:
    """Uma transação: commit no fim do `with`, rollback se der erro."""
    return database().connect()
