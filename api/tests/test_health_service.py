from app import __version__
from app.services.health_service import get_health


def test_get_health() -> None:
    result = get_health()
    assert result.status == "ok"
    assert result.version == __version__
