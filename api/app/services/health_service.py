from dataclasses import dataclass

from app import __version__


@dataclass(frozen=True)
class HealthStatus:
    status: str
    version: str


def get_health() -> HealthStatus:
    """Estado da API. No futuro pode verificar banco, provedor de IA etc."""
    return HealthStatus(status="ok", version=__version__)
