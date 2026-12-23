"""Histórico, tarefas da IA e integrações com agentes."""

from typing import Annotated

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from app.core.security import CurrentDevice
from app.services import agents_service, history_service, session_adapters

router = APIRouter()

AI_UNAVAILABLE = "A IA ainda não está disponível nesta versão. Use os botões de Ferramentas."


@router.get("/tasks", tags=["tasks"])
def history(_: CurrentDevice) -> list[dict]:
    return history_service.list_tasks()


class TaskIn(BaseModel):
    request: str = Field(min_length=1, max_length=4000)


@router.post("/tasks", tags=["tasks"])
def create_task(body: TaskIn, _: CurrentDevice) -> dict:
    # O ciclo de tool calling (OpenAI/Anthropic) entra na próxima etapa.
    raise HTTPException(503, AI_UNAVAILABLE)


@router.get("/integrations", tags=["integrations"])
def integrations(_: CurrentDevice, refresh: bool = False) -> list[dict]:
    """Detecta as integrações no PC (só leitura; cache de 15 s)."""
    return agents_service.detect_all(refresh=refresh)


class ConnectIn(BaseModel):
    url: str = Field(min_length=1, max_length=300)


def _connectable(integration_id: str) -> None:
    if integration_id not in agents_service.DETECTORS:
        raise HTTPException(404, "Integração não encontrada.")
    if integration_id not in agents_service.NAMES:
        raise HTTPException(501, "Esta integração não se conecta por endereço.")


@router.post("/integrations/{integration_id}/connect", tags=["integrations"])
def connect_integration(integration_id: str, body: ConnectIn, _: CurrentDevice) -> dict:
    """Testa o endereço do servidor e guarda no config.toml."""
    _connectable(integration_id)
    try:
        return agents_service.connect(integration_id, body.url)
    except agents_service.ConnectError as err:
        raise HTTPException(409, str(err)) from None


@router.post("/integrations/{integration_id}/disconnect", tags=["integrations"])
def disconnect_integration(integration_id: str, _: CurrentDevice) -> dict:
    _connectable(integration_id)
    try:
        return agents_service.disconnect(integration_id)
    except agents_service.ConnectError as err:
        raise HTTPException(409, str(err)) from None


@router.get("/integrations/{integration_id}/session", tags=["integrations"])
def integration_session(
    integration_id: str, _: CurrentDevice,
    session: Annotated[str | None, Query(max_length=80, pattern=r"^[A-Za-z0-9_\-]+$")] = None,
) -> dict:
    """Handshake com o programa e o banner da sessão (só leitura)."""
    if integration_id not in session_adapters.ADAPTERS:
        raise HTTPException(404, "Integração não encontrada.")
    return session_adapters.session_banner(integration_id, session)


def _server_action(integration_id: str, device: CurrentDevice, verb: str, done: str) -> dict:
    # Nada do pedido vira comando: o id só escolhe entre comandos fixos.
    if integration_id not in agents_service.DETECTORS:
        raise HTTPException(404, "Integração não encontrada.")
    if integration_id not in agents_service.STARTABLE:
        raise HTTPException(501, "O servidor desta integração não pode ser controlado pelo celular.")
    name = agents_service.NAMES[integration_id]
    task = history_service.record(device.id, f"{verb} o servidor do {name}")
    try:
        info = agents_service.start(integration_id) if verb == "Iniciar" else agents_service.stop(integration_id)
    except agents_service.StartError as err:
        history_service.finish(task, "failed", str(err))
        raise HTTPException(err.status, str(err)) from None
    except Exception:
        history_service.finish(task, "failed", "Erro inesperado.")
        raise
    history_service.finish(task, "completed", f"Servidor do {name} {done}.")
    return info


@router.post("/integrations/{integration_id}/start", tags=["integrations"])
def start_integration(integration_id: str, device: CurrentDevice) -> dict:
    """Inicia o servidor no PC. Exige [agents] allow_start, ligado no próprio PC."""
    return _server_action(integration_id, device, "Iniciar", "iniciado")


@router.post("/integrations/{integration_id}/stop", tags=["integrations"])
def stop_integration(integration_id: str, device: CurrentDevice) -> dict:
    """Para o servidor, só se foi iniciado pelo Paradgma."""
    return _server_action(integration_id, device, "Parar", "parado")
