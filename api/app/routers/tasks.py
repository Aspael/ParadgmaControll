"""Histórico, tarefas da IA e integrações com agentes."""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.core.security import CurrentDevice
from app.services import agents_service, history_service

router = APIRouter()

AI_UNAVAILABLE = "A IA ainda não está disponível nesta versão. Use os botões de Ferramentas."
INTEGRATIONS = ("claude_code", "opencode", "langgraph", "python")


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
    """Detecta Claude Code, OpenCode e LangGraph no PC (só leitura; cache de 15 s)."""
    return agents_service.detect_all(refresh=refresh)


@router.post("/integrations/{integration_id}/{action}", tags=["integrations"])
def set_integration(integration_id: str, action: str, _: CurrentDevice) -> dict:
    if integration_id not in INTEGRATIONS or action not in ("connect", "disconnect"):
        raise HTTPException(404, "Integração não encontrada.")
    raise HTTPException(501, "Integrações com agentes estão previstas para a v0.4.")
