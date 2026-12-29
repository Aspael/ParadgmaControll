import mimetypes
import os
import threading
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app import __version__
from app.core.config import LOOPBACK_HOSTS, Settings, bundle_dir, get_settings, is_frozen
from app.ant import service as ant_service
from app.core.security import OriginGuard
from app.routers import access, ant, auth, chat, health, mcps, neurix, notices, pc, screen, sessions, system, tasks, terminal, wake
from app.services import agents_service, chat_service, metrics_service, schedule_service, screen_service, tailscale_service, terminal_service, vps_service

# O Python 3.12 não conhece .webp: sem isto as imagens sairiam como text/plain.
mimetypes.add_type("image/webp", ".webp")
mimetypes.add_type("application/manifest+json", ".webmanifest")
# O registro do Windows pode dizer que .js é text/plain, e aí o navegador recusa o service worker.
mimetypes.add_type("text/javascript", ".js")


def web_dir() -> Path:
    """Front-end compilado (`npm run build` em app/ gera app/out; no Paradgma.exe
    vem junto, na pasta web). PARADGMA_WEB_DIR muda o local."""
    custom = os.environ.get("PARADGMA_WEB_DIR")
    if custom:
        return Path(custom)
    if is_frozen():
        return bundle_dir() / "web"
    return Path(__file__).resolve().parents[2] / "app" / "out"


SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
}

# O Chrome do celular busca este arquivo no endereço do próprio PC para abrir o app Android
# (android/) em tela cheia. A impressão digital é a do certificado que assina o APK: é pública.
ANDROID_ASSET_LINKS = [
    {
        "relation": ["delegate_permission/common.handle_all_urls"],
        "target": {
            "namespace": "android_app",
            "package_name": "io.github.aspael.paradgma",
            "sha256_cert_fingerprints": [
                "C4:31:9D:AA:3B:F3:E4:26:F2:56:69:8E:DF:D0:8C:80:89:55:EB:7A:32:DE:39:D9:BA:13:18:A7:A7:81:13:A6"
            ],
        },
    }
]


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
    if settings.network.public_host:  # [network] public_url do config.toml
        hosts.add(settings.network.public_host)
    return sorted(hosts)


def https_redirect_url(request: Request) -> str | None:
    """Endereço https:// para quem abriu o app por http:// na tailnet.

    O `tailscale serve` repassa as duas portas para cá: pela 443 (HTTPS) manda
    `X-Forwarded-Proto: https`; pela 80 (HTTP) não manda esse cabeçalho. Sem
    HTTPS o cookie de sessão (Secure) não é salvo, então redireciona.
    O nome curto do MagicDNS (http://meu-pc) vai para o nome completo
    (https://meu-pc.<tailnet>.ts.net), o único com certificado.
    Só vale para pedidos que vieram por proxy (X-Forwarded-For); o acesso direto
    por 127.0.0.1 não muda.
    """
    if "x-forwarded-for" not in request.headers:
        return None
    host = (request.headers.get("x-forwarded-host") or request.headers.get("host") or "").split(",")[0].strip()
    hostname = urlsplit(f"//{host}").hostname or ""
    if hostname and "." not in hostname:
        full = tailscale_service.self_dns_name()
        if not full or full.split(".")[0].lower() != hostname:
            return None
        hostname = full
    elif not hostname.endswith(".ts.net"):
        return None
    elif request.headers.get("x-forwarded-proto", "").split(",")[0].strip().lower() == "https":
        return None
    query = f"?{request.url.query}" if request.url.query else ""
    return f"https://{hostname}{request.url.path}{query}"


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # Amostra a CPU em segundo plano (regra "CPU alta por 5 minutos").
    metrics_service.sampler.start()
    schedule_service.scheduler.start()  # desligamento agendado
    # Detecta as integrações já no início: a tela "Integrações" abre sem esperar.
    threading.Thread(target=agents_service.detect_all, name="agents-warmup", daemon=True).start()
    net = app.state.settings.network
    relay = vps_service.Relay(net) if net.mode == "vps" else None
    if relay:
        relay.start()
    yield
    if relay:
        await relay.stop()
    metrics_service.sampler.stop()
    schedule_service.scheduler.stop()
    screen_service.indicator.close()  # tira a faixa de aviso do PC ao encerrar
    screen_service.chat_window.close()
    ant_service.stop_all()
    chat_service.stop_all()
    terminal_service.manager.close_all("O servidor do Paradgma foi encerrado.")


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    debug = settings.dev.debug

    app = FastAPI(
        lifespan=lifespan,
        title="Paradgma API",
        version=__version__,
        # Documentação só em modo debug.
        docs_url="/api/docs" if debug else None,
        redoc_url=None,
        openapi_url="/api/openapi.json" if debug else None,
    )
    app.state.settings = settings
    # A ordem importa: o último adicionado roda primeiro (Host → Origin → rota).
    app.add_middleware(OriginGuard)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=allowed_hosts(settings))

    # Todas as rotas ficam sob /api. Sem CORS: o front-end é servido na mesma origem.
    # Só /health e /pair funcionam sem sessão; o resto exige aparelho pareado.
    for router in (health.router, auth.router, system.router, pc.router, screen.router, tasks.router, terminal.router, neurix.router, access.router, chat.router, wake.router, ant.router, sessions.router, mcps.router, notices.router):
        app.include_router(router, prefix="/api")

    @app.api_route("/api/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"], include_in_schema=False)
    async def api_not_found(path: str) -> None:
        # Rota /api inexistente responde JSON, não a página 404 do front-end.
        raise HTTPException(status_code=404, detail="Rota não encontrada.")

    @app.get("/.well-known/assetlinks.json", include_in_schema=False)
    async def asset_links() -> JSONResponse:
        return JSONResponse(ANDROID_ASSET_LINKS)

    @app.post("/share/", include_in_schema=False)
    async def share_without_worker() -> RedirectResponse:
        # Quem recebe o compartilhamento é o service worker (app/public/sw.js). Chegou aqui: ele ainda não estava instalado.
        return RedirectResponse("/share/?retry=1", status_code=303)

    @app.middleware("http")
    async def security_headers(request: Request, call_next) -> Response:  # type: ignore[no-untyped-def]
        response: Response = await call_next(request)
        for name, value in SECURITY_HEADERS.items():
            response.headers.setdefault(name, value)
        return response

    @app.middleware("http")
    async def tailnet_https_redirect(request: Request, call_next) -> Response:  # type: ignore[no-untyped-def]
        target = https_redirect_url(request)
        if target:
            return RedirectResponse(target, status_code=308)
        return await call_next(request)

    # Front-end na mesma origem: https://<pc>.ts.net/ abre o app, /api/... a API.
    web = web_dir()
    if (web / "index.html").is_file():
        app.mount("/", StaticFiles(directory=web, html=True), name="web")

    return app


def app_factory() -> FastAPI:
    """Usado pelo uvicorn com --reload (`app.main:app_factory`, factory=True)."""
    return create_app()
