"""Avisos no celular pelo ntfy (docs/pt/vps.md#avisos-com-o-ntfy). Vale com qualquer modo de rede.

Desligado sem [ntfy] url. O token fica em PARADGMA_NTFY_TOKEN, nunca no config.toml.
Um aviso que falha não atrapalha quem o pediu.
"""

from __future__ import annotations

import json
import os
import threading
import urllib.error
import urllib.request
from typing import Any
from urllib.parse import urlsplit

from app.core.config import NTFY_TOKEN_VAR, ConfigError, load_settings


class NtfyError(Exception):
    pass


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_: Any, **__: Any) -> None:
        return None  # levaria o token para outro endereço


_opener = urllib.request.build_opener(_NoRedirect)


def send(title: str, message: str) -> None:
    """Envia agora. Levanta NtfyError com o motivo."""
    try:
        settings = load_settings()
    except ConfigError as err:
        raise NtfyError(str(err)) from None
    if not settings.ntfy.url:
        raise NtfyError("Os avisos estão desligados: preencha [ntfy] url no config.toml.")
    parts = urlsplit(settings.ntfy.url)
    # Em JSON, para o título aceitar acentos.
    body = {"topic": parts.path.strip("/"), "title": title[:200], "message": message[:1000]}
    if settings.network.public_url:
        body["click"] = settings.network.public_url
    headers = {"Content-Type": "application/json", "User-Agent": "paradgma"}
    if token := os.environ.get(NTFY_TOKEN_VAR):
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(f"{parts.scheme}://{parts.netloc}/", json.dumps(body).encode(), headers)  # noqa: S310 - https conferido na config
    try:
        with _opener.open(request, timeout=10):
            pass
    except urllib.error.HTTPError as err:
        hint = f" Confira a variável {NTFY_TOKEN_VAR} e a permissão do tópico." if err.code in (401, 403) else ""
        raise NtfyError(f"O ntfy recusou o aviso (erro {err.code}).{hint}") from None
    except OSError:
        raise NtfyError("Não foi possível falar com o ntfy.") from None


def notify(title: str, message: str) -> None:
    """Em segundo plano, e calado se falhar ou se estiver desligado."""
    def work() -> None:
        try:
            send(title, message)
        except NtfyError:
            pass

    threading.Thread(target=work, name="ntfy", daemon=True).start()
