from fastapi.testclient import TestClient

from app.main import create_app


def get(host: str) -> int:
    return TestClient(create_app(), base_url=f"http://{host}").get("/api/health").status_code


def test_loopback_and_tailnet_allowed() -> None:
    assert get("127.0.0.1") == 200
    assert get("localhost") == 200
    assert get("meu-pc.tail1234.ts.net") == 200


def test_other_hosts_blocked() -> None:
    # DNS rebinding: um site externo apontando para 127.0.0.1 chega com o próprio Host.
    assert get("evil.example.com") == 400
    assert get("192.168.0.10") == 400
