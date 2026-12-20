"""Detecta automaticamente os ambientes de agentes no PC (tela "Agentes").

Só LEITURA: procura os programas no PATH, pergunta a versão e o estado com
comandos que não mudam nada, e testa os servidores do config.toml ([agents]).
Nunca inicia, para ou configura nada (conectar continua sendo da v0.4).

- Claude Code: `claude --version` e `claude agents --json` (sessões ativas).
- OpenCode: `opencode --version`, `opencode service status` (servidor em
  segundo plano) e o servidor remoto de [agents] opencode_url no config.toml
  (o mesmo endereço usado em `opencode --server <URL>`).
- LangGraph: `langgraph` (CLI) no PATH e o servidor de [agents] langgraph_url.
"""

from __future__ import annotations

import ipaddress
import json
import re
import shutil
import subprocess
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Callable
from urllib.parse import urlsplit

CACHE_SECONDS = 15
COMMAND_TIMEOUT = 8
PROBE_TIMEOUT = 2
_TAILNET = ipaddress.ip_network("100.64.0.0/10")
_VERSION = re.compile(r"v?(\d+\.\d+(?:\.\d+)?)")
_URL = re.compile(r"https?://[^\s\"'<>]+")


# --- Pontos de troca nos testes ----------------------------------------------

def which(name: str) -> str | None:
    return shutil.which(name)


def run(args: list[str]) -> str | None:
    """Roda um comando FIXO (sem shell, sem entrada do usuário). Saída ou None."""
    try:
        r = subprocess.run(
            args, capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=COMMAND_TIMEOUT, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout if r.returncode == 0 else None


def server_urls() -> tuple[str, str]:
    """[agents] opencode_url e langgraph_url do config.toml."""
    from app.core.config import ConfigError, load_settings

    try:
        agents = load_settings().agents
    except ConfigError:
        return "", ""
    return agents.opencode_url, agents.langgraph_url


def probe(url: str) -> bool:
    """True se há um servidor HTTP respondendo (qualquer status conta)."""
    try:
        with urllib.request.urlopen(url, timeout=PROBE_TIMEOUT):  # noqa: S310 - URL validada antes
            return True
    except urllib.error.HTTPError:
        return True
    except (OSError, ValueError):
        return False


# --- Regras ------------------------------------------------------------------

def allowed_url(url: str) -> bool:
    """Só servidores do próprio PC ou da tailnet (nunca a internet aberta)."""
    try:
        parts = urlsplit(url)
    except ValueError:
        return False
    host = (parts.hostname or "").lower()
    if parts.scheme not in ("http", "https") or not host:
        return False
    if host == "localhost" or host.endswith(".ts.net"):
        return True
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return False
    return ip.is_loopback or ip in _TAILNET


def version_of(output: str | None) -> str | None:
    m = _VERSION.search(output or "")
    return m.group(1) if m else None


def _server(url: str | None, health_path: str = "") -> dict | None:
    if not url:
        return None
    url = url.strip().rstrip("/")
    if not allowed_url(url):
        return {"url": url, "online": False, "error": "Endereço não permitido: use o próprio PC ou a tailnet."}
    return {"url": url, "online": probe(url + health_path), "error": None}


def _base(integration_id: str) -> dict[str, Any]:
    return {
        "id": integration_id, "connected": False, "installed": False, "version": None,
        "running": False, "sessions": 0, "busySessions": 0, "server": None,
    }


def detect_claude_code() -> dict:
    info = _base("claude_code")
    exe = which("claude")
    if not exe:
        return info
    info["installed"] = True
    info["version"] = version_of(run([exe, "--version"]))
    try:
        sessions = json.loads(run([exe, "agents", "--json"]) or "[]")
    except ValueError:
        sessions = []
    if isinstance(sessions, list):
        # Só a contagem: nomes e pastas das sessões não saem do PC.
        info["sessions"] = len(sessions)
        info["busySessions"] = sum(1 for s in sessions if isinstance(s, dict) and s.get("status") == "busy")
        info["running"] = info["sessions"] > 0
    return info


def detect_opencode() -> dict:
    info = _base("opencode")
    exe = which("opencode")
    if exe:
        info["installed"] = True
        info["version"] = version_of(run([exe, "--version"]))
        status = (run([exe, "service", "status"]) or "").strip()
        if status and not status.lower().startswith(("stopped", "not running", "inactive")):
            info["running"] = True
            local = _URL.search(status)
            if local and allowed_url(local.group(0)):
                info["server"] = _server(local.group(0))
    remote = _server(server_urls()[0])
    if remote:
        info["server"] = remote  # o servidor do config.toml tem prioridade
    return info


def detect_langgraph() -> dict:
    info = _base("langgraph")
    exe = which("langgraph")
    if exe:
        info["installed"] = True
        info["version"] = version_of(run([exe, "--version"]))
    server = _server(server_urls()[1], "/ok")
    if server:
        info["server"] = server
        info["running"] = server["online"]
    return info


def detect_python() -> dict:
    return _base("python")  # agentes próprios: nada para detectar


DETECTORS: dict[str, Callable[[], dict]] = {
    "claude_code": detect_claude_code,
    "opencode": detect_opencode,
    "langgraph": detect_langgraph,
    "python": detect_python,
}


def _safe(detector: Callable[[], dict], integration_id: str) -> dict:
    try:
        return detector()
    except Exception:  # noqa: BLE001 - uma falha não derruba a lista toda
        return _base(integration_id)


class _Cache:
    def __init__(self) -> None:
        self.at = 0.0
        self.items: list[dict] = []
        self.lock = threading.Lock()


_cache = _Cache()


def detect_all(refresh: bool = False) -> list[dict]:
    with _cache.lock:
        if not refresh and _cache.items and time.monotonic() - _cache.at < CACHE_SECONDS:
            return _cache.items
        with ThreadPoolExecutor(max_workers=len(DETECTORS)) as pool:
            futures = [pool.submit(_safe, fn, key) for key, fn in DETECTORS.items()]
            _cache.items = [f.result() for f in futures]
        _cache.at = time.monotonic()
        return _cache.items


def clear_cache() -> None:
    with _cache.lock:
        _cache.items = []
        _cache.at = 0.0
