"""Ligar computador: guarda o endereço do equipamento que liga o PC.

Com o PC desligado esta API também está, então quem recebe o pedido é um aparelho
da própria pessoa (Arduino com Wi-Fi, ESP32, Raspberry Pi...), sempre ligado e
alcançável pelo Tailscale. O celular abre o endereço direto; o PC nunca o acessa.
Guia: docs/pt/ligar-computador.md
"""

import ipaddress
from urllib.parse import urlsplit

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.core.db import connect
from app.core.security import CurrentDevice
from app.services import history_service

router = APIRouter(prefix="/wake", tags=["wake"])

# Tailscale (100.64.0.0/10) e redes de casa, que a tailnet alcança por um subnet router.
_NETWORKS = [ipaddress.ip_network(n) for n in ("100.64.0.0/10", "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")]


def check_url(url: str) -> str:
    url = url.strip()
    try:
        parts = urlsplit(url)
        parts.port  # noqa: B018 - porta inválida levanta ValueError
    except ValueError:
        raise HTTPException(422, "Endereço inválido.") from None
    host = (parts.hostname or "").lower()
    if parts.scheme not in ("http", "https") or not host or "@" in parts.netloc or not url.isprintable() or " " in url or "\\" in url:
        raise HTTPException(422, "Endereço inválido: use http:// ou https://, sem usuário e senha.")
    if not host.endswith(".ts.net"):
        try:
            ip = ipaddress.ip_address(host)
        except ValueError:
            ip = None
        if ip is None or not any(ip in net for net in _NETWORKS):
            raise HTTPException(422, "Use um endereço da sua tailnet (*.ts.net ou 100.x.x.x) ou da rede de casa.")
    return url


class WakeOut(BaseModel):
    url: str | None


class WakeIn(BaseModel):
    url: str = Field(min_length=1, max_length=300)


@router.get("", response_model=WakeOut)
def get_wake(_: CurrentDevice) -> dict:
    with connect() as db:
        row = db.execute("SELECT url FROM wake_device WHERE id = 1").fetchone()
    return {"url": row["url"] if row else None}


@router.put("", response_model=WakeOut)
def set_wake(body: WakeIn, device: CurrentDevice) -> dict:
    url = check_url(body.url)
    with connect() as db:
        db.execute("INSERT INTO wake_device (id, url) VALUES (1, ?) ON CONFLICT(id) DO UPDATE SET url = excluded.url", (url,))
    # Sem o endereço no histórico: ele pode levar uma chave da pessoa.
    history_service.record(device.id, "Definir o equipamento que liga o PC", "completed", "Endereço salvo.")
    return {"url": url}


@router.delete("", status_code=204)
def delete_wake(device: CurrentDevice) -> None:
    with connect() as db:
        db.execute("DELETE FROM wake_device")
    history_service.record(device.id, "Remover o equipamento que liga o PC", "completed", "Endereço removido.")
