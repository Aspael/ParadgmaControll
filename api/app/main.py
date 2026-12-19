import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app import __version__
from app.core.config import LOOPBACK_HOSTS, Settings, get_settings
from app.routers import health


def web_dir() -> Path:
    """Front-end compilado (`npm run build` em app/ gera app/out). PARADGMA_WEB_DIR muda o local."""
    custom = os.environ.get("PARADGMA_WEB_DIR")
    return Path(custom) if custom else Path(__file__).resolve().parents[2] / "app" / "out"


SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
}


def allowed_hosts(settings: Settings) -> list[str]:
    """Valores aceitos no cabeçalho Host.

    Mesmo escutando só em 127.0.0.1, um site malicioso aberto no navegador do PC
    poderia alcançar a API por DNS rebinding; recusar Hosts estranhos bloqueia isso.
    """
    hosts = set(LOOPBACK_HOSTS)
    if settings.network.mode == "tailscale":
        hosts.add("*.ts.net")  # https://<pc>.<tailnet>.ts.net, via tailscale serve
    elif settings.network.mode == "lan":
        hosts.add(settings.network.host)
    return sorted(hosts)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    debug = settings.dev.debug

    app = FastAPI(
        title="ParadgmaControll API",
        version=__version__,
        # Documentação só em modo debug.
        docs_url="/api/docs" if debug else None,
        redoc_url=None,
        openapi_url="/api/openapi.json" if debug else None,
    )
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=allowed_hosts(settings))

    # Todas as rotas ficam sob /api. Sem CORS: o front-end é servido na mesma origem.
    app.include_router(health.router, prefix="/api")

    @app.api_route("/api/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"], include_in_schema=False)
    async def api_not_found(path: str) -> None:
        # Rota /api inexistente responde JSON, não a página 404 do front-end.
        raise HTTPException(status_code=404, detail="Rota não encontrada.")

    @app.middleware("http")
    async def security_headers(request: Request, call_next) -> Response:  # type: ignore[no-untyped-def]
        response: Response = await call_next(request)
        for name, value in SECURITY_HEADERS.items():
            response.headers.setdefault(name, value)
        return response

    # Front-end na mesma origem: https://<pc>.ts.net/ abre o app, /api/... a API.
    web = web_dir()
    if (web / "index.html").is_file():
        app.mount("/", StaticFiles(directory=web, html=True), name="web")

    return app


def app_factory() -> FastAPI:
    """Usado pelo uvicorn com --reload (`app.main:app_factory`, factory=True)."""
    return create_app()
