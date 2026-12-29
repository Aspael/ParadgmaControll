from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field

from app.core.security import (
    CurrentDevice,
    clear_session_cookie,
    client_ip,
    pair_attempts,
    pair_failures,
    set_session_cookie,
)
from app.services import auth_service, notice_service, ntfy_service

router = APIRouter(tags=["auth"])


class PairRequest(BaseModel):
    code: str = Field(min_length=1, max_length=32)


@router.post("/pair", status_code=204)
def pair(body: PairRequest, request: Request, response: Response) -> None:
    """Troca o código mostrado no PC (`python -m app pair`) por uma sessão neste aparelho."""
    ip = client_ip(request)
    if pair_failures.count(ip) >= pair_failures.limit:
        raise HTTPException(429, "Muitas tentativas erradas. Tente de novo em 15 minutos.")
    if not pair_attempts.hit(ip):
        raise HTTPException(429, "Muitas tentativas. Aguarde um minuto.")

    name = auth_service.device_name_from_user_agent(request.headers.get("user-agent", ""))
    result = auth_service.pair(body.code, name)
    if result is None:
        pair_failures.hit(ip)
        raise HTTPException(400, "Código inválido ou expirado. Gere outro no PC.")
    new, token = result
    ntfy_service.notify("Aparelho novo no Paradgma", f"{new.name} foi pareado. Se não foi você, remova em Aparelhos, no painel do PC.")
    notice_service.publish("paired", skip=new.id, device=new.name)
    set_session_cookie(response, request, token)


class DeviceOut(BaseModel):
    id: str
    name: str
    lastSeenAt: str
    current: bool


@router.get("/devices", response_model=list[DeviceOut])
def devices(device: CurrentDevice) -> list[DeviceOut]:
    return [
        DeviceOut(id=d.id, name=d.name, lastSeenAt=d.last_seen_at, current=d.id == device.id)
        for d in auth_service.list_devices()
    ]


@router.delete("/devices/{device_id}", status_code=204)
def revoke(device_id: str, device: CurrentDevice, response: Response) -> None:
    if not auth_service.revoke(device_id):
        raise HTTPException(404, "Aparelho não encontrado.")
    if device_id == device.id:
        clear_session_cookie(response)
