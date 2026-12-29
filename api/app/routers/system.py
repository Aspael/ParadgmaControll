"""Métricas, processos e programas instalados."""

from typing import Literal

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel

from app import __version__
from app.core.security import CurrentDevice, StreamingDevice
from app.services import apps_service, history_service, metrics_service, process_service, update_service
from app.services.process_service import ProcessError

router = APIRouter()

AI_UNAVAILABLE = "A IA ainda não está disponível nesta versão."


@router.get("/update", tags=["system"])
def update(_: CurrentDevice) -> dict:
    """A versão do PC e a mais nova publicada, se houver."""
    return {"current": __version__, "latest": update_service.available()}


@router.get("/dashboard", tags=["dashboard"])
def dashboard(_: CurrentDevice) -> dict:
    return metrics_service.dashboard()


@router.get("/dashboard/insight", tags=["dashboard"])
def insight(_: CurrentDevice) -> dict:
    # A explicação por IA (sem ferramentas) entra junto com o provedor de IA.
    raise HTTPException(503, AI_UNAVAILABLE)


@router.get("/processes", tags=["processes"])
def processes(_: CurrentDevice) -> list[dict]:
    return process_service.list_processes()


@router.post("/processes/{pid}/stop", status_code=204, tags=["processes"])
def stop_process(pid: int, device: CurrentDevice) -> None:
    task = history_service.record(device.id, f"Parar o processo PID {pid}")
    try:
        name = process_service.stop_process(pid)
    except ProcessError as err:
        history_service.finish(task, "failed", str(err))
        raise HTTPException(err.status, str(err)) from None
    history_service.finish(task, "completed", f"{name} foi encerrado.")


@router.get("/apps", tags=["apps"])
def apps(_: CurrentDevice) -> list[dict]:
    return apps_service.list_apps()


@router.post("/apps/{app_id}/open", status_code=204, tags=["apps"])
def open_app(app_id: str, device: CurrentDevice) -> None:
    entry = apps_service.open_app(app_id)
    if entry is None:
        raise HTTPException(404, "Programa não encontrado ou não permitido.")
    history_service.record(device.id, f"Abrir {entry.name}", "completed", f"{entry.name} foi aberto no PC.")


@router.get("/apps/{app_id}/icon", tags=["apps"])
def app_icon(app_id: str, _: StreamingDevice) -> Response:
    png = apps_service.icon_png(app_id)
    if png is None:
        raise HTTPException(404, "Ícone indisponível.")
    return Response(png, media_type="image/png", headers={"Cache-Control": "private, max-age=86400"})


class CategoryUpdate(BaseModel):
    category: Literal["browser", "code_editor", "music", "video", "communication", "game", "office", "other"]


@router.patch("/apps/{app_id}", status_code=204, tags=["apps"])
def set_category(app_id: str, body: CategoryUpdate, _: CurrentDevice) -> None:
    if not apps_service.set_category(app_id, body.category):
        raise HTTPException(404, "Programa não encontrado.")
