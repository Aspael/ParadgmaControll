"""MCPs: ferramentas a mais para os agentes (ver app/mcps). Exige o aparelho liberado com o código do PC."""

from collections.abc import Callable
from typing import Annotated, Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, StringConstraints

from app.mcps import builtin, service
from app.routers.access import GrantedDevice

router = APIRouter(prefix="/mcps", tags=["mcps"])


class McpIn(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40, pattern=r"^[^\r\n]+$")]
    about: Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)] = ""
    command: str = Field("", max_length=1000)
    url: str = Field("", max_length=500)
    # Só os NOMES das variáveis do Windows: o valor (a senha) nunca passa pelo celular.
    env: list[Annotated[str, StringConstraints(pattern=r"^[A-Za-z_][A-Za-z0-9_]{0,79}$")]] = Field([], max_length=10)


class SwitchIn(BaseModel):
    on: bool


def _run(fn: Callable[..., Any], *args: Any) -> Any:
    try:
        return fn(*args)
    except service.McpsError as err:
        raise HTTPException(err.status, str(err)) from None


@router.get("")
def listing(_: GrantedDevice) -> dict:
    return service.listing()


@router.get("/lessons")
def lessons(_: GrantedDevice) -> dict:
    path = builtin.lessons_path()
    return {"file": f"{path.parent.name}/{path.name}", "text": builtin.lessons()}


@router.post("")
def add(body: McpIn, device: GrantedDevice) -> dict:
    return _run(service.add, device.id, body.name, body.about, body.command, body.url, body.env)


@router.patch("/{mcp_id}")
def switch(mcp_id: str, body: SwitchIn, device: GrantedDevice) -> dict:
    """Ligar um MCP de fora também testa de novo. Responde na hora, com state "checking"."""
    return _run(service.switch, device.id, mcp_id, body.on)


@router.delete("/{mcp_id}", status_code=204)
def remove(mcp_id: str, device: GrantedDevice) -> None:
    _run(service.remove, device.id, mcp_id)
