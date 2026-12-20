from app.services.tailscale_service import TailscaleStatus, parse_status

STATUS = {
    "BackendState": "Running",
    "Self": {"DNSName": "meu-pc.tail1234.ts.net."},
    "CertDomains": ["meu-pc.tail1234.ts.net"],
}


def serve_to(target: str) -> dict:
    return {
        "TCP": {"443": {"HTTPS": True}},
        "Web": {"meu-pc.tail1234.ts.net:443": {"Handlers": {"/": {"Proxy": target}}}},
    }


def test_ready_when_serving_our_port() -> None:
    s = parse_status(STATUS, serve_to("http://127.0.0.1:8000"), 8000)
    assert s.ready
    assert s.url == "https://meu-pc.tail1234.ts.net"
    assert s.problems() == []


def test_not_serving_yet() -> None:
    s = parse_status(STATUS, {}, 8000)
    assert not s.serving and not s.ready
    assert "tailscale up" in s.problems()[0]


def test_other_service_on_443_is_reported() -> None:
    s = parse_status(STATUS, serve_to("http://127.0.0.1:3000"), 8000)
    assert not s.serving
    assert s.other_target == "http://127.0.0.1:3000"
    assert "já publica" in s.problems()[0]


def test_https_certificates_disabled() -> None:
    s = parse_status({**STATUS, "CertDomains": None}, serve_to("http://127.0.0.1:8000"), 8000)
    assert not s.ready
    assert "HTTPS Certificates" in s.problems()[0]


def test_not_installed() -> None:
    assert "não encontrado" in TailscaleStatus(installed=False).problems()[0]


def test_http_conflict_is_a_warning_not_a_problem() -> None:
    s = parse_status(STATUS, serve_to("http://127.0.0.1:8000"), 8000)
    s = TailscaleStatus(**{**s.__dict__, "http_conflict": "Microsoft-IIS/10.0"})
    assert s.ready and s.problems() == []
    assert "Microsoft-IIS/10.0" in s.warnings()[0]
    assert "https://meu-pc.tail1234.ts.net" in s.warnings()[0]
