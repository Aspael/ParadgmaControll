"""Ligar computador: guarda o endereço do equipamento que liga o PC.

Com o PC desligado esta API também está, então quem recebe o pedido é um aparelho
da própria pessoa (Arduino com Wi-Fi, ESP32, Raspberry Pi...), sempre ligado e
alcançável pelo Tailscale. O celular abre o endereço direto; o PC nunca o acessa.
Guia: docs/pt/ligar-computador.md
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.core.config import ConfigError, check_wake_url, get_settings, load_settings
from app.core.db import connect
from app.core.security import CurrentDevice
from app.services import history_service

router = APIRouter(prefix="/wake", tags=["wake"])

FIXED = "O endereço está definido no config.toml do PC, em [wake]. Mude por lá."


def _config_url() -> str:
    """[wake] url do config.toml, lido na hora (vale sem reiniciar)."""
    try:
        return load_settings().wake.url
    except ConfigError:
        return get_settings().wake.url


def _refuse_if_fixed() -> None:
    if _config_url():
        raise HTTPException(409, FIXED)


class WakeOut(BaseModel):
    url: str | None
    fixed: bool = False  # definido no config.toml: o celular não muda


class WakeIn(BaseModel):
    url: str = Field(min_length=1, max_length=300)


@router.get("", response_model=WakeOut)
def get_wake(_: CurrentDevice) -> dict:
    if url := _config_url():
        return {"url": url, "fixed": True}
    with connect() as db:
        row = db.execute("SELECT url FROM wake_device WHERE id = 1").fetchone()
    return {"url": row["url"] if row else None}


@router.put("", response_model=WakeOut)
def set_wake(body: WakeIn, device: CurrentDevice) -> dict:
    _refuse_if_fixed()
    try:
        url = check_wake_url(body.url)
    except ValueError as err:
        raise HTTPException(422, str(err)) from None
    with connect() as db:
        db.execute("INSERT INTO wake_device (id, url) VALUES (1, ?) ON CONFLICT(id) DO UPDATE SET url = excluded.url", (url,))
    # Sem o endereço no histórico: ele pode levar uma chave da pessoa.
    history_service.record(device.id, "Definir o equipamento que liga o PC", "completed", "Endereço salvo.")
    return {"url": url}


@router.delete("", status_code=204)
def delete_wake(device: CurrentDevice) -> None:
    _refuse_if_fixed()
    with connect() as db:
        db.execute("DELETE FROM wake_device")
    history_service.record(device.id, "Remover o equipamento que liga o PC", "completed", "Endereço removido.")
