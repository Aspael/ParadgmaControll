"""http:// na tailnet (porta 80 do tailscale serve) redireciona para https://."""

from fastapi.testclient import TestClient

from app.main import create_app

TAILNET = "meu-pc.tail1234.ts.net"


def client(host: str = TAILNET) -> TestClient:
    return TestClient(create_app(), base_url=f"http://{host}", follow_redirects=False)


def test_http_via_tailscale_redirects_to_https() -> None:
    r = client().get("/pair/?x=1", headers={"X-Forwarded-For": "100.64.0.2", "X-Forwarded-Host": TAILNET})
    assert r.status_code == 308
    assert r.headers["location"] == f"https://{TAILNET}/pair/?x=1"


def test_https_via_tailscale_is_served() -> None:
    headers = {"X-Forwarded-For": "100.64.0.2", "X-Forwarded-Host": TAILNET, "X-Forwarded-Proto": "https"}
    assert client().get("/api/health", headers=headers).status_code == 200


def test_direct_local_access_is_not_redirected() -> None:
    assert client("127.0.0.1").get("/api/health").status_code == 200
    # Sem proxy (sem X-Forwarded-For) também não redireciona.
    assert client().get("/api/health").status_code == 200


def test_magicdns_short_name_redirects_to_full_name(monkeypatch) -> None:
    from app.services import tailscale_service

    monkeypatch.setattr(tailscale_service, "self_dns_name", lambda: TAILNET)
    r = client("meu-pc").get("/", headers={"X-Forwarded-For": "100.64.0.2", "X-Forwarded-Host": "meu-pc"})
    assert r.status_code == 308
    assert r.headers["location"] == f"https://{TAILNET}/"
    # Outro nome curto qualquer não é redirecionado (e o Host é recusado).
    r = client("outro").get("/", headers={"X-Forwarded-For": "100.64.0.2", "X-Forwarded-Host": "outro"})
    assert r.status_code == 400
