"""Painel do modo Ant: resumo, execuções, aprovação e eventos ao vivo (SSE).

O {id} é o do plano. Exige o aparelho liberado com o código do PC, como o resto do modo.
"""

import asyncio
import json
import time
from collections.abc import AsyncIterator
from typing import Annotated, Any

from fastapi import APIRouter, Header, HTTPException
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from app.ant import service, store
from app.core.security import StreamingDevice
from app.routers.access import GrantedStreamingDevice
from app.services import access_service

router = APIRouter(prefix="/sessions", tags=["sessions"])

TICK = 0.3            # de quanto em quanto tempo olha se algo mudou
KEEPALIVE = 15        # comentário vazio, e nova conferência do acesso
MAX_SECONDS = 600     # depois disso fecha: o navegador reabre sozinho, de onde parou


class Decision(BaseModel):
    approved: bool


def _run(fn: Any, *args: Any) -> Any:
    try:
        return fn(*args)
    except service.AntError as err:
        raise HTTPException(err.status, str(err)) from None


@router.get("/active")
def active(device: StreamingDevice) -> dict | None:
    """Para o ícone do topo: null se nada roda ou se o aparelho não está liberado."""
    plan_id = service.active()
    if plan_id is None or access_service.granted_until(device.id) is None:
        return None
    return _run(service.panel, plan_id)


@router.get("/{plan_id}/painel")
def panel(plan_id: str, _: GrantedStreamingDevice) -> dict:
    return _run(service.panel, plan_id)


@router.get("/{plan_id}/runs")
def runs(plan_id: str, _: GrantedStreamingDevice) -> list[dict]:
    return store.list_runs(plan_id)


@router.post("/{plan_id}/tasks/{number}/approval", status_code=204)
def approval(plan_id: str, number: int, body: Decision, device: GrantedStreamingDevice) -> None:
    _run(service.decide, device.id, plan_id, number, body.approved)


def message(event: dict[str, Any]) -> str:
    return f"id: {event['id']}\nevent: {event['kind']}\ndata: {json.dumps(event, ensure_ascii=False)}\n\n"


async def stream(plan_id: str, device_id: str, after: int) -> AsyncIterator[str]:
    """log, task.update, approval.request e session.update do banco; "progress" quando só o gasto mudou."""
    yield "retry: 2000\n\n"
    start = checked = time.monotonic()
    seen = -1
    while time.monotonic() - start < MAX_SECONDS:
        if store.version != seen:
            seen = store.version
            events = await run_in_threadpool(store.events_after, plan_id, after)
            for event in events:
                after = event["id"]
                yield message(event)
            if not events:
                yield "event: progress\ndata: {}\n\n"
        if time.monotonic() - checked > KEEPALIVE:
            checked = time.monotonic()
            if await run_in_threadpool(access_service.granted_until, device_id) is None:
                return  # a liberação acabou ou foi retirada
            yield ": .\n\n"
        await asyncio.sleep(TICK)


@router.get("/{plan_id}/events")
def events(plan_id: str, device: GrantedStreamingDevice, after: int = 0,
           last_event_id: Annotated[str | None, Header()] = None) -> StreamingResponse:
    """SSE. Ao reconectar, o navegador manda Last-Event-ID e recebe só o que perdeu."""
    _run(service.panel, plan_id)  # 404 se não existe
    start = int(last_event_id) if last_event_id and last_event_id.isdigit() else after
    return StreamingResponse(stream(plan_id, device.id, start), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache, no-transform", "X-Accel-Buffering": "no"})
