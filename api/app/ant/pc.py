"""Terminal, programas e sites para os workers. Só nos níveis "commands" e "full".

- abrir_programa e abrir_site entram no catálogo de tools.py e valem para todos os adaptadores;
- executar_comando é só do create_agent: Claude Code, Codex e OpenCode já têm terminal próprio.
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from app.services import agents_service, apps_service
from app.services.terminal_service import clean_env

LEVELS = ("commands", "full")
MAX_OUTPUT = 12_000
MAX_SECONDS = 300


def open_program(name: str) -> str:
    """Abre um programa do Menu Iniciar pelo nome. ValueError = não deu, com o motivo."""
    wanted = " ".join(name.split()).casefold()
    if not wanted:
        raise ValueError("diga o nome do programa")
    entries = apps_service.catalog.entries()
    for match in (str.__eq__, str.startswith, str.__contains__):
        found = [e for e in entries if match(e.name.casefold(), wanted)]
        if found:
            break
    if not found:
        names = ", ".join(e.name for e in entries[:80])
        raise ValueError(f"não achei esse programa no Menu Iniciar. Existem: {names or 'nenhum'}")
    if len(found) > 1:
        raise ValueError(f"mais de um programa combina, diga o nome inteiro: {', '.join(e.name for e in found[:20])}")
    try:
        opened = apps_service.open_app(found[0].id)
    except OSError as err:
        raise ValueError(f"o Windows não abriu {found[0].name}: {err.strerror or err}") from None
    if opened is None:
        raise ValueError(f"{found[0].name} não pode ser aberto pelo Paradgma")
    return found[0].name


def open_site(address: str) -> str:
    """Abre um endereço http(s) no navegador padrão. Outros esquemas abririam arquivos e programas."""
    address = address.strip()
    if "://" not in address:
        address = f"https://{address}"
    try:
        parts = urlsplit(address)
        valid = parts.scheme in ("http", "https") and bool(parts.hostname) and parts.port != 0 and "@" not in parts.netloc
    except ValueError:
        valid = False
    if not valid or len(address) > 2000 or any(c.isspace() or ord(c) < 32 or c == '"' for c in address):
        raise ValueError("use um endereço http ou https válido")
    try:
        os.startfile(address)  # type: ignore[attr-defined]
    except OSError as err:
        raise ValueError(f"o Windows não abriu o navegador: {err.strerror or err}") from None
    return address


def _decode(data: bytes) -> str:
    """UTF-8. O cmd de alguns Windows ignora o chcp: a linha que não é UTF-8 está na página de código do terminal."""
    def line(raw: bytes) -> str:
        try:
            return raw.decode("utf-8")
        except UnicodeDecodeError:
            return raw.decode("oem" if sys.platform == "win32" else "utf-8", errors="replace")

    return "".join(line(raw) for raw in data.splitlines(keepends=True))


def run_command(command: str, folder: Path, shell: str, seconds: int, stop: threading.Event) -> str:
    """Roda um comando e devolve a saída. O que ele deixar aberto (um programa, por exemplo) continua aberto."""
    if not command.strip():
        raise ValueError("diga o comando")
    # Caminho completo: um cmd.exe deixado na pasta de trabalho não toma o lugar do Windows.
    system = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32"
    args: str | list[str]
    if shell == "powershell":
        args = [str(system / "WindowsPowerShell" / "v1.0" / "powershell.exe"), "-NoProfile", "-NonInteractive", "-Command",
                f"[Console]::OutputEncoding = [Text.Encoding]::UTF8; {command}"]
    elif "\n" in command.strip():
        raise ValueError("no cmd, use uma linha só, ou shell=powershell")
    else:
        args = f'"{system / "cmd.exe"}" /d /s /c "chcp 65001 >nul & {command.strip()}"'
    seconds = max(1, min(seconds, MAX_SECONDS))
    # Em arquivo, e não em pipe: um programa aberto pelo comando seguraria o pipe para sempre.
    with tempfile.TemporaryFile() as output:
        proc = subprocess.Popen(  # noqa: S603 - é a função desta ferramenta, liberada pelo nível do plano
            args, cwd=str(folder), env=clean_env(), stdin=subprocess.DEVNULL, stdout=output, stderr=subprocess.STDOUT,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        end, ending = time.monotonic() + seconds, ""
        while proc.poll() is None:
            if stop.is_set() or time.monotonic() > end:
                agents_service._kill_tree(proc)
                ending = "interrompido" if stop.is_set() else f"passou de {seconds} segundos e foi encerrado"
                break
            time.sleep(0.05)
        output.seek(0)
        text = _decode(output.read(MAX_OUTPUT * 4)).strip()
    if len(text) > MAX_OUTPUT:
        text = text[:MAX_OUTPUT] + "\n… (cortado)"
    return f"{ending or f'código de saída {proc.returncode}'}\n{text}".strip()


def command_tool(folder: Path, stop: threading.Event) -> Any:
    from langchain_core.tools import tool

    @tool
    def executar_comando(comando: str, shell: str = "cmd", segundos: int = 120) -> str:
        """Roda um comando no terminal do Windows, na pasta de trabalho. shell: cmd ou powershell. segundos: tempo máximo."""
        try:
            return run_command(comando, folder, shell, segundos, stop)
        except (OSError, ValueError) as err:
            return f"Erro: {err}"

    return executar_comando
