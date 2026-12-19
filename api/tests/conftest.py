from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.main import create_app


@pytest.fixture(autouse=True)
def isolated_config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """Cada teste usa um config.toml próprio (inexistente = padrões), nunca o do usuário."""
    path = tmp_path / "config.toml"
    monkeypatch.setenv("PARADGMA_CONFIG", str(path))
    for var in ("PARADGMA_NETWORK__PORT", "PARADGMA_DEV__DEBUG", "PARADGMA_AI__PROVIDER"):
        monkeypatch.delenv(var, raising=False)
    get_settings.cache_clear()
    yield path
    get_settings.cache_clear()


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app(), base_url="http://127.0.0.1")
