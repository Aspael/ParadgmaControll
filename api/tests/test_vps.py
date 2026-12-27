"""Alternativa ao Tailscale: modo de rede "vps" e avisos pelo ntfy."""

import asyncio
import json
import ssl
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.core.config import ConfigError, NetworkConfig, get_settings, load_settings
from app.desktop.panel import PanelApi
from app.main import create_app
from app.services import auth_service, ntfy_service, vps_service
from tests.conftest import ORIGIN
from tests.test_desktop import FakeServer

URL = "https://paradgma.exemplo.com"
VPS = f'[network]\nmode = "vps"\npublic_url = "{URL}"\n'
send = ntfy_service.send


def test_config(isolated: Path) -> None:
    isolated.write_text(VPS, encoding="utf-8")
    net = load_settings().network
    assert (net.host, net.vpn_ip, net.vpn_gateway) == ("127.0.0.1", "10.13.13.2", "10.13.13.1")
    assert "-LocalAddress 10.13.13.2 -LocalPort 8000 -RemoteAddress 10.13.13.1" in vps_service.firewall_command(net)


@pytest.mark.parametrize("text", [
    '[network]\nmode = "vps"', VPS.replace("https", "http"), VPS + 'host = "0.0.0.0"', VPS + 'vpn_ip = "0.0.0.0"', VPS + 'vpn_ip = "8.8.8.8"',
    VPS + 'vpn_gateway = "x"', '[ntfy]\nurl = "http://ntfy.exemplo.com/a"', '[ntfy]\nurl = "https://ntfy.exemplo.com"',
    '[ntfy]\nurl = "https://ntfy.exemplo.com/a/b"', '[ntfy]\nurl = "https://eu:senha@ntfy.exemplo.com/a"', '[ntfy]\ntoken = "x"',
])
def test_config_is_checked(isolated: Path, text: str) -> None:
    isolated.write_text(text, encoding="utf-8")
    with pytest.raises(ConfigError):
        load_settings()


def test_only_the_vps_address_is_accepted(isolated: Path) -> None:
    isolated.write_text(VPS, encoding="utf-8")
    get_settings.cache_clear()
    client = TestClient(create_app(), base_url=URL)
    assert client.get("/api/health").status_code == 200
    assert client.get("/api/health", headers={"Host": "meu-pc.tailXXXX.ts.net"}).status_code == 400
    code, _ = auth_service.create_pairing_code(5)
    r = client.post("/api/pair", json={"code": code}, headers={"Origin": URL})
    assert r.status_code == 204 and "secure" in r.headers["set-cookie"].lower()


def network(**values: Any) -> NetworkConfig:
    return NetworkConfig.model_construct(**{"mode": "vps", "port": 0, "public_url": URL, "vpn_ip": "127.0.0.2", "vpn_gateway": "127.0.0.1", **values})


def test_relay(monkeypatch: pytest.MonkeyPatch) -> None:
    up = [False]
    monkeypatch.setattr(vps_service, "vpn_up", lambda ip: up[0])
    monkeypatch.setattr(vps_service, "CHECK_SECONDS", 0.05)

    async def echo(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        while data := await reader.read(100):
            writer.write(data.upper())
        writer.close()

    async def ask(port: int) -> bytes:
        reader, writer = await asyncio.open_connection("127.0.0.2", port, local_addr=("127.0.0.1", 0))
        try:
            writer.write(b"oi")
            return await asyncio.wait_for(reader.read(100), 5)
        except ConnectionError:
            return b""
        finally:
            writer.close()

    async def scenario() -> None:
        app = await asyncio.start_server(echo, "127.0.0.1", 0)
        port = app.sockets[0].getsockname()[1]
        relay, stranger = vps_service.Relay(network(port=port)), vps_service.Relay(network(port=port, vpn_ip="127.0.0.3", vpn_gateway="10.13.13.1"))
        relay.start()
        await asyncio.sleep(0.2)
        with pytest.raises(OSError):
            await ask(port)  # o WireGuard ainda não ligou
        up[0] = True
        await asyncio.sleep(0.2)
        assert await ask(port) == b"OI"
        up[0] = False
        await asyncio.sleep(0.2)
        with pytest.raises(OSError):
            await ask(port)
        up[0] = True
        await relay.stop()

        stranger.start()
        await asyncio.sleep(0.2)
        reader, writer = await asyncio.open_connection("127.0.0.3", port, local_addr=("127.0.0.1", 0))
        with pytest.raises((ConnectionError, asyncio.IncompleteReadError)):  # não é a VPS: fecha sem responder
            writer.write(b"oi")
            await asyncio.wait_for(reader.readexactly(2), 5)
        writer.close()
        await stranger.stop()
        app.close()

    asyncio.run(scenario())


@pytest.mark.parametrize(("answer", "expected"), [
    ((200, b'{"status":"ok"}'), None), ((502, b""), "New-NetFirewallRule"), ((200, b"<html>"), "Caddyfile"),
    (TimeoutError(), "51820/udp"), (ssl.SSLError(), "certificado"),
])
def test_status(monkeypatch: pytest.MonkeyPatch, answer: Any, expected: str | None) -> None:
    def ask(_: NetworkConfig) -> Any:
        if isinstance(answer, Exception):
            raise answer
        return answer

    monkeypatch.setattr(vps_service, "vpn_up", lambda ip: True)
    monkeypatch.setattr(vps_service, "_ask", ask)
    status = vps_service.get_status(network(port=8000))
    assert status.ready == (expected is None) and (expected or "") in (status.problem or "")


def test_panel_only_shows_the_address_when_it_works(isolated: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    isolated.write_text(VPS, encoding="utf-8")
    api = PanelApi(FakeServer())  # type: ignore[arg-type]
    monkeypatch.setattr(vps_service, "vpn_up", lambda ip: False)
    info = api.tailscale()
    assert (info["mode"], info["ready"]) == ("vps", False) and "WireGuard" in info["problems"][0]
    assert api.pair()["link"] is None
    monkeypatch.setattr(vps_service, "vpn_up", lambda ip: True)
    monkeypatch.setattr(vps_service, "_ask", lambda net: (200, b'{"status":"ok"}'))
    assert api.pair()["link"].startswith(f"{URL}/pair/#")


def test_ntfy(isolated: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(ntfy_service.NtfyError, match="desligados"):
        send("a", "b")
    seen: list[Any] = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_: Any) -> None: ...

        def do_POST(self) -> None:
            seen.append((self.path, self.headers.get("Authorization"), json.loads(self.rfile.read(int(self.headers["Content-Length"])))))
            self.send_response(403 if len(seen) > 1 else 200)
            self.send_header("Content-Length", "0")
            self.end_headers()

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    isolated.write_text(VPS + '[ntfy]\nurl = "https://ntfy.exemplo.com/paradgma"\n', encoding="utf-8")
    settings = load_settings()
    settings.ntfy.url = f"http://127.0.0.1:{server.server_port}/paradgma"  # sem TLS, só no teste
    monkeypatch.setattr(ntfy_service, "load_settings", lambda: settings)
    monkeypatch.setenv("PARADGMA_NTFY_TOKEN", "tk_x")
    try:
        send("Título ã", "texto")
        assert seen == [("/", "Bearer tk_x", {"topic": "paradgma", "title": "Título ã", "message": "texto", "click": URL})]
        with pytest.raises(ntfy_service.NtfyError, match="PARADGMA_NTFY_TOKEN"):
            send("a", "b")
    finally:
        server.shutdown()
        server.server_close()


def test_pairing_a_device_sends_a_notice(monkeypatch: pytest.MonkeyPatch, client: TestClient) -> None:
    sent: list[str] = []
    monkeypatch.setattr(ntfy_service, "notify", lambda title, message: sent.append(title))
    code, _ = auth_service.create_pairing_code(5)
    assert client.post("/api/pair", json={"code": "ERRADO12"}, headers=ORIGIN).status_code == 400 and not sent
    assert client.post("/api/pair", json={"code": code}, headers=ORIGIN).status_code == 204 and sent == ["Aparelho novo no Paradgma"]
