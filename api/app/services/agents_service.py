"""Detecta e conecta as integrações do PC (tela "Integrações").

A detecção é só LEITURA: procura os programas no PATH, pergunta a versão e o
estado com comandos que não mudam nada, e testa os servidores do config.toml
([agents]). Conectar = testar o endereço informado, fazer o handshake
(session_adapters) e guardá-lo no config.toml;
desconectar = apagar esse endereço.

Iniciar o servidor (OpenCode e Ollama): só com [agents] allow_start = true, que
se liga no PC; comando fixo, sempre em 127.0.0.1. Parar: só o que foi iniciado
por aqui.

- Claude Code: `claude --version` e `claude agents --json` (sessões ativas).
- OpenCode: `opencode --version`, `opencode service status` (servidor em
  segundo plano) e o servidor remoto de [agents] opencode_url no config.toml
  (o mesmo endereço usado em `opencode --server <URL>`).
- Codex: `codex --version` e o servidor de [agents] codex_url
  (`codex app-server --listen ws://127.0.0.1:4500`).
- Ollama: `ollama --version` e o servidor de [agents] ollama_url (vazio = o
  endereço padrão, http://127.0.0.1:11434).
- LangGraph: `langgraph` (CLI) no PATH e o servidor de [agents] langgraph_url.
"""

from __future__ import annotations

import http.client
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
from pathlib import Path
from typing import Any, Callable
from urllib.parse import urlsplit

import psutil

CACHE_SECONDS = 15
COMMAND_TIMEOUT = 8
PROBE_TIMEOUT = 2
_TAILNET = ipaddress.ip_network("100.64.0.0/10")
_VERSION = re.compile(r"v?(\d+\.\d+(?:\.\d+)?)")
_URL = re.compile(r"https?://[^\s\"'<>]+")
OLLAMA_DEFAULT_URL = "http://127.0.0.1:11434"
NAMES = {"opencode": "OpenCode", "codex": "Codex", "ollama": "Ollama"}  # conectam por endereço
_MAX_BODY = 4096
START_TIMEOUT = 45  # espera o servidor responder (o Ollama pode levar uns 15 s)
STARTABLE = ("opencode", "ollama")


class ConnectError(Exception):
    """Não deu para conectar: a mensagem já vem pronta para mostrar ao usuário."""


class StartError(Exception):
    """Não deu para iniciar ou parar o servidor. status = código HTTP da resposta."""

    def __init__(self, message: str, status: int = 409) -> None:
        super().__init__(message)
        self.status = status


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        return None  # um redirecionamento poderia levar para fora do PC/tailnet


# Sem proxy: o endereço é sempre do próprio PC ou da tailnet.
_opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect)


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


def spawn(args: list[str], extra_env: dict[str, str] | None = None) -> subprocess.Popen:
    """Inicia um programa FIXO em segundo plano, sem janela e sem as chaves do Paradgma."""
    from app.services.terminal_service import clean_env

    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    return subprocess.Popen(
        args, env={**clean_env(), **(extra_env or {})}, cwd=str(Path.home()), creationflags=flags,
        # Sem pipes: um servidor que herda o pipe deixaria a espera presa.
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )


def start_allowed() -> bool:
    """[agents] allow_start do config.toml, lido na hora (vale sem reiniciar)."""
    from app.core.config import ConfigError, load_settings

    try:
        return load_settings().agents.allow_start
    except ConfigError:
        return False


def server_urls() -> dict[str, str]:
    """Endereços da seção [agents] do config.toml, por integração."""
    from app.core.config import ConfigError, load_settings

    try:
        agents = load_settings().agents
    except ConfigError:
        return {}
    return {
        "opencode": agents.opencode_url, "codex": agents.codex_url,
        "ollama": agents.ollama_url, "langgraph": agents.langgraph_url,
    }


def fetch(url: str) -> tuple[int, bytes] | None:
    """GET curto (sem proxy nem redirecionamento). (status, corpo) ou None."""
    try:
        with _opener.open(url, timeout=PROBE_TIMEOUT) as r:  # noqa: S310 - URL validada antes
            return r.status, r.read(_MAX_BODY)
    except urllib.error.HTTPError as err:
        with err:
            try:
                return err.code, err.read(_MAX_BODY)
            except (OSError, http.client.HTTPException):
                return err.code, b""
    except (OSError, ValueError, http.client.HTTPException):
        return None


def probe(integration_id: str, url: str) -> bool:
    """True se quem responde no endereço é mesmo o servidor daquela integração."""
    base = re.sub(r"^ws", "http", url)  # o Codex atende HTTP na mesma porta do WebSocket
    r = fetch(base + HEALTH_PATHS[integration_id])
    if r is None:
        return False
    status, body = r
    if integration_id == "codex":
        # O /readyz do Codex responde 200 sem corpo; um site qualquer devolveria uma página.
        return status == 200 and not body
    if integration_id == "langgraph":
        return True
    try:
        data = json.loads(body)
    except ValueError:
        return False
    if not isinstance(data, dict):
        return False
    if integration_id == "ollama":
        return status == 200 and "version" in data
    # OpenCode: 401 = no ar, protegido por senha (a senha não é pedida nem guardada).
    return status == 200 or (status == 401 and "_tag" in data)


HEALTH_PATHS = {"opencode": "/api/health", "codex": "/readyz", "ollama": "/api/version", "langgraph": "/ok"}


# --- Regras ------------------------------------------------------------------

def allowed_url(url: str, schemes: tuple[str, ...] = ("http", "https")) -> bool:
    """Só servidores do próprio PC ou da tailnet (nunca a internet aberta)."""
    try:
        parts = urlsplit(url)
        parts.port  # noqa: B018 - porta inválida levanta ValueError
    except ValueError:
        return False
    host = (parts.hostname or "").lower()
    if parts.scheme not in schemes or not host or "@" in parts.netloc:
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


def schemes_of(integration_id: str) -> tuple[str, ...]:
    return ("ws", "wss") if integration_id == "codex" else ("http", "https")


def _server(integration_id: str, url: str | None) -> dict | None:
    if not url:
        return None
    url = url.strip().rstrip("/")
    if not allowed_url(url, schemes_of(integration_id)):
        return {"url": url, "online": False, "error": "Endereço não permitido: use o próprio PC ou a tailnet."}
    return {"url": url, "online": probe(integration_id, url), "error": None}


def _base(integration_id: str) -> dict[str, Any]:
    return {
        "id": integration_id, "connected": False, "installed": False, "version": None,
        "running": False, "sessions": 0, "busySessions": 0, "server": None,
        # start: "ready" | "disabled" (falta liberar no PC) | "address" (há endereço salvo) | None
        "start": None, "canStop": False,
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
                info["server"] = _server("opencode", local.group(0))
    _use_configured(info)  # o servidor do config.toml tem prioridade
    _start_state(info)
    return info


def _use_configured(info: dict) -> None:
    """Servidor guardado no config.toml: é o que conta como "conectado"."""
    server = _server(info["id"], server_urls().get(info["id"]))
    if server:
        info["server"] = server
        info["connected"] = server["error"] is None
        info["running"] = info["running"] or server["online"]


def _start_state(info: dict) -> None:
    info["canStop"] = info["running"] and _started_here(info["id"])
    if not info["installed"]:
        return
    if info["connected"]:
        info["start"] = None if info["server"]["online"] else "address"
    elif not info["running"]:
        info["start"] = "ready" if start_allowed() else "disabled"


def detect_codex() -> dict:
    info = _base("codex")
    exe = which("codex")
    if exe:
        info["installed"] = True
        info["version"] = version_of(run([exe, "--version"]))
    _use_configured(info)
    return info


def detect_ollama() -> dict:
    info = _base("ollama")
    exe = which("ollama")
    if exe:
        info["installed"] = True
        info["version"] = version_of(run([exe, "--version"]))
    _use_configured(info)
    if info["server"] is None:
        local = _server("ollama", OLLAMA_DEFAULT_URL)
        if local and local["online"]:
            info["server"], info["running"] = local, True
    _start_state(info)
    return info


def detect_langgraph() -> dict:
    info = _base("langgraph")
    exe = which("langgraph")
    if exe:
        info["installed"] = True
        info["version"] = version_of(run([exe, "--version"]))
    server = _server("langgraph", server_urls().get("langgraph"))
    if server:
        info["server"] = server
        info["running"] = server["online"]
    return info


def detect_python() -> dict:
    return _base("python")  # agentes próprios: nada para detectar


DETECTORS: dict[str, Callable[[], dict]] = {
    "claude_code": detect_claude_code,
    "codex": detect_codex,
    "opencode": detect_opencode,
    "ollama": detect_ollama,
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


# --- Conectar / desconectar --------------------------------------------------

def connect(integration_id: str, url: str) -> dict:
    """Testa o endereço e guarda em [agents] <id>_url. Devolve o estado atualizado."""
    name = NAMES[integration_id]
    schemes = schemes_of(integration_id)
    url = url.strip().rstrip("/")
    if not allowed_url(url, schemes):
        raise ConnectError(f"Endereço inválido: use {schemes[0]}:// com o próprio PC (127.0.0.1) ou a tailnet.")
    parts = urlsplit(url)
    if parts.path or parts.query or parts.fragment:
        raise ConnectError("Informe só o endereço e a porta, sem caminho.")
    if not probe(integration_id, url):
        raise ConnectError(f"O {name} não respondeu em {url}. Confira se o servidor está aberto e a porta.")
    handshake(integration_id, url)
    return _save(integration_id, url)


def handshake(integration_id: str, url: str) -> None:
    """Porta aberta não basta: o programa precisa se apresentar no protocolo dele."""
    from app.services import session_adapters

    try:
        session_adapters.handshake(integration_id, url)
    except session_adapters.Locked:
        pass  # é mesmo o OpenCode, com senha: conecta, e o banner explica o que falta
    except session_adapters.HandshakeError as err:
        raise ConnectError(str(err)) from None


def disconnect(integration_id: str) -> dict:
    return _save(integration_id, "")


def _save(integration_id: str, url: str) -> dict:
    from app.desktop import config_edit

    try:
        config_edit.set_option(f"agents.{integration_id}_url", url)
    except (config_edit.ConfigEditError, OSError) as err:
        raise ConnectError(f"Não foi possível gravar o config.toml: {err}") from None
    clear_cache()
    return DETECTORS[integration_id]()


# --- Iniciar / parar o servidor ----------------------------------------------

_start_lock = threading.Lock()
_ollama: subprocess.Popen | None = None  # processo iniciado por aqui
_opencode_url: str | None = None  # serviço iniciado por aqui


def _service_url(exe: str) -> str | None:
    m = _URL.search(run([exe, "service", "status"]) or "")
    return m.group(0).rstrip("/") if m else None


def _started_here(integration_id: str) -> bool:
    if integration_id == "ollama":
        return _ollama is not None and _ollama.poll() is None
    if integration_id == "opencode" and _opencode_url:
        exe = which("opencode")
        return bool(exe) and _service_url(exe) == _opencode_url
    return False


def _is_loopback(host: str | None) -> bool:
    if host == "localhost":
        return True
    try:
        return ipaddress.ip_address(host or "").is_loopback
    except ValueError:
        return False


def start(integration_id: str) -> dict:
    """Inicia o servidor com um comando fixo e espera ele responder."""
    name = NAMES[integration_id]
    if not start_allowed():
        raise StartError("Iniciar servidores pelo celular está desligado. Ligue no painel do PC, em Configuração.", 403)
    if not _start_lock.acquire(blocking=False):
        raise StartError("Já há um servidor sendo iniciado ou parado. Aguarde.")
    try:
        info = DETECTORS[integration_id]()
        if not info["installed"]:
            raise StartError(f"O {name} não foi encontrado no PC.")
        if info["start"] == "address":
            raise StartError("Há um endereço salvo. Desconecte antes de iniciar o servidor por aqui.")
        if info["start"] != "ready":
            raise StartError(f"O servidor do {name} já está aberto.")
        try:
            _start_ollama() if integration_id == "ollama" else _start_opencode()
        except (OSError, subprocess.SubprocessError):
            raise StartError(f"Não foi possível iniciar o {name}.") from None
        clear_cache()
        return DETECTORS[integration_id]()
    finally:
        _start_lock.release()


def _start_ollama() -> None:
    global _ollama
    # OLLAMA_HOST fixo: nunca escuta na rede, mesmo que a variável do usuário diga outra coisa.
    proc = spawn([which("ollama") or "ollama", "serve"], {"OLLAMA_HOST": urlsplit(OLLAMA_DEFAULT_URL).netloc})
    deadline = time.monotonic() + START_TIMEOUT
    while time.monotonic() < deadline and proc.poll() is None:
        if probe("ollama", OLLAMA_DEFAULT_URL):
            _ollama = proc
            return
        time.sleep(0.3)
    _kill_tree(proc)
    raise StartError("O Ollama não respondeu depois de iniciar. Confira no PC.")


def _start_opencode() -> None:
    global _opencode_url
    exe = which("opencode") or "opencode"
    try:
        config = json.loads(run([exe, "service", "get"]) or "")
    except ValueError:
        config = None
    if not isinstance(config, dict):
        raise StartError("Não foi possível ler a configuração do serviço do OpenCode.")
    if "hostname" in config and not _is_loopback(str(config["hostname"])):
        raise StartError("O serviço do OpenCode está configurado para escutar na rede. Mude o hostname para 127.0.0.1 no PC.")
    proc = spawn([exe, "service", "start"])
    try:
        proc.wait(START_TIMEOUT)
    except subprocess.TimeoutExpired:
        _kill_tree(proc)
        raise StartError("O OpenCode demorou demais para iniciar. Confira no PC.") from None
    url = _service_url(exe)
    if url and not _is_loopback(urlsplit(url).hostname):
        run([exe, "service", "stop"])
        raise StartError("O OpenCode abriu fora do próprio PC e foi parado.")
    if not url or not probe("opencode", url):
        raise StartError("O OpenCode não respondeu depois de iniciar. Confira no PC.")
    _opencode_url = url


def stop(integration_id: str) -> dict:
    """Para o servidor, só se foi iniciado por aqui."""
    global _ollama, _opencode_url
    name = NAMES[integration_id]
    if not _start_lock.acquire(blocking=False):
        raise StartError("Já há um servidor sendo iniciado ou parado. Aguarde.")
    try:
        if not _started_here(integration_id):
            raise StartError(f"O servidor do {name} não foi iniciado pelo Paradgma. Pare no próprio PC.")
        if integration_id == "ollama":
            _kill_tree(_ollama)
            _ollama = None
        else:
            if run([which("opencode") or "opencode", "service", "stop"]) is None:
                raise StartError("Não foi possível parar o OpenCode.")
            _opencode_url = None
        clear_cache()
        return DETECTORS[integration_id]()
    finally:
        _start_lock.release()


def _kill_tree(proc: subprocess.Popen) -> None:
    """Encerra o processo e os filhos (o Ollama abre um processo por modelo)."""
    if proc.poll() is not None:
        return
    try:
        parent = psutil.Process(proc.pid)
        procs = [*parent.children(recursive=True), parent]
    except psutil.Error:
        return
    for p in procs:
        try:
            p.kill()
        except psutil.Error:
            pass
    psutil.wait_procs(procs, timeout=5)
