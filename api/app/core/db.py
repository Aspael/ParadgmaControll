"""SQLite local (%APPDATA%\\Paradgma\\paradgma.db).

Uma conexão por operação: simples e seguro com as threads do FastAPI.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime

from app.core.config import data_dir

SCHEMA = """
CREATE TABLE IF NOT EXISTS devices (
    id           TEXT PRIMARY KEY,
    name         TEXT NOT NULL,
    token_hash   TEXT NOT NULL UNIQUE,   -- só o hash do token de sessão
    created_at   TEXT NOT NULL,
    last_seen_at TEXT NOT NULL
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
"""


def now() -> datetime:
    return datetime.now(UTC)


def iso(dt: datetime) -> str:
    return dt.isoformat(timespec="seconds").replace("+00:00", "Z")


def parse_iso(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


@contextmanager
def connect() -> Iterator[sqlite3.Connection]:
    folder = data_dir()
    folder.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(folder / "paradgma.db", timeout=10)
    conn.row_factory = sqlite3.Row
    try:
        conn.executescript(SCHEMA)
        yield conn
        conn.commit()
    finally:
        conn.close()
