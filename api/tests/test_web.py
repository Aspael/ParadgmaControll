from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture
def web(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    out = tmp_path / "out"
    (out / "history").mkdir(parents=True)
    (out / "index.html").write_text("<h1>inicio</h1>")
    (out / "history" / "index.html").write_text("<h1>historico</h1>")
    (out / "404.html").write_text("<h1>404</h1>")
    monkeypatch.setenv("PARADGMA_WEB_DIR", str(out))
    return out


def client() -> TestClient:
    return TestClient(create_app(), base_url="http://127.0.0.1")


def test_serves_app_on_same_origin(web: Path) -> None:
    c = client()
    assert "inicio" in c.get("/").text
    assert "historico" in c.get("/history/").text
    assert c.get("/api/health").json()["status"] == "ok"


def test_unknown_api_route_is_json_404(web: Path) -> None:
    r = client().get("/api/nao-existe")
    assert r.status_code == 404
    assert r.headers["content-type"].startswith("application/json")


def test_security_headers(web: Path) -> None:
    r = client().get("/")
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["x-frame-options"] == "DENY"


def test_without_build_only_api(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PARADGMA_WEB_DIR", str(tmp_path / "vazio"))
    c = client()
    assert c.get("/").status_code == 404
    assert c.get("/api/health").status_code == 200


def test_webp_content_type(web: Path) -> None:
    (web / "foto.webp").write_bytes(b"RIFF")
    assert client().get("/foto.webp").headers["content-type"] == "image/webp"


def test_android_asset_links(client: TestClient) -> None:
    """Sem sessão e sem redirecionar: é o Chrome do celular que lê, para tirar a barra de endereço do app."""
    response = client.get("/.well-known/assetlinks.json", follow_redirects=False)
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/json"
    target = response.json()[0]["target"]
    assert target["package_name"] == "io.github.aspael.paradgma"
    assert len(target["sha256_cert_fingerprints"][0].split(":")) == 32
