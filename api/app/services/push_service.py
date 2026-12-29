"""Web Push: avisos no celular com o app fechado, sem conta no Firebase.

O PC cifra o aviso com a chave do próprio navegador (RFC 8291) e assina o pedido com a
chave dele (VAPID, RFC 8292). O serviço do navegador (no Android, o Google Play Services)
só entrega: não consegue ler o conteúdo.
"""

from __future__ import annotations

import base64
import json
import os
import threading
import time
import urllib.error
import urllib.request
from typing import Any
from urllib.parse import urlsplit

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from app.core.config import data_dir
from app.core.db import connect, iso, now

# Só os serviços dos navegadores: o endereço vem do celular, e o PC não pode ser levado a chamar qualquer um.
SERVICES = ("fcm.googleapis.com", ".push.services.mozilla.com", ".notify.windows.com", ".push.apple.com")
CONTACT = "https://github.com/Aspael/ParadgmaControll"
TTL = 24 * 3600        # celular desligado: o serviço guarda o aviso por até um dia
MAX_PAYLOAD = 3500     # o limite do serviço é 4096 bytes, já cifrado
MAX_PER_DEVICE = 5

_lock = threading.Lock()


class PushError(Exception):
    pass


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _point(key: ec.EllipticCurvePublicKey) -> bytes:
    return key.public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)


# --- Chave do PC -------------------------------------------------------------------

def _private_key() -> ec.EllipticCurvePrivateKey:
    """Criada na primeira vez. Se for apagada, cada celular precisa ligar os avisos de novo."""
    path = data_dir() / "push.pem"
    with _lock:
        if path.is_file():
            key = serialization.load_pem_private_key(path.read_bytes(), None)
            assert isinstance(key, ec.EllipticCurvePrivateKey)
            return key
        key = ec.generate_private_key(ec.SECP256R1())
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
        return key


def public_key() -> str:
    return _b64(_point(_private_key().public_key()))


def _authorization(endpoint: str) -> str:
    key, parts = _private_key(), urlsplit(endpoint)
    claims = {"aud": f"{parts.scheme}://{parts.netloc}", "exp": int(time.time()) + 12 * 3600, "sub": CONTACT}
    unsigned = ".".join(_b64(json.dumps(part).encode()) for part in ({"typ": "JWT", "alg": "ES256"}, claims))
    r, s = decode_dss_signature(key.sign(unsigned.encode(), ec.ECDSA(hashes.SHA256())))
    return f"vapid t={unsigned}.{_b64(r.to_bytes(32) + s.to_bytes(32))}, k={_b64(_point(key.public_key()))}"


def encrypt(payload: bytes, p256dh: str, auth: str, key: ec.EllipticCurvePrivateKey | None = None, salt: bytes | None = None) -> bytes:
    """aes128gcm num registro só. key e salt são sempre novos; os testes passam os da RFC."""
    key, salt = key or ec.generate_private_key(ec.SECP256R1()), salt or os.urandom(16)
    receiver, sender = _unb64(p256dh), _point(key.public_key())
    shared = key.exchange(ec.ECDH(), ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), receiver))

    def derive(secret: bytes, with_salt: bytes, info: bytes, length: int) -> bytes:
        return HKDF(hashes.SHA256(), length, with_salt, info).derive(secret)

    secret = derive(shared, _unb64(auth), b"WebPush: info\0" + receiver + sender, 32)
    content_key = derive(secret, salt, b"Content-Encoding: aes128gcm\0", 16)
    nonce = derive(secret, salt, b"Content-Encoding: nonce\0", 12)
    return salt + (4096).to_bytes(4) + bytes([len(sender)]) + sender + AESGCM(content_key).encrypt(nonce, payload + b"\x02", None)


# --- Inscrições ------------------------------------------------------------------------

def subscribe(device_id: str, endpoint: str, p256dh: str, auth: str, language: str) -> None:
    parts = urlsplit(endpoint)
    host = parts.hostname or ""
    if parts.scheme != "https" or parts.port not in (None, 443) or not any(host == s or (s[0] == "." and host.endswith(s)) for s in SERVICES):
        raise PushError("Este navegador usa um serviço de avisos que o Paradgma não conhece.")
    try:
        encrypt(b"", p256dh, auth)
        if len(_unb64(auth)) != 16:
            raise ValueError
    except ValueError:
        raise PushError("A inscrição do navegador veio incompleta. Tente de novo.") from None
    with connect() as db:
        db.execute(
            "INSERT INTO push_subscriptions (endpoint, device_id, p256dh, auth, language, created_at) VALUES (?, ?, ?, ?, ?, ?)"
            " ON CONFLICT(endpoint) DO UPDATE SET device_id = excluded.device_id, p256dh = excluded.p256dh, auth = excluded.auth,"
            " language = excluded.language, created_at = excluded.created_at",
            (endpoint, device_id, p256dh, auth, language, iso(now())))
        db.execute(
            "DELETE FROM push_subscriptions WHERE device_id = ? AND endpoint NOT IN"
            " (SELECT endpoint FROM push_subscriptions WHERE device_id = ? ORDER BY created_at DESC, endpoint LIMIT ?)",
            (device_id, device_id, MAX_PER_DEVICE))


def unsubscribe(device_id: str, endpoint: str) -> None:
    with connect() as db:
        db.execute("DELETE FROM push_subscriptions WHERE device_id = ? AND endpoint = ?", (device_id, endpoint))


def subscriptions(device_id: str | None = None) -> list[dict[str, Any]]:
    """Só de aparelhos ainda pareados."""
    with connect() as db:
        rows = db.execute("SELECT s.* FROM push_subscriptions s JOIN devices d ON d.id = s.device_id").fetchall()
    return [dict(r) for r in rows if device_id in (None, r["device_id"])]


# --- Envio -------------------------------------------------------------------------------

class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_: Any, **__: Any) -> None:
        return None


_opener = urllib.request.build_opener(_NoRedirect)


def deliver(subscription: dict[str, Any], message: dict[str, Any]) -> None:
    """Envia agora. Levanta PushError; uma inscrição que o navegador cancelou sai do banco."""
    endpoint = subscription["endpoint"]
    payload = json.dumps(message, ensure_ascii=False).encode()
    if len(payload) > MAX_PAYLOAD:
        raise PushError("Aviso grande demais.")
    request = urllib.request.Request(  # noqa: S310 - https e o domínio conferidos ao inscrever
        endpoint, encrypt(payload, subscription["p256dh"], subscription["auth"]),
        {"Authorization": _authorization(endpoint), "Content-Encoding": "aes128gcm", "Content-Type": "application/octet-stream",
         "TTL": str(TTL), "Urgency": "high"})
    try:
        with _opener.open(request, timeout=10):
            pass
    except urllib.error.HTTPError as err:
        if err.code in (404, 410):
            unsubscribe(subscription["device_id"], endpoint)
            raise PushError("O navegador cancelou os avisos. Ligue de novo.") from None
        raise PushError(f"O serviço de avisos recusou o envio (erro {err.code}).") from None
    except OSError:
        raise PushError("O PC não conseguiu falar com o serviço de avisos. Confira a internet dele.") from None
