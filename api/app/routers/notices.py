"""Avisos: ao vivo com o app aberto (SSE) e a inscrição do Web Push para quando ele está fechado."""

import asyncio
import json
import time
from collections.abc import AsyncIterator
from typing import Literal

from fastapi import APIRouter, HTTPException
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app.core.security import CurrentDevice, StreamingDevice
from app.services import auth_service, notice_service, push_service

router = APIRouter(tags=["notices"])

TICK = 0.5
KEEPALIVE = 15        # comentário vazio, e nova conferência do pareamento
MAX_SECONDS = 600     # depois disso fecha: o navegador reabre sozinho

Language = Literal["pt", "en", "es"]


async def stream(device_id: str, after: int, language: str) -> AsyncIterator[str]:
    yield "retry: 3000\n\n"
    start = checked = time.monotonic()
    while time.monotonic() - start < MAX_SECONDS:
        if notice_service.last_id > after:
            newest = notice_service.last_id
            for notice in await run_in_threadpool(notice_service.after, after, device_id, language):
                yield f"id: {notice['id']}\nevent: notice\ndata: {json.dumps(notice, ensure_ascii=False)}\n\n"
            after = newest
        if time.monotonic() - checked > KEEPALIVE:
            checked = time.monotonic()
            if all(d.id != device_id for d in await run_in_threadpool(auth_service.list_devices)):
                return  # o aparelho foi removido
            yield ": .\n\n"
        await asyncio.sleep(TICK)


@router.get("/notices/events")
def events(device: StreamingDevice, language: Language = "pt") -> StreamingResponse:
    """Só o que acontecer daqui em diante: o que passou com o app fechado já chegou pelo push."""
    return StreamingResponse(stream(device.id, notice_service.last_id, language), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache, no-transform", "X-Accel-Buffering": "no"})


class Keys(BaseModel):
    p256dh: str = Field(min_length=80, max_length=100, pattern=r"^[A-Za-z0-9_-]+$")
    auth: str = Field(min_length=20, max_length=30, pattern=r"^[A-Za-z0-9_-]+$")


class Subscription(BaseModel):
    endpoint: str = Field(min_length=20, max_length=1000)
    keys: Keys
    language: Language = "pt"


class Endpoint(BaseModel):
    endpoint: str = Field(min_length=1, max_length=1000)


@router.get("/push")
def key(_: CurrentDevice) -> dict[str, str]:
    return {"key": push_service.public_key()}


@router.post("/push", status_code=204)
def subscribe(body: Subscription, device: CurrentDevice) -> None:
    try:
        push_service.subscribe(device.id, body.endpoint, body.keys.p256dh, body.keys.auth, body.language)
    except push_service.PushError as err:
        raise HTTPException(422, str(err)) from None


@router.post("/push/off", status_code=204)
def unsubscribe(body: Endpoint, device: CurrentDevice) -> None:
    push_service.unsubscribe(device.id, body.endpoint)


@router.post("/push/test", status_code=204)
def test(device: CurrentDevice) -> None:
    try:
        notice_service.test(device.id)
    except push_service.PushError as err:
        raise HTTPException(502, str(err)) from None
