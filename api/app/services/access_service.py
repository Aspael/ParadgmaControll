"""Liberação por tempo de Ver tela, Captura, Desligar e Agendar desligamento.

O aparelho já é pareado, mas essas ações pedem mais um passo: o celular pede
acesso → no PC, o painel (ou `paradgma remote access authorize`) mostra um código
→ digitado no celular, libera ESTE aparelho por [access] hours. O código é de uso
único, com validade curta, e só o hash fica no banco. Não libera o terminal.

O celular principal, escolhido no painel do PC, fica liberado sem código e sem prazo.
"""

from __future__ import annotations

import secrets
from dataclasses import dataclass
from datetime import timedelta

from app.core.db import connect, iso, now
from app.services.auth_service import PAIR_ALPHABET, normalize_code
from app.services.terminal_service import AccessRequest, _hash

CODE_LENGTH = 8
REQUEST_MINUTES = 10
NO_EXPIRY = "9999-12-31T23:59:59Z"  # celular principal


@dataclass(frozen=True)
class Grant:
    device_id: str
    device_name: str
    expires_at: str


def request_access(device_id: str, device_name: str) -> None:
    with connect() as db:
        db.execute(
            "INSERT INTO access_requests (device_id, device_name, requested_at) VALUES (?, ?, ?) "
            "ON CONFLICT(device_id) DO UPDATE SET device_name = excluded.device_name, requested_at = excluded.requested_at",
            (device_id, device_name[:60], iso(now())),
        )


def pending_requests() -> list[AccessRequest]:
    with connect() as db:
        db.execute("DELETE FROM access_requests WHERE requested_at < ?", (iso(now() - timedelta(minutes=REQUEST_MINUTES)),))
        rows = db.execute(
            "SELECT device_id, device_name, requested_at FROM access_requests ORDER BY requested_at DESC"
        ).fetchall()
    return [AccessRequest(r["device_id"], r["device_name"], r["requested_at"]) for r in rows]


def create_code(device_id: str, minutes: int) -> tuple[str, str]:
    """Código de uso único para ESTE aparelho. Retorna (código, expira_em ISO)."""
    code = "".join(secrets.choice(PAIR_ALPHABET) for _ in range(CODE_LENGTH))
    expires = iso(now() + timedelta(minutes=minutes))
    with connect() as db:
        # Um código válido por aparelho: gerar outro invalida o anterior.
        db.execute("DELETE FROM access_codes WHERE device_id = ? OR expires_at < ?", (device_id, iso(now())))
        db.execute(
            "INSERT INTO access_codes (code_hash, device_id, expires_at) VALUES (?, ?, ?)", (_hash(code), device_id, expires)
        )
    return code, expires


def redeem(device_id: str, code: str, hours: int) -> str | None:
    """Troca o código pela liberação. Retorna até quando vale, ou None se inválido."""
    code = normalize_code(code)
    if len(code) != CODE_LENGTH:
        return None
    with connect() as db:
        # DELETE condicional: só um pedido consegue usar o código, mesmo em paralelo.
        used = db.execute(
            "DELETE FROM access_codes WHERE code_hash = ? AND device_id = ? AND expires_at >= ?",
            (_hash(code), device_id, iso(now())),
        ).rowcount
        if used != 1:
            return None
        db.execute("DELETE FROM access_requests WHERE device_id = ?", (device_id,))
    return grant(device_id, hours)


def grant(device_id: str, hours: int) -> str:
    expires = iso(now() + timedelta(hours=hours))
    with connect() as db:
        db.execute(
            "INSERT INTO access_grants (device_id, expires_at) VALUES (?, ?) "
            "ON CONFLICT(device_id) DO UPDATE SET expires_at = excluded.expires_at",
            (device_id, expires),
        )
    return expires


def set_primary(device_id: str) -> bool:
    """Torna o aparelho o celular principal (substitui o anterior). False = não está pareado."""
    with connect() as db:
        if db.execute("SELECT 1 FROM devices WHERE id = ?", (device_id,)).fetchone() is None:
            return False
        db.execute(
            "INSERT INTO primary_device (id, device_id) VALUES (1, ?) "
            "ON CONFLICT(id) DO UPDATE SET device_id = excluded.device_id", (device_id,),
        )
        for table in ("access_requests", "access_codes"):
            db.execute(f"DELETE FROM {table} WHERE device_id = ?", (device_id,))
    return True


def primary() -> Grant | None:
    with connect() as db:
        row = db.execute("SELECT d.id, d.name FROM primary_device p JOIN devices d ON d.id = p.device_id").fetchone()
    return Grant(row["id"], row["name"], NO_EXPIRY) if row else None


def granted_until(device_id: str) -> str | None:
    with connect() as db:
        if db.execute("SELECT 1 FROM primary_device WHERE device_id = ?", (device_id,)).fetchone():
            return NO_EXPIRY
        row = db.execute(
            "SELECT expires_at FROM access_grants WHERE device_id = ? AND expires_at >= ?", (device_id, iso(now()))
        ).fetchone()
    return row["expires_at"] if row else None


def grants() -> list[Grant]:
    with connect() as db:
        rows = db.execute(
            "SELECT g.device_id, d.name, g.expires_at FROM access_grants g JOIN devices d ON d.id = g.device_id "
            "WHERE g.expires_at >= ? ORDER BY g.expires_at", (iso(now()),),
        ).fetchall()
    return [Grant(r["device_id"], r["name"], r["expires_at"]) for r in rows]


def revoke(device_id: str) -> bool:
    """Tira a liberação por tempo e o papel de celular principal."""
    with connect() as db:
        db.execute("DELETE FROM access_codes WHERE device_id = ?", (device_id,))
        removed = [db.execute(f"DELETE FROM {t} WHERE device_id = ?", (device_id,)).rowcount
                   for t in ("access_grants", "primary_device")]
    return any(removed)
