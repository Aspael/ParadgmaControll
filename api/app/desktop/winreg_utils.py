"""Registro do Windows (só do usuário atual, HKEY_CURRENT_USER).

- Iniciar com o Windows: valor "Paradgma" em ...\\CurrentVersion\\Run.
- Chave da IA: variável de ambiente do usuário (a mesma que o "Editar as
  variáveis de ambiente" do Windows grava). Nunca vai para o config.toml e o
  painel nunca a mostra de volta.
"""

from __future__ import annotations

import os
import sys

from app.core.config import is_frozen

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
ENV_KEY = "Environment"
RUN_NAME = "Paradgma"


def _winreg():  # noqa: ANN202
    import winreg

    return winreg


def autostart_supported() -> bool:
    """Só o Paradgma.exe se registra para iniciar com o Windows."""
    return sys.platform == "win32" and is_frozen()


def autostart_command() -> str:
    return f'"{sys.executable}" --minimized'


def autostart_enabled() -> bool:
    if sys.platform != "win32":
        return False
    winreg = _winreg()
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            value, _ = winreg.QueryValueEx(key, RUN_NAME)
    except OSError:
        return False
    return bool(value)


def set_autostart(on: bool) -> None:
    if not autostart_supported():
        raise OSError("Iniciar com o Windows só funciona no Paradgma.exe.")
    winreg = _winreg()
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
        if on:
            winreg.SetValueEx(key, RUN_NAME, 0, winreg.REG_SZ, autostart_command())
        else:
            try:
                winreg.DeleteValue(key, RUN_NAME)
            except FileNotFoundError:
                pass


def set_user_env(name: str, value: str) -> None:
    """Grava a variável do usuário e avisa o Windows (novos programas já a veem).

    Também vale para este processo: o servidor, iniciado por ele, herda o valor.
    """
    winreg = _winreg()
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, ENV_KEY, 0, winreg.KEY_SET_VALUE) as key:
        winreg.SetValueEx(key, name, 0, winreg.REG_SZ, value)
    os.environ[name] = value
    _broadcast_env_change()


def _broadcast_env_change() -> None:
    try:
        import ctypes

        HWND_BROADCAST, WM_SETTINGCHANGE, SMTO_ABORTIFHUNG = 0xFFFF, 0x001A, 0x0002
        result = ctypes.c_ulong()
        ctypes.windll.user32.SendMessageTimeoutW(
            HWND_BROADCAST, WM_SETTINGCHANGE, 0, "Environment", SMTO_ABORTIFHUNG, 2000, ctypes.byref(result)
        )
    except (AttributeError, OSError):
        pass


def user_env(name: str) -> str | None:
    """Valor gravado no registro (inclui o que foi salvo depois que este processo abriu)."""
    if sys.platform != "win32":
        return os.environ.get(name)
    winreg = _winreg()
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, ENV_KEY) as key:
            value, _ = winreg.QueryValueEx(key, name)
    except OSError:
        return os.environ.get(name)
    return str(value) or None
