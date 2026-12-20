"""Servidor do Paradgma rodando por trás do painel.

Usa o mesmo supervisor do `paradgma start` (reinicia se cair ou travar), numa
thread. Se já houver um Paradgma respondendo na porta (ex.: `paradgma start`
num terminal), não inicia outro: mostra "iniciado fora do painel".
"""

from __future__ import annotations

import subprocess
import threading
from collections import deque
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import IO, Literal

from app.core.config import data_dir
from app.procs import self_command
from app.supervisor import Policy, Supervisor, healthy

State = Literal["stopped", "starting", "running", "external"]

MAX_LOG_BYTES = 5 * 1024 * 1024


def listening(port: int) -> bool:
    """Alguém escuta na porta? Instantâneo (no Windows, tentar conectar numa porta
    fechada demora ~2 s até a recusa)."""
    import psutil

    try:
        return any(
            c.laddr and c.laddr.port == port and c.status == psutil.CONN_LISTEN
            for c in psutil.net_connections(kind="tcp")
        )
    except (psutil.Error, OSError):
        return True  # sem permissão para listar: deixa o health check decidir


def _open_log(path: Path) -> IO[bytes]:
    """Log do servidor (stdout/stderr do processo filho). Recomeça se passar de 5 MB."""
    path.parent.mkdir(parents=True, exist_ok=True)
    mode = "wb" if path.is_file() and path.stat().st_size > MAX_LOG_BYTES else "ab"
    return path.open(mode)


class ServerController:
    def __init__(
        self,
        port: Callable[[], int],
        *,
        probe: Callable[[str, float], bool] = healthy,
        is_listening: Callable[[int], bool] = listening,
    ) -> None:
        self._port = port
        self._probe = probe
        self._is_listening = is_listening
        self._lock = threading.Lock()
        self._sup: Supervisor | None = None
        self._thread: threading.Thread | None = None
        self.messages: deque[str] = deque(maxlen=20)

    @property
    def logs_dir(self) -> Path:
        return data_dir() / "logs"

    def _log(self, message: str) -> None:
        line = f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {message}"
        self.messages.append(line)
        try:
            self.logs_dir.mkdir(parents=True, exist_ok=True)
            with (self.logs_dir / "supervisor.log").open("a", encoding="utf-8") as fh:
                fh.write(line + "\n")
        except OSError:
            pass

    def _health_url(self, port: int) -> str:
        return f"http://127.0.0.1:{port}/api/health"

    def _up(self, port: int) -> bool:
        return self._is_listening(port) and self._probe(self._health_url(port), 1.5)

    def state(self) -> State:
        port = self._port()
        up = self._up(port)
        with self._lock:
            ours = self._thread is not None and self._thread.is_alive()
        if ours:
            return "running" if up else "starting"
        return "external" if up else "stopped"

    def start(self) -> State:
        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                return "starting"
        port = self._port()
        if self._up(port):
            return "external"
        log_file = _open_log(self.logs_dir / "server.log")

        def spawn(cmd: list[str] | tuple[str, ...]) -> subprocess.Popen[bytes]:
            return subprocess.Popen(
                list(cmd), stdin=subprocess.DEVNULL, stdout=log_file, stderr=subprocess.STDOUT,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )

        sup = Supervisor(self_command("serve"), Policy(health_url=self._health_url(port)), spawn=spawn, log=self._log)
        thread = threading.Thread(target=self._run, args=(sup, log_file), name="paradgma-server", daemon=True)
        with self._lock:
            self._sup, self._thread = sup, thread
        self._log(f"Iniciando o servidor na porta {port}.")
        thread.start()
        return "starting"

    def _run(self, sup: Supervisor, log_file: IO[bytes]) -> None:
        try:
            sup.run()
        finally:
            log_file.close()

    def stop(self, timeout: float = 20) -> None:
        with self._lock:
            sup, thread = self._sup, self._thread
            self._sup = self._thread = None
        if sup is None or thread is None:
            return
        sup.stop()
        thread.join(timeout)

    def restart(self) -> State:
        self.stop()
        return self.start()
