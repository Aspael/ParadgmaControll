"""Terminal remoto (ver app/services/terminal_service.py e docs/pt/seguranca.md).

Fluxo: o celular pede acesso → no PC, `paradgma remote terminal authorize` mostra
uma senha → o celular digita a senha e recebe um token de sessão (só na memória
da página, cabeçalho X-Terminal-Token) → lê a saída por long-polling e envia o
que é digitado.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from pydantic import BaseModel, Field

from app.core.config import get_settings
from app.core.security import CurrentDevice, RateLimiter, StreamingDevice
from app.services import terminal_service
from app.services.auth_service import Device
from app.services.terminal_service import TerminalError, manager

router = APIRouter(prefix="/terminal", tags=["terminal"])

# Senha: 5 tentativas por minuto por aparelho; 10 erros → bloqueio de 15 minutos.
code_attempts = RateLimiter(limit=5, window=60)
code_failures = RateLimiter(limit=10, window=15 * 60)

DISABLED = (
    "O terminal remoto está desativado neste PC. Para usar, o dono do PC precisa ativar "
    "[terminal] enabled = true no api/config.toml e reiniciar o Paradgma."
)

TokenHeader = Annotated[str | None, Header(alias="X-Terminal-Token")]


def require_enabled() -> None:
    if not get_settings().terminal.enabled:
        raise HTTPException(403, DISABLED)


def _session(token: str | None, device: Device) -> terminal_service.Session:
    try:
        return manager.get(token, device.id)
    except TerminalError as err:
        raise HTTPException(err.status, str(err)) from None


class StatusOut(BaseModel):
    enabled: bool
    shell: str
    sessionMinutes: int
    idleMinutes: int
    codeMinutes: int
    pending: bool


@router.get("/status", response_model=StatusOut)
def status(device: CurrentDevice) -> StatusOut:
    cfg = get_settings().terminal
    return StatusOut(
        enabled=cfg.enabled,
        shell=cfg.shell,
        sessionMinutes=cfg.session_minutes,
        idleMinutes=cfg.idle_minutes,
        codeMinutes=cfg.code_minutes,
        pending=cfg.enabled and terminal_service.has_pending_request(device.id),
    )


@router.post("/request", status_code=204, dependencies=[Depends(require_enabled)])
def request_access(device: CurrentDevice) -> None:
    terminal_service.request_access(device.id, device.name)
    print(
        f'\n[terminal] "{device.name}" pediu acesso ao terminal remoto.\n'
        "           Para autorizar: no painel do Paradgma, Terminal remoto > Gerar senha,\n"
        "           ou rode em outro terminal: paradgma remote terminal authorize\n",
        flush=True,
    )


class OpenIn(BaseModel):
    code: str = Field(min_length=1, max_length=20)
    cols: int = Field(80, ge=20, le=400)
    rows: int = Field(24, ge=5, le=200)


class OpenOut(BaseModel):
    token: str
    shell: str
    sessionMinutes: int
    idleMinutes: int


@router.post("/open", response_model=OpenOut, dependencies=[Depends(require_enabled)])
def open_terminal(body: OpenIn, device: CurrentDevice) -> OpenOut:
    if code_failures.count(device.id) >= code_failures.limit:
        raise HTTPException(429, "Muitas senhas erradas. Aguarde 15 minutos.")
    if not code_attempts.hit(device.id):
        raise HTTPException(429, "Muitas tentativas. Aguarde um minuto.")
    if not terminal_service.consume_code(device.id, body.code):
        code_failures.hit(device.id)
        raise HTTPException(403, "Senha inválida ou expirada. Gere outra no PC.")
    cfg = get_settings().terminal
    try:
        token = manager.open(device.id, device.name, cfg.shell, body.cols, body.rows)
    except TerminalError as err:
        raise HTTPException(err.status, str(err)) from None
    return OpenOut(token=token, shell=cfg.shell, sessionMinutes=cfg.session_minutes, idleMinutes=cfg.idle_minutes)


class OutputOut(BaseModel):
    data: str
    next: int
    closed: bool
    reason: str | None = None


@router.get("/output", response_model=OutputOut)
def output(
    device: StreamingDevice,
    x_terminal_token: TokenHeader = None,
    after: int = Query(0, ge=0),
    wait: float = Query(20, ge=0, le=25),
) -> OutputOut:
    """Long-polling: responde assim que houver saída nova (ou depois de `wait` segundos)."""
    session = _session(x_terminal_token, device)
    data, end, reason = manager.read(session, after, wait)
    return OutputOut(data=data, next=end, closed=reason is not None, reason=reason)


class InputIn(BaseModel):
    data: str = Field(min_length=1, max_length=terminal_service.MAX_INPUT)


@router.post("/input", status_code=204)
def send_input(body: InputIn, device: StreamingDevice, x_terminal_token: TokenHeader = None) -> None:
    session = _session(x_terminal_token, device)
    try:
        manager.write(session, body.data)
    except TerminalError as err:
        raise HTTPException(err.status, str(err)) from None


class ResizeIn(BaseModel):
    cols: int = Field(ge=20, le=400)
    rows: int = Field(ge=5, le=200)


@router.post("/resize", status_code=204)
def resize(body: ResizeIn, device: StreamingDevice, x_terminal_token: TokenHeader = None) -> None:
    manager.resize(_session(x_terminal_token, device), body.cols, body.rows)


@router.post("/close", status_code=204)
def close(device: CurrentDevice, x_terminal_token: TokenHeader = None) -> None:
    try:
        session = manager.get(x_terminal_token, device.id)
    except TerminalError:
        return  # já encerrada
    manager.close(session, "Sessão encerrada no celular.")
