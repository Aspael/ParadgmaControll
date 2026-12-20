"""Processos em execução e "Parar" (docs/pt/seguranca.md, "Parar processo pela interface")."""

from __future__ import annotations

import os
import time

import psutil

# Nunca podem ser parados (comparação sem diferenciar maiúsculas).
PROTECTED_NAMES = {
    "system", "system idle process", "registry", "memory compression", "memcompression", "secure system",
    "msmpeng.exe", "nissrv.exe", "securityhealthservice.exe", "securityhealthsystray.exe", "sihost.exe",
    "ctfmon.exe", "audiodg.exe", "spoolsv.exe", "wudfhost.exe", "taskhostw.exe",
    "csrss.exe", "wininit.exe", "winlogon.exe", "services.exe", "lsass.exe", "smss.exe",
    "svchost.exe", "explorer.exe", "dwm.exe", "fontdrvhost.exe", "lsaiso.exe",
    "tailscaled.exe", "tailscale-ipn.exe",
}
MAX_PROCESSES = 40


class ProcessError(Exception):
    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status


def _own_pids() -> set[int]:
    """O próprio ParadgmaControll e os processos que o iniciaram (uv, npm, node, terminal)."""
    pids = {os.getpid()}
    try:
        for parent in psutil.Process().parents():
            pids.add(parent.pid)
    except psutil.Error:
        pass
    return pids


def current_user() -> str | None:
    try:
        return psutil.Process().username()
    except psutil.Error:
        return None


def is_protected(pid: int, name: str, own: set[int] | None = None, owner: str | None = "", me: str | None = "") -> bool:
    """Protegido = do sistema, do próprio ParadgmaControll, ou de OUTRO usuário/serviço.

    owner/me vazios ("") = não verificar dono (usado em testes de nome).
    owner None = dono ilegível (processo do sistema) → protegido.
    """
    if pid <= 4 or name.lower() in PROTECTED_NAMES or pid in (own if own is not None else _own_pids()):
        return True
    if owner == "" and me == "":
        return False
    return owner is None or me is None or owner.lower() != me.lower()


def _owner(p: psutil.Process) -> str | None:
    try:
        return p.username()
    except psutil.Error:
        return None


def list_processes() -> list[dict]:
    procs: list[psutil.Process] = []
    for p in psutil.process_iter(["pid", "name"]):
        try:
            p.cpu_percent(None)  # primeira leitura: referência
            procs.append(p)
        except psutil.Error:
            pass
    time.sleep(0.5)

    cores = psutil.cpu_count() or 1
    own = _own_pids()
    me = current_user()
    result = []
    for p in procs:
        try:
            with p.oneshot():
                cpu = p.cpu_percent(None) / cores
                mem = p.memory_info().rss / 1024**2
                owner = _owner(p)
            name = p.info["name"] or f"pid {p.pid}"
        except psutil.Error:
            continue
        if p.pid == 0:
            continue
        result.append({
            "pid": p.pid,
            "name": name[:80],
            "cpuPercent": round(cpu, 1),
            "memoryMb": round(mem),
            "protected": is_protected(p.pid, name, own, owner, me),
        })
    result.sort(key=lambda r: (r["cpuPercent"], r["memoryMb"]), reverse=True)
    return result[:MAX_PROCESSES]


def stop_process(pid: int) -> str:
    """Encerra o processo. Retorna o nome. Levanta ProcessError com o status HTTP."""
    try:
        p = psutil.Process(pid)
        name = p.name()
    except psutil.NoSuchProcess:
        raise ProcessError(404, "Processo não encontrado (talvez já tenha sido fechado).") from None
    except psutil.AccessDenied:
        raise ProcessError(403, "Sem permissão para acessar esse processo.") from None
    if is_protected(pid, name, owner=_owner(p), me=current_user()):
        raise ProcessError(403, "Processo protegido: não pode ser parado.")
    try:
        p.terminate()
        try:
            p.wait(timeout=3)
        except psutil.TimeoutExpired:
            p.kill()
    except psutil.NoSuchProcess:
        pass
    except psutil.AccessDenied:
        raise ProcessError(403, "Sem permissão para parar esse processo.") from None
    return name
