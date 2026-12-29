"""Pareamento de aparelhos e sessões (docs/pt/seguranca.md, "Autenticação e sessões").

- Código de pareamento: 8 caracteres, vale 5 min (configurável), uso único.
- Sessão: token aleatório de 256 bits; no banco fica só o hash SHA-256.
"""

from __future__ import annotations

import hashlib
import re
import secrets
import uuid
from dataclasses import dataclass
from datetime import timedelta

from app.core.db import connect, iso, now, parse_iso

# Sem 0/O e 1/I/L, para não confundir ao digitar.
PAIR_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
PAIR_LENGTH = 8
COOKIE_NAME = "paradgma_session"
# Atualiza "visto em" no máximo a cada minuto (evita escrita a cada requisição).
_SEEN_EVERY = timedelta(minutes=1)


@dataclass(frozen=True)
class Device:
    id: str
    name: str
    last_seen_at: str


def _hash(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def normalize_code(code: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", code.upper())


def create_pairing_code(minutes: int) -> tuple[str, str]:
    """Novo código de uso único. Retorna (código, expira_em ISO)."""
    code = "".join(secrets.choice(PAIR_ALPHABET) for _ in range(PAIR_LENGTH))
    expires = iso(now() + timedelta(minutes=minutes))
    with connect() as db:
        db.execute("DELETE FROM pairing_codes WHERE expires_at < ? OR used = 1", (iso(now()),))
        db.execute("INSERT INTO pairing_codes (code_hash, expires_at) VALUES (?, ?)", (_hash(code), expires))
    return code, expires


def pair(code: str, device_name: str) -> tuple[Device, str] | None:
    """Troca um código válido por uma sessão. Retorna (aparelho, token) ou None."""
    code = normalize_code(code)
    if len(code) != PAIR_LENGTH:
        return None
    with connect() as db:
        # UPDATE condicional: só um pedido consegue usar o código, mesmo em paralelo.
        used = db.execute(
            "UPDATE pairing_codes SET used = 1 WHERE code_hash = ? AND used = 0 AND expires_at >= ?",
            (_hash(code), iso(now())),
        ).rowcount
        if used != 1:
            return None
        token = secrets.token_urlsafe(32)
        device = Device(id=uuid.uuid4().hex[:12], name=device_name[:60], last_seen_at=iso(now()))
        db.execute(
            "INSERT INTO devices (id, name, token_hash, created_at, last_seen_at) VALUES (?, ?, ?, ?, ?)",
            (device.id, device.name, _hash(token), device.last_seen_at, device.last_seen_at),
        )
    return device, token


def authenticate(token: str | None, session_days: int) -> Device | None:
    if not token:
        return None
    with connect() as db:
        row = db.execute("SELECT id, name, last_seen_at FROM devices WHERE token_hash = ?", (_hash(token),)).fetchone()
        if row is None:
            return None
        last_seen = parse_iso(row["last_seen_at"])
        # Expira por inatividade.
        if now() - last_seen > timedelta(days=session_days):
            db.execute("DELETE FROM devices WHERE id = ?", (row["id"],))
            return None
        seen = row["last_seen_at"]
        if now() - last_seen > _SEEN_EVERY:
            seen = iso(now())
            db.execute("UPDATE devices SET last_seen_at = ? WHERE id = ?", (seen, row["id"]))
    return Device(id=row["id"], name=row["name"], last_seen_at=seen)


def list_devices() -> list[Device]:
    with connect() as db:
        rows = db.execute("SELECT id, name, last_seen_at FROM devices ORDER BY last_seen_at DESC").fetchall()
    return [Device(id=r["id"], name=r["name"], last_seen_at=r["last_seen_at"]) for r in rows]


def revoke(device_id: str) -> bool:
    with connect() as db:
        for table in ("access_requests", "access_codes", "access_grants", "primary_device", "push_subscriptions"):
            db.execute(f"DELETE FROM {table} WHERE device_id = ?", (device_id,))
        return db.execute("DELETE FROM devices WHERE id = ?", (device_id,)).rowcount == 1


def device_name_from_user_agent(ua: str) -> str:
    """Nome amigável, ex.: "Smartphone (Chrome Android)". Só usa palavras conhecidas do UA."""
    ua = ua or ""
    if "Android" in ua:
        kind, system = ("Smartphone" if "Mobile" in ua else "Tablet"), "Android"
    elif "iPhone" in ua:
        kind, system = "Smartphone", "iOS"
    elif "iPad" in ua:
        kind, system = "Tablet", "iOS"
    elif "Windows" in ua:
        kind, system = "Computador", "Windows"
    elif "Mac OS" in ua:
        kind, system = "Computador", "macOS"
    elif "Linux" in ua:
        kind, system = "Computador", "Linux"
    else:
        kind, system = "Aparelho", ""
    for marker, browser in (("Edg/", "Edge"), ("OPR/", "Opera"), ("Firefox/", "Firefox"), ("Chrome/", "Chrome"), ("Safari/", "Safari")):
        if marker in ua:
            break
    else:
        browser = "navegador"
    return f"{kind} ({browser} {system})".replace(" )", ")")
