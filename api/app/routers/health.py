from fastapi import APIRouter
from pydantic import BaseModel

from app.services import health_service

router = APIRouter(tags=["health"])


class HealthResponse(BaseModel):
    status: str
    version: str


@router.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    """Verifica se a API está no ar."""
    result = health_service.get_health()
    return HealthResponse(status=result.status, version=result.version)
