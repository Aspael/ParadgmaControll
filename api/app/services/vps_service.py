"""Acesso pelo celular por uma VPS própria: a alternativa ao Tailscale (docs/pt/vps.md).

    celular ──WireGuard──► VPS (Caddy, HTTPS) ──WireGuard──► PC

O servidor continua escutando só em 127.0.0.1. No modo "vps", a Relay escuta também no
IP que o PC tem na VPN e repassa para ele, e só atende o IP da VPS na VPN. É o mesmo
papel do `tailscale serve`. O WireGuard pode ligar depois do Paradgma: ela espera o IP.
"""

from __future__ import annotations

import asyncio
import contextlib
import http.client
import json
import socket
import ssl
from dataclasses import dataclass

import psutil

from app.core.config import NetworkConfig

CHECK_SECONDS = 5
TIMEOUT = 5


def vpn_up(ip: str) -> bool:
    """O WireGuard do PC está ligado? (o PC tem o IP da VPN)"""
    return any(a.address == ip for addrs in psutil.net_if_addrs().values() for a in addrs)


# --- Ponte VPN → 127.0.0.1 ---------------------------------------------------------

async def _copy(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
    while data := await reader.read(65536):
        writer.write(data)
        await writer.drain()


class Relay:
    def __init__(self, net: NetworkConfig) -> None:
        self.net = net
        self._server: asyncio.Server | None = None
        self._task: asyncio.Task[None] | None = None
        self._open: set[asyncio.Task[None]] = set()

    def start(self) -> None:
        self._task = asyncio.create_task(self._watch())

    async def _watch(self) -> None:
        while True:
            up = vpn_up(self.net.vpn_ip)
            if self._server and not up:
                self._server.close()
                self._server = None
            elif up and not self._server:
                with contextlib.suppress(OSError):  # o IP pode sumir no meio, ou a porta estar ocupada
                    self._server = await asyncio.start_server(self._accept, self.net.vpn_ip, self.net.port)
            await asyncio.sleep(CHECK_SECONDS)

    async def _accept(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        task = asyncio.current_task()
        assert task
        self._open.add(task)
        inside = None
        try:
            if writer.get_extra_info("peername")[0] != self.net.vpn_gateway:
                return
            server_reader, inside = await asyncio.open_connection("127.0.0.1", self.net.port)
            # Quando um lado fecha, o outro também: o Caddy não usa conexão meio aberta.
            pumps = [asyncio.create_task(_copy(reader, inside)), asyncio.create_task(_copy(server_reader, writer))]
            try:
                await asyncio.wait(pumps, return_when=asyncio.FIRST_COMPLETED)
            finally:
                for pump in pumps:
                    pump.cancel()
                await asyncio.gather(*pumps, return_exceptions=True)
        except OSError:
            pass
        finally:
            self._open.discard(task)
            for w in (inside, writer):
                if w:
                    w.close()

    async def stop(self) -> None:
        tasks = [t for t in (self._task, *self._open) if t]
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        if self._server:
            self._server.close()


# --- Diagnóstico ---------------------------------------------------------------------

@dataclass(frozen=True)
class VpsStatus:
    url: str
    problem: str | None = None

    @property
    def ready(self) -> bool:
        return self.problem is None


def firewall_command(net: NetworkConfig) -> str:
    return (f'New-NetFirewallRule -DisplayName "Paradgma (VPS)" -Direction Inbound -Action Allow -Protocol TCP '
            f"-LocalAddress {net.vpn_ip} -LocalPort {net.port} -RemoteAddress {net.vpn_gateway}")


def _ask(net: NetworkConfig) -> tuple[int, bytes]:
    """Faz o mesmo caminho do celular: pela VPN até o Caddy, com HTTPS, e de volta ao PC."""
    host = net.public_host or ""
    raw = socket.create_connection((net.vpn_gateway, 443), TIMEOUT)
    conn = http.client.HTTPConnection(host, timeout=TIMEOUT)
    try:
        raw.settimeout(TIMEOUT + 5)  # o Caddy espera o PC por 5 s antes de desistir
        conn.sock = ssl.create_default_context().wrap_socket(raw, server_hostname=host)
        conn.request("GET", "/api/health")
        r = conn.getresponse()
        return r.status, r.read(10_000)
    finally:
        conn.close()
        raw.close()


def get_status(net: NetworkConfig) -> VpsStatus:
    """Um problema por vez, na ordem em que se resolve."""
    def bad(text: str) -> VpsStatus:
        return VpsStatus(net.public_url, text)

    if not vpn_up(net.vpn_ip):
        return bad(f"O WireGuard está desligado neste PC (falta o IP {net.vpn_ip}). Abra o WireGuard e ative o túnel.")
    try:
        code, body = _ask(net)
    except ssl.SSLError:
        return bad(f"A VPS respondeu, mas sem um certificado válido para {net.public_host}. Confira na VPS o PARADGMA_DOMAIN, "
                   "o registro DNS do tipo A e as portas 80 e 443.")
    except (OSError, http.client.HTTPException):
        return bad("A VPS não respondeu pela VPN. Confira se os contêineres estão rodando e se a porta 51820/udp está aberta nela.")
    if code in (502, 503, 504):
        return bad("A VPS está certa, mas não alcança o Paradgma neste PC. Veja se o servidor está rodando. Se estiver, libere no "
                   f"firewall: abra o PowerShell como administrador e rode: {firewall_command(net)}")
    try:
        ok = code == 200 and json.loads(body).get("status") == "ok"
    except (ValueError, AttributeError):
        ok = False
    return VpsStatus(net.public_url) if ok else bad(f"A VPS respondeu com erro {code}. Confira o Caddyfile.")
