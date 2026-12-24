"""Chat com os programas de IA (ver app/services/chat_service.py).

Exige o aparelho liberado com o código do PC: aqui a IA lê e, se permitido, altera arquivos.
"""

from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from app.routers.access import GrantedDevice, GrantedStreamingDevice
from app.services import chat_service

router = APIRouter(prefix="/integrations/{integration_id}/chat", tags=["chat"])


def _known(integration_id: str) -> None:
    if integration_id not in chat_service.NAMES:
        raise HTTPException(404, "Integração não encontrada.")


@router.get("")
def options(integration_id: str, device: GrantedDevice) -> dict:
    _known(integration_id)
    return {**chat_service.options(integration_id), "current": chat_service.current(device.id, integration_id)}


class MessageIn(BaseModel):
    text: str = Field(min_length=1, max_length=chat_service.MAX_TEXT)
    chat: str | None = Field(default=None, max_length=40)
    model: str | None = Field(default=None, max_length=100)
    level: Literal["read", "edit", "commands", "full"] = "read"
    folder: str | None = Field(default=None, max_length=260)


@router.post("/messages")
def send(integration_id: str, body: MessageIn, device: GrantedDevice) -> dict:
    _known(integration_id)
    try:
        return chat_service.send(device.id, integration_id, body.chat, body.text, body.model, body.level, body.folder)
    except chat_service.ChatError as err:
        raise HTTPException(err.status, str(err)) from None


@router.get("/events")
def events(
    integration_id: str, device: GrantedStreamingDevice, chat: Annotated[str, Query(max_length=40)],
    after: Annotated[int, Query(ge=0)] = 0, wait: Annotated[float, Query(ge=0, le=25)] = 20,
) -> dict:
    """Long-polling: responde assim que houver evento novo."""
    try:
        return chat_service.read(device.id, integration_id, chat, after, wait)
    except chat_service.ChatError as err:
        raise HTTPException(err.status, str(err)) from None


class RevertIn(BaseModel):
    chat: str = Field(max_length=40)
    turn: int = Field(ge=0)
    files: list[int] | None = Field(default=None, min_length=1, max_length=chat_service.MAX_CHANGES)


@router.post("/revert")
def revert(integration_id: str, body: RevertIn, device: GrantedDevice) -> dict:
    """Reverte os arquivos alterados numa resposta; files = posições na lista (vazio = todos)."""
    _known(integration_id)
    try:
        return chat_service.revert(device.id, integration_id, body.chat, body.turn, body.files)
    except chat_service.ChatError as err:
        raise HTTPException(err.status, str(err)) from None


class StopIn(BaseModel):
    chat: str = Field(max_length=40)


@router.post("/stop", status_code=204)
def stop(integration_id: str, body: StopIn, device: GrantedDevice) -> None:
    try:
        chat_service.stop(device.id, integration_id, body.chat)
    except chat_service.ChatError as err:
        raise HTTPException(err.status, str(err)) from None
