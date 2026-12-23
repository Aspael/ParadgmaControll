"""Tela remota: somente visualização + chat entre os aparelhos que estão vendo.

Não há rota de mouse nem de teclado. Enquanto alguém vê, o PC mostra um aviso.
"""

from fastapi import APIRouter, HTTPException, Query, Response
from pydantic import BaseModel, Field

from app.core.security import StreamingDevice
from app.routers.access import GrantedStreamingDevice
from app.services import history_service, pc_service, screen_service
from app.services.screen_service import room

router = APIRouter(prefix="/screen", tags=["screen"])

NO_STORE = {"Cache-Control": "no-store"}


@router.get("/frame.jpg")
def frame(device: GrantedStreamingDevice) -> Response:
    if room.touch(device.id, device.name):
        history_service.record(
            device.id, "Ver a tela remotamente", "completed", "Visualização iniciada (somente ver; o PC mostrou o aviso)."
        )
    try:
        raw, size = pc_service.backend.screen_frame()
        jpeg = screen_service.frame_jpeg(raw, size)
    except Exception:  # noqa: BLE001 - tela bloqueada, sem monitor etc.
        raise HTTPException(503, "Não foi possível capturar a tela agora.") from None
    return Response(jpeg, media_type="image/jpeg", headers=NO_STORE)


class ViewerOut(BaseModel):
    id: str
    name: str
    current: bool


class MessageOut(BaseModel):
    id: int
    deviceName: str
    text: str
    sentAt: str
    mine: bool


class SessionOut(BaseModel):
    viewers: list[ViewerOut]
    messages: list[MessageOut]


def _message(m: screen_service.Message, me: str) -> MessageOut:
    return MessageOut(id=m.id, deviceName=m.device_name, text=m.text, sentAt=m.sent_at, mine=m.device_id == me)


@router.get("/session", response_model=SessionOut)
def session(device: GrantedStreamingDevice, after: int = Query(0, ge=0)) -> SessionOut:
    """Quem está vendo e as mensagens novas (o celular consulta a cada ~1,5 s)."""
    room.touch(device.id, device.name)
    return SessionOut(
        viewers=[ViewerOut(id=v.device_id, name=v.name, current=v.device_id == device.id) for v in room.viewers()],
        messages=[_message(m, device.id) for m in room.messages_after(after)],
    )


class ChatIn(BaseModel):
    text: str = Field(min_length=1, max_length=screen_service.MAX_TEXT)


@router.post("/chat", response_model=MessageOut)
def chat(body: ChatIn, device: GrantedStreamingDevice) -> MessageOut:
    msg = room.post(device.id, device.name, body.text)
    if msg is None:
        raise HTTPException(422, "Mensagem vazia.")
    return _message(msg, device.id)


@router.post("/leave", status_code=204)
def leave(device: StreamingDevice) -> None:
    room.leave(device.id)
