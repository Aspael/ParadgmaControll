"""Proteções HTTP (docs/pt/seguranca.md, seções 2 e 3).

- `require_device`: toda rota da API (menos /health e /pair) exige sessão válida.
- `origin_guard`: requisições que alteram estado precisam de `Origin` igual ao do
  próprio servidor. Bloqueia sites abertos no navegador do PC que tentem mandar
  POST para 127.0.0.1 (CSRF).
- Limites de requisições em memória.
"""

from __future__ import annotations

import time
from collections import defaultdict, deque
from threading import Lock
from typing import Annotated
from urllib.parse import urlsplit

from fastapi import Depends, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint

from app.core.config import LOOPBACK_HOSTS, get_settings
from app.services import auth_service
from app.services.auth_service import COOKIE_NAME, Device

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


class RateLimiter:
    """Janela deslizante simples: no máximo `limit` eventos por `window` segundos por chave."""

    def __init__(self, limit: int, window: float) -> None:
        self.limit, self.window = limit, window
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def hit(self, key: str) -> bool:
        """Registra um evento. False = passou do limite."""
        t = time.monotonic()
        with self._lock:
            q = self._hits[key]
            while q and t - q[0] > self.window:
                q.popleft()
            if len(q) >= self.limit:
                return False
            q.append(t)
            return True

    def count(self, key: str) -> int:
        t = time.monotonic()
        with self._lock:
            q = self._hits[key]
            while q and t - q[0] > self.window:
                q.popleft()
            return len(q)

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


# /api/pair: 5 tentativas por minuto por IP; 10 falhas → bloqueio de 15 minutos.
pair_attempts = RateLimiter(limit=5, window=60)
pair_failures = RateLimiter(limit=10, window=15 * 60)
# Demais rotas: 120 requisições por minuto por aparelho.
device_requests = RateLimiter(limit=120, window=60)
# Tela remota (quadros + chat) e ícones: limite próprio, mais alto.
stream_requests = RateLimiter(limit=400, window=60)


def client_ip(request: Request) -> str:
    return request.client.host if request.client else "?"


def _host_only(value: str) -> str:
    return urlsplit(f"//{value}").hostname or ""


def is_loopback_request(request: Request) -> bool:
    return _host_only(request.headers.get("host", "")) in LOOPBACK_HOSTS


def set_session_cookie(response: Response, request: Request, token: str) -> None:
    max_age = get_settings().auth.session_days * 86400
    response.set_cookie(
        COOKIE_NAME,
        token,
        max_age=max_age,
        httponly=True,
        samesite="strict",
        # Secure sempre, exceto acesso direto por 127.0.0.1/localhost (desenvolvimento).
        # Pelo Tailscale ou no modo LAN o endereço nunca é de loopback.
        secure=not is_loopback_request(request),
        path="/",
    )


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(COOKIE_NAME, path="/")


def _authenticated(request: Request, limiter: RateLimiter) -> Device:
    device = auth_service.authenticate(request.cookies.get(COOKIE_NAME), get_settings().auth.session_days)
    if device is None:
        raise HTTPException(status_code=401, detail="Aparelho não pareado ou sessão expirada.")
    if not limiter.hit(device.id):
        raise HTTPException(status_code=429, detail="Muitas requisições. Aguarde um minuto.")
    return device


def require_device(request: Request) -> Device:
    return _authenticated(request, device_requests)


def require_streaming_device(request: Request) -> Device:
    return _authenticated(request, stream_requests)


CurrentDevice = Annotated[Device, Depends(require_device)]
StreamingDevice = Annotated[Device, Depends(require_streaming_device)]


def allowed_origins(request: Request) -> set[str]:
    """host[:porta] aceitos no Origin: o próprio Host e, vindo de um proxy local
    (tailscale serve, next dev), o X-Forwarded-Host."""
    hosts = {request.headers.get("host", "").lower()}
    if client_ip(request) in {"127.0.0.1", "::1"} and request.headers.get("x-forwarded-host"):
        hosts.add(request.headers["x-forwarded-host"].split(",")[0].strip().lower())
    return {h for h in hosts if h}


class OriginGuard(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        if request.method not in SAFE_METHODS and request.url.path.startswith("/api/"):
            origin = request.headers.get("origin")
            netloc = urlsplit(origin).netloc.lower() if origin else ""
            if not netloc or netloc not in allowed_origins(request):
                return JSONResponse({"detail": "Origem da requisição não permitida."}, status_code=403)
        return await call_next(request)
