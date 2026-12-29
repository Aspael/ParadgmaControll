"""Modo Ant (ver app/ant). Exige o aparelho liberado com o código do PC, como o chat."""

from collections.abc import Callable
from typing import Annotated, Any, Literal

from fastapi import APIRouter, HTTPException, Path, Query, Request
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field, StringConstraints

from app.ant import board, service
from app.routers.access import GrantedDevice

router = APIRouter(prefix="/ant", tags=["ant"])

MAX_FILE = 25 * 1024 * 1024

Executor = Literal["ollama", "anthropic", "openai", "claude_code", "codex", "opencode"]


class OrchestratorIn(BaseModel):
    executor: Executor
    model: str = Field("", max_length=100)


class WorkerIn(OrchestratorIn):
    name: str = Field(pattern=r"^[A-Za-z0-9_-]{1,30}$")
    role: str = Field("", max_length=300)
    area: str = Field("", max_length=120)
    after: list[str] = Field([], max_length=8)  # só começa depois que estes workers encerrarem
    mcps: list[str] | None = Field(None, max_length=30)  # quais MCPs ele usa; null = todos os ligados


class TaskIn(BaseModel):
    title: str = Field(max_length=board.MAX_TITLE)
    worker: str = Field(max_length=30)
    depends: list[int] = Field([], max_length=board.MAX_TASKS)
    approval: bool = False  # pedir aprovação antes de executar


Level = Literal["read", "edit", "commands", "full"]
Repeat = Annotated[int, Field(ge=1, le=100)]
EndTime = Annotated[str, StringConstraints(pattern=r"^(([01]\d|2[0-3]):[0-5]\d)?$")]  # HH:MM no relógio do PC; vazio = sem horário


class PlanIn(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80, pattern=r"^[^\r\n]+$")]
    objective: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]
    libraries: list[Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9@._/\[\]=<>~^ +#-]{1,60}$")]] = Field([], max_length=30)
    references: list[Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]] = Field([], max_length=20)
    orchestrator: OrchestratorIn | None = None
    workers: list[WorkerIn] = Field(min_length=1, max_length=8)
    tasks: list[TaskIn] = Field([], max_length=board.MAX_TASKS)
    folder: str = Field("", max_length=260)
    level: Level = "edit"
    budgetUsd: float | None = Field(None, gt=0, le=1000)
    repeat: Repeat = 1
    endTime: EndTime = ""


class ChangeIn(BaseModel):
    """Só muda o que vier."""

    level: Level | None = None
    repeat: Repeat | None = None
    endTime: EndTime | None = None


class ReviewIn(BaseModel):
    request: str = Field("", max_length=2000)


class TasksIn(BaseModel):
    tasks: list[TaskIn] = Field(min_length=1, max_length=board.MAX_TASKS)


# Personalizam a conta do Neurix: chamadas por tarefa, tokens por resposta e outro modelo para comparar.
Calls = Annotated[int | None, Query(ge=1, le=100)]
OutputTokens = Annotated[int | None, Query(alias="outputTokens", ge=1, le=100_000)]
Model = Annotated[str | None, Query(max_length=100)]


def _run(fn: Callable[..., Any], *args: Any) -> Any:
    try:
        return fn(*args)
    except service.AntError as err:
        raise HTTPException(err.status, str(err)) from None


@router.get("/options")
def options(_: GrantedDevice) -> dict:
    return service.options()


@router.post("/suggest")
def suggest(body: PlanIn, device: GrantedDevice) -> list[dict]:
    return _run(service.suggest, device.id, body.model_dump())


@router.post("/estimate")
def estimate(body: PlanIn, _: GrantedDevice, calls: Calls = None, output_tokens: OutputTokens = None, model: Model = None) -> dict:
    return _run(lambda: service.estimate(service.check(body.model_dump()), calls, output_tokens, model))


@router.get("/plans")
def list_plans(_: GrantedDevice) -> list[dict]:
    return service.list_projects()


@router.post("/plans")
def create(body: PlanIn, _: GrantedDevice) -> dict:
    return _run(service.create, body.model_dump())


@router.get("/plans/{plan_id}")
def read(plan_id: str, _: GrantedDevice) -> dict:
    return _run(service.view, plan_id)


@router.get("/plans/{plan_id}/estimate")
def estimate_plan(plan_id: str, _: GrantedDevice, calls: Calls = None, output_tokens: OutputTokens = None, model: Model = None) -> dict:
    return _run(service.estimate_plan, plan_id, calls, output_tokens, model)


@router.patch("/plans/{plan_id}")
def update(plan_id: str, body: ChangeIn, _: GrantedDevice) -> dict:
    return _run(service.update, plan_id, body.level, body.repeat, body.endTime)


@router.post("/plans/{plan_id}/suggest")
def review(plan_id: str, body: ReviewIn, device: GrantedDevice) -> list[dict]:
    return _run(service.review, device.id, plan_id, body.request)


@router.post("/plans/{plan_id}/tasks")
def add_tasks(plan_id: str, body: TasksIn, _: GrantedDevice) -> dict:
    return _run(service.add_tasks, plan_id, [t.model_dump() for t in body.tasks])


@router.put("/plans/{plan_id}/files/{name}")
async def receive(plan_id: str, name: Annotated[str, Path(max_length=255)], request: Request, _: GrantedDevice) -> dict[str, str]:
    """Um arquivo compartilhado pelo celular, no corpo do pedido."""
    data = bytearray()
    async for chunk in request.stream():
        data += chunk
        if len(data) > MAX_FILE:
            raise HTTPException(413, "O arquivo passa de 25 MB.")
    return {"path": await run_in_threadpool(_run, service.receive, plan_id, name, bytes(data))}


@router.post("/plans/{plan_id}/start")
def start(plan_id: str, device: GrantedDevice) -> dict:
    return _run(service.start, device.id, plan_id)


@router.post("/plans/{plan_id}/stop", status_code=204)
def stop(plan_id: str, _: GrantedDevice) -> None:
    service.stop(plan_id)


@router.delete("/plans/{plan_id}", status_code=204)
def delete(plan_id: str, _: GrantedDevice) -> None:
    _run(service.delete, plan_id)
