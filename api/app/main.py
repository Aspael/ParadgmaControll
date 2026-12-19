from fastapi import FastAPI

from app import __version__
from app.core.config import settings
from app.routers import health


def create_app() -> FastAPI:
    app = FastAPI(
        title="ParadgmaControll API",
        version=__version__,
        # Documentação só em modo debug.
        docs_url="/api/docs" if settings.debug else None,
        redoc_url=None,
        openapi_url="/api/openapi.json" if settings.debug else None,
    )

    # Todas as rotas ficam sob /api. Sem CORS: o front-end é servido na mesma origem.
    app.include_router(health.router, prefix="/api")

    return app


app = create_app()
