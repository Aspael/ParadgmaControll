"""Aviso de versão nova: pergunta ao GitHub qual é o último release.

Só lê o número da versão, sem enviar dados do PC. Não baixa nem instala nada: o
painel abre a página de download, que é fixa (nunca vem da resposta).
"""

from __future__ import annotations

import json
import re
import threading
import time
import urllib.request

from app import __version__

LATEST_API = "https://api.github.com/repos/Aspael/ParadgmaControll/releases/latest"
DOWNLOAD_PAGE = "https://github.com/Aspael/ParadgmaControll/releases/latest"
CHECK_EVERY = 24 * 3600
RETRY_EVERY = 3600  # sem internet ou GitHub fora do ar

_lock = threading.Lock()
_latest: str | None = None
_next_check = 0.0


def _parse(version: str) -> tuple[int, ...] | None:
    match = re.fullmatch(r"v?(\d{1,5})\.(\d{1,5})\.(\d{1,5})", version)
    return tuple(int(n) for n in match.groups()) if match else None


def _fetch() -> str:
    request = urllib.request.Request(
        LATEST_API, headers={"User-Agent": "Paradgma", "Accept": "application/vnd.github+json"}
    )
    with urllib.request.urlopen(request, timeout=5) as r:  # noqa: S310
        return str(json.loads(r.read(1_000_000))["tag_name"])


def available() -> str | None:
    """Versão mais nova que esta (ex.: "0.4.0"), ou None. Consulta no máximo uma vez por dia."""
    global _latest, _next_check
    with _lock:
        if time.monotonic() >= _next_check:
            try:
                _latest = _fetch()
                _next_check = time.monotonic() + CHECK_EVERY
            except (OSError, ValueError, KeyError, TypeError):
                _next_check = time.monotonic() + RETRY_EVERY
        latest, current = _parse(_latest or ""), _parse(__version__)
    return ".".join(map(str, latest)) if latest and current and latest > current else None
