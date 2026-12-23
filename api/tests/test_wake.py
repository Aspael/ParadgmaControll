"""Ligar computador: endereço do equipamento da pessoa."""

import pytest
from fastapi.testclient import TestClient

from tests.conftest import ORIGIN


def test_needs_paired_device(client: TestClient) -> None:
    assert client.get("/api/wake").status_code == 401
    assert client.put("/api/wake", json={"url": "http://100.100.1.2"}, headers=ORIGIN).status_code == 401


def test_save_change_and_remove(paired: TestClient) -> None:
    assert paired.get("/api/wake").json() == {"url": None}
    for url in ("https://ligador.tail1234.ts.net/ligar?chave=abc", "http://100.100.1.2:8080/on", "http://192.168.0.50/ligar"):
        assert paired.put("/api/wake", json={"url": f" {url} "}, headers=ORIGIN).json() == {"url": url}
        assert paired.get("/api/wake").json() == {"url": url}
    assert "chave=abc" not in paired.get("/api/tasks").text
    assert paired.delete("/api/wake", headers=ORIGIN).status_code == 204
    assert paired.get("/api/wake").json() == {"url": None}


@pytest.mark.parametrize("url", [
    "javascript:alert(1)", "https://exemplo.com/ligar", "https://ts.net.exemplo.com", "http://8.8.8.8", "http://127.0.0.1:8000",
    "https://a:b@ligador.tail1234.ts.net", "http://192.168.0.5:99999", "ligador", "https://exemplo.com\\.tail1.ts.net",
])
def test_refused(paired: TestClient, url: str) -> None:
    assert paired.put("/api/wake", json={"url": url}, headers=ORIGIN).status_code == 422
    assert paired.get("/api/wake").json() == {"url": None}
