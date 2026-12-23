"""Ligar computador: endereço do equipamento da pessoa."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import ConfigError, load_settings
from tests.conftest import ORIGIN


def test_needs_paired_device(client: TestClient) -> None:
    assert client.get("/api/wake").status_code == 401
    assert client.put("/api/wake", json={"url": "http://100.100.1.2"}, headers=ORIGIN).status_code == 401


def test_save_change_and_remove(paired: TestClient) -> None:
    assert paired.get("/api/wake").json() == {"url": None, "fixed": False}
    for url in ("https://ligador.tail1234.ts.net/ligar?chave=abc", "http://100.100.1.2:8080/on", "http://192.168.0.50/ligar"):
        assert paired.put("/api/wake", json={"url": f" {url} "}, headers=ORIGIN).json() == {"url": url, "fixed": False}
        assert paired.get("/api/wake").json() == {"url": url, "fixed": False}
    assert "chave=abc" not in paired.get("/api/tasks").text
    assert paired.delete("/api/wake", headers=ORIGIN).status_code == 204
    assert paired.get("/api/wake").json() == {"url": None, "fixed": False}


@pytest.mark.parametrize("url", [
    "javascript:alert(1)", "https://exemplo.com/ligar", "https://ts.net.exemplo.com", "http://8.8.8.8", "http://127.0.0.1:8000",
    "https://a:b@ligador.tail1234.ts.net", "http://192.168.0.5:99999", "ligador", "https://exemplo.com\\.tail1.ts.net",
])
def test_refused(paired: TestClient, url: str) -> None:
    assert paired.put("/api/wake", json={"url": url}, headers=ORIGIN).status_code == 422
    assert paired.get("/api/wake").json() == {"url": None, "fixed": False}


def test_config_toml_wins_without_restart(paired: TestClient, isolated: Path) -> None:
    saved = "http://192.168.0.50/ligar"
    paired.put("/api/wake", json={"url": saved}, headers=ORIGIN)
    isolated.write_text('[wake]\nurl = "https://ligador.tail1234.ts.net/ligar"\n', encoding="utf-8")
    assert paired.get("/api/wake").json() == {"url": "https://ligador.tail1234.ts.net/ligar", "fixed": True}
    assert paired.put("/api/wake", json={"url": saved}, headers=ORIGIN).status_code == 409
    assert paired.delete("/api/wake", headers=ORIGIN).status_code == 409
    isolated.write_text('[wake]\nurl = ""\n', encoding="utf-8")
    assert paired.get("/api/wake").json() == {"url": saved, "fixed": False}


def test_config_toml_refuses_public_address(isolated: Path) -> None:
    isolated.write_text('[wake]\nurl = "https://exemplo.com/ligar?chave=SEGREDO"\n', encoding="utf-8")
    with pytest.raises(ConfigError, match="wake.url") as err:
        load_settings()
    assert "SEGREDO" not in str(err.value)
