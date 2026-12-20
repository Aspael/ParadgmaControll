"""Supervisor: mantém o servidor no ar.

`paradgma start` roda o servidor (uvicorn) num processo filho e fica vigiando:

- **caiu** (erro, fechado do nada, encerrado à força): inicia de novo;
- **travou** (o processo existe, mas /api/health não responde): encerra e inicia de novo;
- **Ctrl+C** (ou `stop()`, usado pelo Paradgma.exe): encerra de verdade, sem reiniciar.

Entre tentativas a espera dobra (1 s, 2 s, 4 s… até 30 s) para não ficar em
loop se algo impede o servidor de subir (ex.: porta ocupada). Depois de 1 minuto
estável, a espera volta a 1 s.
"""

from __future__ import annotations

import subprocess
import threading
import time
import urllib.request
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class Policy:
    health_url: str
    poll_every: float = 0.5  # verifica se o processo ainda existe
    check_every: float = 10.0  # health check com o servidor já no ar
    startup_check_every: float = 2.0  # health check enquanto ele sobe
    check_timeout: float = 5.0
    max_failures: int = 3  # health checks seguidos sem resposta = travou
    startup_grace: float = 45.0  # tempo máximo para responder pela 1ª vez
    min_backoff: float = 1.0
    max_backoff: float = 30.0
    stable_after: float = 60.0  # rodou isso sem cair → espera volta ao mínimo


class Process(Protocol):
    pid: int

    def poll(self) -> int | None: ...
    def wait(self, timeout: float | None = None) -> int: ...


def healthy(url: str, timeout: float) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:  # noqa: S310 (só 127.0.0.1)
            return r.status == 200
    except OSError:
        return False


def kill_tree(proc: Process) -> None:
    """Encerra o processo e os filhos (o python do venv é um launcher que abre
    o interpretador real como filho; as janelas do PC também são filhas)."""
    import psutil

    try:
        parent = psutil.Process(proc.pid)
        family = [*parent.children(recursive=True), parent]
    except psutil.NoSuchProcess:
        return
    for p in family:
        try:
            p.kill()
        except psutil.NoSuchProcess:
            pass
    psutil.wait_procs(family, timeout=10)


class Supervisor:
    def __init__(
        self,
        cmd: Sequence[str],
        policy: Policy,
        *,
        spawn: Callable[[Sequence[str]], Process] = lambda cmd: subprocess.Popen(list(cmd)),
        probe: Callable[[str, float], bool] = healthy,
        kill: Callable[[Process], None] = kill_tree,
        sleep: Callable[[float], object] | None = None,
        clock: Callable[[], float] = time.monotonic,
        log: Callable[[str], None] = print,
    ) -> None:
        self.cmd, self.p = list(cmd), policy
        self.spawn, self.probe, self.kill = spawn, probe, kill
        self.clock, self.log = clock, log
        self.restarts = 0
        self.answered = False  # o último processo chegou a responder?
        self.silent_failures = 0  # quedas seguidas sem nunca responder
        self._stop_event = threading.Event()
        # Espera interrompível: stop() acorda o supervisor na hora, mesmo no meio do intervalo.
        self.sleep = sleep or self._stop_event.wait

    def stop(self) -> None:
        """Pede para encerrar (de outra thread): para o servidor e sai do run()."""
        self._stop_event.set()

    @property
    def stopping(self) -> bool:
        return self._stop_event.is_set()

    def run(self, max_restarts: int | None = None) -> int:
        """Roda até Ctrl+C. `max_restarts` existe para os testes."""
        backoff = self.p.min_backoff
        proc: Process | None = None
        try:
            while not self.stopping:
                proc = self.spawn(self.cmd)
                started = self.clock()
                reason = self._watch(proc)
                ran_for = self.clock() - started
                if self.stopping:
                    self.kill(proc)
                    break
                proc = None

                if ran_for >= self.p.stable_after:
                    backoff = self.p.min_backoff
                if max_restarts is not None and self.restarts >= max_restarts:
                    return 1
                self.restarts += 1
                self.silent_failures = 0 if self.answered else self.silent_failures + 1
                hint = " Veja o erro acima (porta ocupada? config inválida?)." if self.silent_failures >= 2 else ""
                self.log(f"{reason}. Reiniciando em {backoff:g}s (reinício nº {self.restarts}).{hint}")
                self.sleep(backoff)
                backoff = min(backoff * 2, self.p.max_backoff)
            self.log("Encerrado.")
            return 0
        except KeyboardInterrupt:
            if proc is not None:
                self._stop(proc)
            self.log("Encerrado (Ctrl+C).")
            return 0

    def _watch(self, proc: Process) -> str:
        """Espera o processo cair ou travar. Devolve o motivo."""
        started = last_check = self.clock()
        self.answered = answered = False
        failures = 0
        while not self.stopping:
            code = proc.poll()
            if code is not None:
                return f"A API parou (código {code})"
            now = self.clock()
            interval = self.p.check_every if answered else self.p.startup_check_every
            if now - last_check >= interval:
                last_check = now
                if self.probe(self.p.health_url, self.p.check_timeout):
                    if not answered and self.restarts:
                        self.log("A API voltou a responder.")
                    self.answered = answered = True
                    failures = 0
                elif answered:
                    failures += 1
                    if failures >= self.p.max_failures:
                        self.kill(proc)
                        return f"A API travou (sem resposta em {failures} verificações seguidas)"
                elif now - started >= self.p.startup_grace:
                    self.kill(proc)
                    return f"A API não respondeu em {self.p.startup_grace:g}s após iniciar"
            self.sleep(self.p.poll_every)
        return "Encerrado a pedido"

    def _stop(self, proc: Process) -> None:
        """Ctrl+C também chega ao filho (mesmo console); dá um tempo para ele
        fechar sozinho e só então força."""
        try:
            proc.wait(timeout=10)
        except (subprocess.TimeoutExpired, KeyboardInterrupt):
            self.kill(proc)
