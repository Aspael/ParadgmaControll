import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core import db, security
from app.core.config import get_settings
from app.main import create_app
from app.routers import access as access_router
from app.services import access_service, agents_service, auth_service, chat_service, ntfy_service, pc_service, push_service, schedule_service, screen_service, session_adapters

# Ex.: postgresql://postgres@127.0.0.1:55432/postgres. Os dados desse banco são APAGADOS.
POSTGRES = os.environ.get("PARADGMA_TEST_POSTGRES")
ORIGIN = {"Origin": "http://127.0.0.1"}


class FakeBackend:
    """Substitui o Windows nos testes: nada de bloquear, suspender ou desligar de verdade."""

    def __init__(self) -> None:
        self.level, self.muted = 40, False
        self.calls: list[str] = []
        self.shutdown_pending = False

    def get_volume(self) -> tuple[int, bool]:
        return self.level, self.muted

    def set_volume(self, level: int | None, muted: bool | None) -> None:
        if level is not None:
            self.level = level
        if muted is not None:
            self.muted = muted

    def lock(self) -> None:
        self.calls.append("lock")

    def suspend(self) -> None:
        self.calls.append("suspend")

    def shutdown(self, delay: int) -> None:
        self.calls.append(f"shutdown:{delay}")
        self.shutdown_pending = True

    def cancel_shutdown(self) -> bool:
        was, self.shutdown_pending = self.shutdown_pending, False
        return was

    def screenshot_png(self) -> bytes:
        return b"\x89PNG\r\n\x1a\nfake"

    def screen_frame(self) -> tuple[bytes, tuple[int, int]]:
        return bytes([200, 80, 20]) * (1600 * 900), (1600, 900)


class FakeIndicator:
    """Registra o aviso do PC em vez de desenhar uma janela de verdade."""

    def __init__(self) -> None:
        self.shown: list[list[str]] = []

    def update(self, names: list[str]) -> None:
        self.shown.append(list(names))

    def close(self) -> None:
        self.shown.append([])


class FakeChatWindow:
    """Registra o que iria para a janela de chat do PC."""

    def __init__(self) -> None:
        self.shown: list[str] = []
        self.closed = 0

    def show(self, msg: screen_service.Message) -> None:
        self.shown.append(f"{msg.device_name}: {msg.text}")

    def joined(self, name: str) -> None:
        self.shown.append(f"* {name} entrou")

    def close(self) -> None:
        self.closed += 1


@pytest.fixture(autouse=True)
def isolated(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """Cada teste usa config, banco e "Windows" próprios — nunca os do usuário."""
    path = tmp_path / "config.toml"
    monkeypatch.setenv("PARADGMA_CONFIG", str(path))
    monkeypatch.setenv("PARADGMA_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("PARADGMA_ANT__FOLDER", str(tmp_path / "planos"))
    # Detecção de agentes: nada de rodar claude/opencode reais nos testes.
    monkeypatch.setattr(agents_service, "which", lambda name: None)
    monkeypatch.setattr(agents_service, "OLLAMA_DEFAULT_URL", "http://127.0.0.1:1")
    agents_service.clear_cache()
    session_adapters.reset()
    chat_service.stop_all()
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "claude"))
    monkeypatch.delenv("OPENCODE_SERVER_PASSWORD", raising=False)
    for var in ("PARADGMA_NETWORK__PORT", "PARADGMA_DEV__DEBUG", "PARADGMA_AI__PROVIDER"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setattr(pc_service, "backend", FakeBackend())
    monkeypatch.setattr(ntfy_service, "notify", lambda *_: None)  # nenhum aviso de verdade
    monkeypatch.setattr(push_service, "deliver", lambda *_: None)
    monkeypatch.setattr(screen_service, "indicator", FakeIndicator())
    monkeypatch.setattr(screen_service, "chat_window", FakeChatWindow())
    screen_service.room.reset()
    schedule_service.forget_firing()
    # Executa "depois da resposta" na hora, para o teste ver o efeito.
    monkeypatch.setattr(pc_service, "run_later", lambda fn, delay=0: fn())
    for limiter in (security.pair_attempts, security.pair_failures, security.device_requests, security.stream_requests,
                    access_router.code_attempts, access_router.code_failures):
        limiter.reset()
    get_settings.cache_clear()
    if POSTGRES:  # a mesma suíte em cima de um Postgres de teste, com o banco zerado
        from tests.test_dbkit import wipe

        wipe(POSTGRES)
        monkeypatch.setenv("PARADGMA_DATABASE__URL", POSTGRES)
    yield path
    if POSTGRES:
        db._open(POSTGRES, os.environ.get("PARADGMA_DB_PASSWORD")).close()
    db._open.cache_clear()
    get_settings.cache_clear()


# Compatível com os testes antigos.
@pytest.fixture
def isolated_config(isolated: Path) -> Path:
    return isolated


@pytest.fixture
def client() -> TestClient:
    # client=127.0.0.1: como o tailscale serve e o next dev, que conectam pelo loopback.
    return TestClient(create_app(), base_url="http://127.0.0.1", client=("127.0.0.1", 50000))


@pytest.fixture
def paired(client: TestClient) -> TestClient:
    """Cliente já pareado (com cookie de sessão)."""
    code, _ = auth_service.create_pairing_code(5)
    r = client.post("/api/pair", json={"code": code}, headers={**ORIGIN, "User-Agent": "Mozilla/5.0 (Linux; Android 14) Chrome/130 Mobile"})
    assert r.status_code == 204, r.text
    return client


@pytest.fixture
def granted(paired: TestClient) -> TestClient:
    """Aparelho pareado e liberado para ver tela, capturar e desligar."""
    access_service.grant(auth_service.list_devices()[0].id, 24)
    return paired


@pytest.fixture
def fake_pc() -> FakeBackend:
    return pc_service.backend  # type: ignore[return-value]


@pytest.fixture
def fake_indicator() -> FakeIndicator:
    return screen_service.indicator  # type: ignore[return-value]


@pytest.fixture
def fake_chat_window() -> FakeChatWindow:
    return screen_service.chat_window  # type: ignore[return-value]
