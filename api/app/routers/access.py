"""Liberação por tempo (ver app/services/access_service.py)."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.core.config import get_settings
from app.core.security import CurrentDevice, RateLimiter, StreamingDevice
from app.services import access_service, history_service
from app.services.auth_service import Device

router = APIRouter(prefix="/access", tags=["access"])

# 5 tentativas por minuto por aparelho; 10 erros → bloqueio de 15 minutos.
code_attempts = RateLimiter(limit=5, window=60)
code_failures = RateLimiter(limit=10, window=15 * 60)


def _require_grant(device: Device) -> Device:
    if access_service.granted_until(device.id) is None:
        raise HTTPException(403, "Este aparelho precisa ser liberado no PC para usar esta ação.")
    return device


def require_granted(device: CurrentDevice) -> Device:
    return _require_grant(device)


def require_granted_stream(device: StreamingDevice) -> Device:
    return _require_grant(device)


GrantedDevice = Annotated[Device, Depends(require_granted)]
GrantedStreamingDevice = Annotated[Device, Depends(require_granted_stream)]


class AccessOut(BaseModel):
    grantedUntil: str | None
    pending: bool
    hours: int
    codeMinutes: int


@router.get("", response_model=AccessOut)
def status(device: CurrentDevice) -> AccessOut:
    cfg = get_settings().access
    return AccessOut(
        grantedUntil=access_service.granted_until(device.id),
        pending=any(r.device_id == device.id for r in access_service.pending_requests()),
        hours=cfg.hours,
        codeMinutes=cfg.code_minutes,
    )


@router.post("/request", status_code=204)
def request_access(device: CurrentDevice) -> None:
    access_service.request_access(device.id, device.name)
    print(
        f'\n[acesso] "{device.name}" pediu para ver a tela, capturar, desligar e conversar com a IA do PC.\n'
        "         Para liberar: no painel do Paradgma, Aparelhos > Gerar código,\n"
        "         ou rode em outro terminal: paradgma remote access authorize\n",
        flush=True,
    )


class CodeIn(BaseModel):
    code: str = Field(min_length=1, max_length=20)


@router.post("/redeem", response_model=AccessOut)
def redeem(body: CodeIn, device: CurrentDevice) -> AccessOut:
    if code_failures.count(device.id) >= code_failures.limit:
        raise HTTPException(429, "Muitos códigos errados. Aguarde 15 minutos.")
    if not code_attempts.hit(device.id):
        raise HTTPException(429, "Muitas tentativas. Aguarde um minuto.")
    hours = get_settings().access.hours
    if access_service.redeem(device.id, body.code, hours) is None:
        code_failures.hit(device.id)
        raise HTTPException(403, "Código inválido ou expirado. Gere outro no PC.")
    history_service.record(
        device.id, "Liberar tela, captura e desligamento", "completed", f"Aparelho liberado por {hours} h com código do PC."
    )
    return status(device)
