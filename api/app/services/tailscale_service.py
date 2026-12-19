"""Integração com o `tailscale serve` (acesso remoto com HTTPS, só dentro da tailnet).

O servidor escuta em 127.0.0.1; o Tailscale recebe as conexões HTTPS da tailnet
e as repassa para ele. Nenhuma porta é aberta no roteador nem no firewall.

Só executa o binário `tailscale` com argumentos fixos (sem shell).
"""

from __future__ import annotations

import json
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

_WINDOWS_DEFAULT = Path(r"C:\Program Files\Tailscale\tailscale.exe")
_TIMEOUT = 15


class TailscaleError(Exception):
    pass


@dataclass(frozen=True)
class TailscaleStatus:
    installed: bool
    running: bool = False
    dns_name: str | None = None
    https_enabled: bool = False
    serving: bool = False
    # Outro destino já publicado na porta 443 (não é o ParadgmaControll).
    other_target: str | None = None

    @property
    def url(self) -> str | None:
        return f"https://{self.dns_name}" if self.dns_name else None

    @property
    def ready(self) -> bool:
        return self.running and self.https_enabled and self.serving

    def problems(self) -> list[str]:
        """O que falta, em ordem, com a instrução para resolver."""
        if not self.installed:
            return ["Tailscale não encontrado. Instale em https://tailscale.com/download e faça login."]
        if not self.running:
            return ["Tailscale não está conectado. Abra o Tailscale e faça login."]
        out = []
        if not self.https_enabled:
            out.append(
                "Certificados HTTPS desativados na tailnet. No painel do Tailscale "
                "(https://login.tailscale.com/admin/dns), ative MagicDNS e HTTPS Certificates."
            )
        if self.other_target:
            out.append(f"A porta 443 do Tailscale já publica {self.other_target}. Remova com: tailscale serve --https=443 off")
        elif not self.serving:
            out.append("O ParadgmaControll ainda não está publicado na tailnet. Rode: uv run python -m app tailscale up")
        return out


def find_tailscale() -> str | None:
    found = shutil.which("tailscale")
    if found:
        return found
    return str(_WINDOWS_DEFAULT) if _WINDOWS_DEFAULT.is_file() else None


def _run(args: list[str]) -> str:
    exe = find_tailscale()
    if not exe:
        raise TailscaleError("Tailscale não encontrado.")
    try:
        done = subprocess.run([exe, *args], capture_output=True, text=True, timeout=_TIMEOUT, check=False)
    except subprocess.TimeoutExpired:
        raise TailscaleError(f"tailscale {args[0]} demorou demais para responder.") from None
    if done.returncode != 0:
        raise TailscaleError((done.stderr or done.stdout).strip() or f"tailscale {args[0]} falhou.")
    return done.stdout


def _target(port: int) -> str:
    return f"http://127.0.0.1:{port}"


def _proxies_on_443(serve: dict[str, Any]) -> list[str]:
    """Destinos publicados na porta HTTPS 443 (rota "/")."""
    targets = []
    for host_port, web in (serve.get("Web") or {}).items():
        if not str(host_port).endswith(":443"):
            continue
        root = (web.get("Handlers") or {}).get("/") or {}
        if root.get("Proxy"):
            targets.append(str(root["Proxy"]).rstrip("/"))
    return targets


def _is_ours(target: str, port: int) -> bool:
    return target in {_target(port), f"http://localhost:{port}", f"http://[::1]:{port}"}


def parse_status(status: dict[str, Any], serve: dict[str, Any], port: int) -> TailscaleStatus:
    running = status.get("BackendState") == "Running"
    dns = ((status.get("Self") or {}).get("DNSName") or "").rstrip(".") or None
    targets = _proxies_on_443(serve)
    ours = any(_is_ours(t, port) for t in targets)
    other = next((t for t in targets if not _is_ours(t, port)), None)
    return TailscaleStatus(
        installed=True,
        running=running,
        dns_name=dns,
        https_enabled=bool(status.get("CertDomains")),
        serving=ours,
        other_target=None if ours else other,
    )


def get_status(port: int) -> TailscaleStatus:
    if not find_tailscale():
        return TailscaleStatus(installed=False)
    try:
        status = json.loads(_run(["status", "--json"]) or "{}")
    except (TailscaleError, json.JSONDecodeError):
        return TailscaleStatus(installed=True)
    try:
        serve = json.loads(_run(["serve", "status", "--json"]) or "{}")
    except (TailscaleError, json.JSONDecodeError):
        serve = {}
    return parse_status(status, serve, port)


def enable_serve(port: int) -> TailscaleStatus:
    """Publica 127.0.0.1:<port> em https://<pc>.<tailnet>.ts.net (persiste entre reinícios)."""
    current = get_status(port)
    if current.other_target:
        raise TailscaleError(
            f"A porta 443 do Tailscale já publica {current.other_target}. "
            "Para não sobrescrever, remova antes com: tailscale serve --https=443 off"
        )
    if not current.running:
        raise TailscaleError("Tailscale não está conectado.")
    if not current.https_enabled:
        # Sem isso o `tailscale serve` fica esperando uma resposta interativa.
        raise TailscaleError(
            "Certificados HTTPS desativados na tailnet. Ative MagicDNS e HTTPS Certificates em "
            "https://login.tailscale.com/admin/dns e rode de novo."
        )
    _run(["serve", "--bg", "--yes", _target(port)])
    return get_status(port)


def disable_serve(port: int) -> TailscaleStatus:
    """Para de publicar o ParadgmaControll (só se for ele que estiver na porta 443)."""
    if get_status(port).serving:
        _run(["serve", "--https=443", "off"])
    return get_status(port)
