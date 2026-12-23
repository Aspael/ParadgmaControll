"""Integração com o `tailscale serve` (acesso remoto com HTTPS, só dentro da tailnet).

O servidor escuta em 127.0.0.1; o Tailscale recebe as conexões HTTPS da tailnet
e as repassa para ele. Nenhuma porta é aberta no roteador nem no firewall.

Só executa o binário `tailscale` com argumentos fixos (sem shell).
"""

from __future__ import annotations

import json
import shutil
import subprocess
import urllib.error
import urllib.request
from dataclasses import dataclass, replace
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
    # Outro destino já publicado na porta 443 (não é o Paradgma).
    other_target: str | None = None
    # Outro servidor que responde em http:// (porta 80) no lugar do Paradgma, ex. IIS.
    http_conflict: str | None = None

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
            out.append("O Paradgma ainda não está publicado na tailnet. Rode: paradgma tailscale up")
        return out

    def warnings(self) -> list[str]:
        """Não impedem o acesso por https://, mas confundem quem abre por http://."""
        if not self.http_conflict or not self.dns_name:
            return []
        return [
            f"http://{self.dns_name} abre outro servidor deste PC ({self.http_conflict}), não o Paradgma: "
            f"use sempre {self.url}. Para http:// também funcionar, desative o servidor que ocupa a "
            "porta 80 (IIS: Stop-Service W3SVC; Set-Service W3SVC -StartupType Disabled, como administrador) "
            "e rode paradgma tailscale up."
        ]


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
        # Sem a flag, o Paradgma.exe (sem console) abriria uma janela do cmd a cada consulta.
        done = subprocess.run(
            [exe, *args], capture_output=True, text=True, timeout=_TIMEOUT, check=False,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except subprocess.TimeoutExpired:
        raise TailscaleError(f"tailscale {args[0]} demorou demais para responder.") from None
    if done.returncode != 0:
        raise TailscaleError((done.stderr or done.stdout).strip() or f"tailscale {args[0]} falhou.")
    return done.stdout


def _target(port: int) -> str:
    return f"http://127.0.0.1:{port}"


def _proxies_on(serve: dict[str, Any], tcp_port: int = 443) -> list[str]:
    """Destinos publicados na porta 443 (ou outra) do Tailscale (rota "/")."""
    targets = []
    for host_port, web in (serve.get("Web") or {}).items():
        if not str(host_port).endswith(f":{tcp_port}"):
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
    targets = _proxies_on(serve)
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


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        return None


def probe_http(dns_name: str) -> str | None:
    """Quem responde em http://<pc>.ts.net (porta 80), se não for o Paradgma.

    O Paradgma ali redireciona para https:// (ver app.main.https_redirect_url).
    Se nada responde, tudo bem: o navegador só mostra erro. Se outro servidor
    responde (ex.: o IIS do Windows, que ocupa a porta 80 de todas as redes),
    devolve o nome dele.
    """
    opener = urllib.request.build_opener(_NoRedirect)
    try:
        with opener.open(f"http://{dns_name}/api/health", timeout=3) as r:  # noqa: S310
            headers, body = r.headers, r.read(2048)
    except urllib.error.HTTPError as err:
        headers, body = err.headers, b""
        location = err.headers.get("Location", "")
        if err.code in (301, 302, 307, 308) and location.startswith(f"https://{dns_name}"):
            return None
    except (OSError, ValueError):
        return None
    if b'"status"' in body and b'"version"' in body:
        return None
    return headers.get("Server") or "outro servidor"


_self_dns_name: str | None = None


def self_dns_name() -> str | None:
    """Nome completo deste PC na tailnet (meu-pc.tailXXXX.ts.net), guardado após a 1ª leitura."""
    global _self_dns_name
    if _self_dns_name is None and find_tailscale():
        try:
            status = json.loads(_run(["status", "--json"]) or "{}")
        except (TailscaleError, json.JSONDecodeError):
            return None
        _self_dns_name = ((status.get("Self") or {}).get("DNSName") or "").rstrip(".") or None
    return _self_dns_name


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
    parsed = parse_status(status, serve, port)
    if parsed.running and parsed.dns_name:
        conflict = probe_http(parsed.dns_name)
        if conflict:
            parsed = replace(parsed, http_conflict=conflict)
    return parsed


def _serve_http(serve: dict[str, Any], port: int) -> bool:
    """A porta 80 do Tailscale está livre ou já é do Paradgma?"""
    return all(_is_ours(t, port) for t in _proxies_on(serve, 80))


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
    # http:// também chega ao Paradgma, que redireciona para https://. Se a porta 80
    # do Tailscale já publica outra coisa, não mexe.
    try:
        serve = json.loads(_run(["serve", "status", "--json"]) or "{}")
        if _serve_http(serve, port):
            _run(["serve", "--bg", "--yes", "--http=80", _target(port)])
    except (TailscaleError, json.JSONDecodeError):
        pass
    return get_status(port)


def disable_serve(port: int) -> TailscaleStatus:
    """Para de publicar o Paradgma (só se for ele que estiver na porta 443)."""
    if get_status(port).serving:
        _run(["serve", "--https=443", "off"])
        try:
            serve = json.loads(_run(["serve", "status", "--json"]) or "{}")
            if _proxies_on(serve, 80) and _serve_http(serve, port):
                _run(["serve", "--http=80", "off"])
        except (TailscaleError, json.JSONDecodeError):
            pass
    return get_status(port)
