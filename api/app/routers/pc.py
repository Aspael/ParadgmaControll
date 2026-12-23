"""Ferramentas de controle do PC: volume, energia e captura de tela (botões diretos, sem IA)."""

from collections.abc import Callable
from datetime import UTC

from fastapi import APIRouter, HTTPException, Response
from pydantic import AwareDatetime, BaseModel, Field, model_validator

from app.core.db import iso, now
from app.core.security import CurrentDevice
from app.routers.access import GrantedDevice
from app.services import history_service, pc_service, schedule_service
from app.services.pc_service import SHUTDOWN_DELAY_SECONDS, PcError

router = APIRouter()


def _windows_error(err: Exception) -> HTTPException:
    if isinstance(err, PcError):
        return HTTPException(err.status, str(err))
    return HTTPException(500, "O Windows não respondeu a esse comando.")


class VolumeOut(BaseModel):
    level: int
    muted: bool


class VolumeIn(BaseModel):
    level: int | None = Field(default=None, ge=0, le=100)
    muted: bool | None = None

    @model_validator(mode="after")
    def _something(self) -> "VolumeIn":
        if self.level is None and self.muted is None:
            raise ValueError("informe level ou muted")
        return self


@router.get("/volume", response_model=VolumeOut, tags=["pc"])
def get_volume(_: CurrentDevice) -> dict:
    try:
        return pc_service.get_volume()
    except Exception as err:  # noqa: BLE001 - erros de COM do Windows
        raise _windows_error(err) from None


@router.put("/volume", response_model=VolumeOut, tags=["pc"])
def set_volume(body: VolumeIn, _: CurrentDevice) -> dict:
    # Volume é risco baixo e muda várias vezes ao deslizar: não vai para o histórico.
    try:
        return pc_service.set_volume(body.level, body.muted)
    except Exception as err:  # noqa: BLE001
        raise _windows_error(err) from None


def _power(device_id: str, label: str, done: str, action: Callable[[], None], later: bool) -> None:
    """Registra no histórico ANTES de executar. Bloquear/suspender rodam depois da resposta."""
    task = history_service.record(device_id, label)
    if later:
        history_service.finish(task, "completed", done)
        pc_service.run_later(action)
        return
    try:
        action()
    except Exception as err:  # noqa: BLE001
        http = _windows_error(err)
        history_service.finish(task, "failed", str(http.detail))
        raise http from None
    history_service.finish(task, "completed", done)


@router.post("/power/lock", status_code=204, tags=["pc"])
def lock(device: CurrentDevice) -> None:
    _power(device.id, "Bloquear o PC", "Sessão do Windows bloqueada.", pc_service.backend.lock, later=True)


@router.post("/power/suspend", status_code=204, tags=["pc"])
def suspend(device: CurrentDevice) -> None:
    _power(device.id, "Suspender o PC", "PC suspenso. O acesso remoto foi encerrado.", pc_service.backend.suspend, later=True)


@router.post("/power/shutdown", status_code=204, tags=["pc"])
def shutdown(device: GrantedDevice) -> None:
    _power(
        device.id,
        "Desligar o PC",
        f"Desligamento agendado para daqui a {SHUTDOWN_DELAY_SECONDS} segundos.",
        lambda: pc_service.backend.shutdown(SHUTDOWN_DELAY_SECONDS),
        later=False,
    )


@router.post("/power/shutdown/cancel", status_code=204, tags=["pc"])
def cancel_shutdown(device: CurrentDevice) -> None:
    # Cancelar não exige a liberação: só evita o desligamento.
    if not pc_service.backend.cancel_shutdown():
        raise HTTPException(409, "Não havia desligamento agendado.")
    schedule_service.forget_firing()
    history_service.record(device.id, "Cancelar o desligamento", "completed", "Desligamento cancelado.")


class ScheduleIn(BaseModel):
    at: AwareDatetime  # data e hora com fuso (o celular manda em UTC)


class ScheduleOut(BaseModel):
    at: str | None
    warning: bool = False  # o Windows já está nos segundos finais


def _schedule_out(plan: schedule_service.Schedule | None) -> ScheduleOut:
    return ScheduleOut(at=iso(plan.at), warning=plan.warning) if plan else ScheduleOut(at=None)


@router.get("/power/schedule", response_model=ScheduleOut, tags=["pc"])
def get_schedule(_: CurrentDevice) -> ScheduleOut:
    return _schedule_out(schedule_service.current())


@router.put("/power/schedule", response_model=ScheduleOut, tags=["pc"])
def set_schedule(body: ScheduleIn, device: GrantedDevice) -> ScheduleOut:
    try:
        return _schedule_out(schedule_service.set_schedule(body.at.astimezone(UTC), device.id))
    except schedule_service.ScheduleError as err:
        raise HTTPException(422, str(err)) from None


@router.delete("/power/schedule", status_code=204, tags=["pc"])
def cancel_schedule(device: CurrentDevice) -> None:
    if not schedule_service.cancel(device.id):
        raise HTTPException(409, "Não havia desligamento agendado.")


@router.post("/screenshot", tags=["pc"])
def screenshot(device: GrantedDevice) -> dict:
    task = history_service.record(device.id, "Capturar a tela")
    try:
        shot_id = pc_service.take_screenshot()
    except Exception as err:  # noqa: BLE001
        history_service.finish(task, "failed", "Não foi possível capturar a tela.")
        raise _windows_error(err) from None
    history_service.finish(task, "completed", "Tela capturada e enviada ao celular.")
    # A imagem fica só na memória do PC e no celular; não vai para a IA.
    return {"url": f"/api/screenshots/{shot_id}.png", "takenAt": iso(now())}


@router.get("/screenshots/{shot_id}.png", tags=["pc"])
def get_screenshot(shot_id: str, _: GrantedDevice) -> Response:
    png = pc_service.get_screenshot(shot_id)
    if png is None:
        raise HTTPException(404, "Captura expirada. Tire outra.")
    return Response(png, media_type="image/png", headers={"Cache-Control": "no-store"})
