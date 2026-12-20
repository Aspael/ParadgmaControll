"""Controles do PC: volume, energia e captura de tela (docs/pt/mvp.md, "Controles básicos").

As chamadas ao Windows ficam em `WindowsBackend`. Os testes trocam `backend`
por uma versão falsa: nada aqui pode bloquear ou desligar o PC durante testes.
"""

from __future__ import annotations

import ctypes
import secrets
import subprocess
import threading
import time
from dataclasses import dataclass
from typing import Protocol

SHUTDOWN_DELAY_SECONDS = 60
SCREENSHOT_TTL_SECONDS = 600
MAX_SCREENSHOTS = 3


class PcError(Exception):
    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status


class Backend(Protocol):
    def get_volume(self) -> tuple[int, bool]: ...
    def set_volume(self, level: int | None, muted: bool | None) -> None: ...
    def lock(self) -> None: ...
    def suspend(self) -> None: ...
    def shutdown(self, delay: int) -> None: ...
    def cancel_shutdown(self) -> bool: ...
    def screenshot_png(self) -> bytes: ...
    def screen_frame(self) -> tuple[bytes, tuple[int, int]]: ...


def _no_window() -> int:
    return getattr(subprocess, "CREATE_NO_WINDOW", 0)


def primary_monitor(monitors: list[dict]) -> dict:
    """Monitor principal do Windows (a lista do mss não vem em ordem de principal)."""
    for m in monitors[1:]:
        if m.get("is_primary"):
            return m
    return monitors[1] if len(monitors) > 1 else monitors[0]


class WindowsBackend:
    @staticmethod
    def _endpoint():  # type: ignore[no-untyped-def]
        from pycaw.pycaw import AudioUtilities

        return AudioUtilities.GetSpeakers().EndpointVolume

    def _com(self, fn):  # type: ignore[no-untyped-def]
        import comtypes

        comtypes.CoInitialize()
        try:
            return fn()
        finally:
            comtypes.CoUninitialize()

    def get_volume(self) -> tuple[int, bool]:
        def read() -> tuple[int, bool]:
            ep = self._endpoint()
            return round(ep.GetMasterVolumeLevelScalar() * 100), bool(ep.GetMute())

        return self._com(read)

    def set_volume(self, level: int | None, muted: bool | None) -> None:
        def write() -> None:
            ep = self._endpoint()
            if level is not None:
                ep.SetMasterVolumeLevelScalar(level / 100, None)
            if muted is not None:
                ep.SetMute(int(muted), None)

        self._com(write)

    def lock(self) -> None:
        if not ctypes.windll.user32.LockWorkStation():
            raise PcError(500, "O Windows não conseguiu bloquear a sessão.")

    def suspend(self) -> None:
        # SetSuspendState(hibernar=False, forçar=False, desativar_despertar=False)
        ctypes.windll.powrprof.SetSuspendState(0, 0, 0)

    def shutdown(self, delay: int) -> None:
        done = subprocess.run(
            ["shutdown", "/s", "/t", str(delay), "/c", "ParadgmaControll: desligamento pedido pelo celular."],
            capture_output=True, text=True, creationflags=_no_window(), check=False,
        )
        if done.returncode != 0:
            raise PcError(409, "Já existe um desligamento agendado." if done.returncode == 1190
                          else "O Windows recusou o desligamento.")

    def cancel_shutdown(self) -> bool:
        done = subprocess.run(["shutdown", "/a"], capture_output=True, creationflags=_no_window(), check=False)
        return done.returncode == 0

    def screenshot_png(self) -> bytes:
        import mss
        import mss.tools

        with mss.mss() as sct:
            shot = sct.grab(sct.monitors[0])  # todas as telas juntas
            return mss.tools.to_png(shot.rgb, shot.size)

    def screen_frame(self) -> tuple[bytes, tuple[int, int]]:
        """Quadro da tela principal (RGB cru) para a tela remota."""
        import mss

        with mss.mss() as sct:
            shot = sct.grab(primary_monitor(sct.monitors))
            return shot.rgb, shot.size


backend: Backend = WindowsBackend()


# --- Volume -----------------------------------------------------------------

def get_volume() -> dict:
    level, muted = backend.get_volume()
    return {"level": level, "muted": muted}


def set_volume(level: int | None, muted: bool | None) -> dict:
    backend.set_volume(level, muted)
    return get_volume()


# --- Energia ----------------------------------------------------------------

def run_later(fn, delay: float = 1.5) -> None:  # type: ignore[no-untyped-def]
    """Executa depois de a resposta chegar ao celular (bloquear/suspender cortam a conexão)."""
    timer = threading.Timer(delay, fn)
    timer.daemon = True
    timer.start()


# --- Captura de tela ----------------------------------------------------------

@dataclass
class _Shot:
    png: bytes
    created: float


_shots: dict[str, _Shot] = {}
_shots_lock = threading.Lock()


def take_screenshot() -> str:
    png = backend.screenshot_png()
    shot_id = secrets.token_urlsafe(16)
    with _shots_lock:
        _shots[shot_id] = _Shot(png, time.monotonic())
        # Guarda só as últimas e só por 10 minutos (ficam apenas na memória).
        for old in sorted(_shots, key=lambda k: _shots[k].created)[:-MAX_SCREENSHOTS]:
            del _shots[old]
    return shot_id


def get_screenshot(shot_id: str) -> bytes | None:
    with _shots_lock:
        shot = _shots.get(shot_id)
        if shot and time.monotonic() - shot.created > SCREENSHOT_TTL_SECONDS:
            del _shots[shot_id]
            return None
        return shot.png if shot else None
