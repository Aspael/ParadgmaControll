"""Ações do painel do PC.

Cada método público vira `window.pywebview.api.<nome>()` na janela do painel.
Devolvem dicionários simples (JSON) e levantam PanelError com uma mensagem para
o usuário quando algo não dá certo.

Nada aqui passa pela API HTTP: o painel roda no próprio PC, no mesmo usuário que
já poderia rodar `paradgma pair` no terminal.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import threading
import webbrowser
from collections.abc import Callable
from pathlib import Path
from typing import Any

from app import __version__
from app.core.config import (
    AI_KEY_VARS,
    NTFY_TOKEN_VAR,
    ConfigError,
    Settings,
    config_path,
    data_dir,
    is_frozen,
    load_settings,
)
from app.desktop import config_edit, winreg_utils
from app.desktop.server import ServerController
from app.services import (
    access_service,
    auth_service,
    ntfy_service,
    tailscale_service,
    terminal_service,
    update_service,
    vps_service,
)
from app.services.tailscale_service import TailscaleError

THEMES = ("claro", "grafite", "carmesim", "amoled")
LANGUAGES = ("pt", "en", "es")
KEY_PATTERN = re.compile(r"^[A-Za-z0-9_\-.]{20,300}$")
NTFY_TOKEN_PATTERN = re.compile(r"^tk_[A-Za-z0-9]{10,100}$")


class PanelError(Exception):
    pass


def _qr_svg(text: str) -> str:
    import segno

    qr = segno.make(text, error="m")
    return qr.svg_inline(scale=6, border=2, dark="#18181b", light="#ffffff")


class PanelApi:
    # Atributos com "_" não são expostos ao JavaScript pelo pywebview.
    def __init__(self, server: ServerController, *, on_quit: Callable[[], None] | None = None) -> None:
        self._server = server
        self._on_quit = on_quit
        self._tailscale_cache: dict[str, Any] | None = None
        self._prefs_lock = threading.Lock()

    # ------------------------------------------------------------------ base
    def _settings(self) -> Settings:
        try:
            return load_settings()
        except ConfigError as err:
            raise PanelError(str(err)) from None

    def _phone_url(self, settings: Settings, ts_url: str | None) -> str | None:
        net = settings.network
        if net.public_url:
            return net.public_url.rstrip("/")
        if net.mode == "tailscale":
            return ts_url
        if net.mode == "lan":
            return f"https://{net.host}:{net.port}"
        return f"http://127.0.0.1:{net.port}"

    def _prefs_path(self) -> Path:
        return data_dir() / "desktop.json"

    def _prefs(self) -> dict[str, Any]:
        try:
            return json.loads(self._prefs_path().read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def _save_pref(self, key: str, value: object) -> None:
        with self._prefs_lock:
            prefs = self._prefs()
            prefs[key] = value
            path = self._prefs_path()
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(prefs), encoding="utf-8")

    # ---------------------------------------------------------------- status
    def status(self) -> dict[str, Any]:
        """Leve (chamado a cada poucos segundos): sem Tailscale, que é mais lento."""
        config_error = None
        try:
            settings = load_settings()
        except ConfigError as err:
            settings, config_error = None, str(err)
        provider = settings.ai.provider if settings else ""
        key_var = AI_KEY_VARS.get(provider)
        return {
            "version": __version__,
            "frozen": is_frozen(),
            "configPath": str(config_path()),
            "configError": config_error,
            "dataDir": str(data_dir()),
            "server": {
                "state": self._server.state(),
                "port": settings.network.port if settings else None,
                "messages": list(self._server.messages)[-5:],
            },
            "mode": settings.network.mode if settings else None,
            "ai": {
                "provider": provider,
                "keyVar": key_var,
                "keyConfigured": bool(key_var and winreg_utils.user_env(key_var)),
            },
            "terminal": {
                "enabled": settings.terminal.enabled if settings else False,
                "shell": settings.terminal.shell if settings else "cmd",
                "codeMinutes": settings.terminal.code_minutes if settings else 5,
            },
            "agents": {
                "allowStart": settings.agents.allow_start if settings else False,
                "allowFull": settings.agents.allow_full if settings else False,
            },
            "pairingMinutes": settings.auth.pairing_code_minutes if settings else 5,
            "autostart": {
                "supported": winreg_utils.autostart_supported(),
                "enabled": winreg_utils.autostart_enabled(),
            },
            "theme": self._theme(),
            "language": self._language(),
            "updateCheck": self._prefs().get("updateCheck", True) is True,
        }

    # ----------------------------------------------------------- versão nova
    def update(self) -> dict[str, str] | None:
        if self._prefs().get("updateCheck", True) is not True:
            return None
        version = update_service.available()
        return {"version": version, "url": update_service.DOWNLOAD_PAGE} if version else None

    def set_update_check(self, on: bool) -> None:
        self._save_pref("updateCheck", bool(on))

    def _new_update(self) -> str | None:
        """Versão que a bandeja ainda não avisou (um aviso por versão)."""
        found = self.update()
        if not found or self._prefs().get("updateNotified") == found["version"]:
            return None
        self._save_pref("updateNotified", found["version"])
        return found["version"]

    def tailscale(self) -> dict[str, Any]:
        settings = self._settings()
        if settings.network.mode == "vps":
            vps = vps_service.get_status(settings.network)
            out = {"mode": "vps", "installed": None, "ready": vps.ready, "url": vps.url,
                   "problems": [vps.problem] if vps.problem else [], "warnings": []}
        elif settings.network.mode != "tailscale":
            out = {"mode": settings.network.mode, "installed": None, "ready": False, "url": None,
                   "problems": [], "warnings": []}
        else:
            st = tailscale_service.get_status(settings.network.port)
            out = {"mode": "tailscale", "installed": st.installed, "running": st.running, "ready": st.ready,
                   "serving": st.serving, "url": st.url, "problems": st.problems(), "warnings": st.warnings()}
        out["phoneUrl"] = self._phone_url(settings, out.get("url"))
        self._tailscale_cache = out
        return out

    def tailscale_up(self) -> dict[str, Any]:
        return self._tailscale_action(tailscale_service.enable_serve)

    def tailscale_down(self) -> dict[str, Any]:
        return self._tailscale_action(tailscale_service.disable_serve)

    def _tailscale_action(self, action: Callable[[int], object]) -> dict[str, Any]:
        settings = self._settings()
        if settings.network.mode != "tailscale":
            raise PanelError(f'O modo de rede é "{settings.network.mode}". Mude para o Tailscale em Servidor › Conexão.')
        try:
            action(settings.network.port)
        except TailscaleError as err:
            raise PanelError(str(err)) from None
        return self.tailscale()

    # --------------------------------------------------------------- conexão
    def connection(self) -> dict[str, Any]:
        """Como o celular chega ao PC (Tailscale ou VPS própria) e os avisos do ntfy."""
        settings = self._settings()
        net = settings.network
        # O endereço da VPS fica guardado ao voltar para o Tailscale, para não digitar de novo.
        vps_url = net.public_url if net.mode == "vps" else self._prefs().get("vpsUrl", "")
        return {
            "mode": net.mode,
            "vpsUrl": vps_url,
            "vpnIp": net.vpn_ip,
            "vpnGateway": net.vpn_gateway,
            "firewallCommand": vps_service.firewall_command(net),
            "ntfyUrl": settings.ntfy.url,
            "ntfyToken": bool(winreg_utils.user_env(NTFY_TOKEN_VAR)),
        }

    def set_connection(self, mode: str, url: str = "", vpn_ip: str = "", vpn_gateway: str = "") -> dict[str, Any]:
        if mode not in ("tailscale", "vps"):
            raise PanelError("Escolha Tailscale ou VPS própria.")
        before = self._settings().network
        values: dict[str, object] = {"mode": mode, "host": "127.0.0.1"}
        if mode == "vps":
            url = (url or "").strip().rstrip("/")
            if url and "://" not in url:
                url = f"https://{url}"
            values["public_url"] = url
            values["vpn_ip"] = (vpn_ip or before.vpn_ip).strip()
            values["vpn_gateway"] = (vpn_gateway or before.vpn_gateway).strip()
        elif before.mode != "tailscale":
            values["public_url"] = ""  # era o endereço do outro modo
        if before.mode == "vps":
            self._save_pref("vpsUrl", before.public_url)
        self._edit_section("network", values)
        self._tailscale_cache = None
        return {"restartNeeded": self._needs_restart()}

    def save_ntfy(self, url: str, token: str = "") -> dict[str, Any]:
        """Endereço dos avisos (vazio desliga) e, se vier, o token, que fica no Windows."""
        token = (token or "").strip()
        if token and not NTFY_TOKEN_PATTERN.match(token):
            raise PanelError('Esse token não parece válido. Ele começa com "tk_".')
        self._edit_section("ntfy", {"url": (url or "").strip().rstrip("/")})
        if token:
            try:
                winreg_utils.set_user_env(NTFY_TOKEN_VAR, token)
            except OSError as err:
                raise PanelError(f"Não foi possível salvar o token: {err}") from None
        # O endereço é lido a cada aviso; só o token novo precisa chegar ao servidor.
        return {"restartNeeded": bool(token) and self._needs_restart()}

    def ntfy_test(self) -> None:
        try:
            ntfy_service.send("Paradgma", "Os avisos estão funcionando.")
        except ntfy_service.NtfyError as err:
            raise PanelError(str(err)) from None

    def _edit_section(self, section: str, values: dict[str, object]) -> None:
        try:
            config_edit.set_section(section, values)
        except config_edit.ConfigEditError as err:
            raise PanelError(str(err)) from None

    def _needs_restart(self) -> bool:
        return self._server.state() in ("running", "starting", "external")

    # ------------------------------------------------------------ pareamento
    def pair(self) -> dict[str, Any]:
        settings = self._settings()
        minutes = settings.auth.pairing_code_minutes
        code, expires = auth_service.create_pairing_code(minutes)
        info = self._tailscale_cache if self._tailscale_cache and self._tailscale_cache.get("ready") else self.tailscale()
        # Na tailnet e na VPS, só mostra o endereço (e o QR Code) se ele já funciona.
        usable = info.get("ready") or info.get("mode") not in ("tailscale", "vps")
        url = info.get("phoneUrl") if usable else None
        # O código vai no fragmento (#): o navegador não o envia ao servidor.
        link = f"{url}/pair/#{code}" if url else None
        return {
            "code": code,
            "expiresAt": expires,
            "minutes": minutes,
            "url": url,
            "link": link,
            "qr": _qr_svg(link) if link else None,
        }

    def devices(self) -> list[dict[str, Any]]:
        return [{"id": d.id, "name": d.name, "lastSeenAt": d.last_seen_at} for d in auth_service.list_devices()]

    def revoke(self, device_id: str) -> list[dict[str, Any]]:
        if not isinstance(device_id, str) or not auth_service.revoke(device_id):
            raise PanelError("Aparelho não encontrado.")
        return self.devices()

    # ---------------------------- liberação (ver tela, captura, desligar)
    def access(self) -> dict[str, Any]:
        return {
            "requests": [
                {"deviceId": r.device_id, "deviceName": r.device_name, "requestedAt": r.requested_at}
                for r in access_service.pending_requests()
            ],
            "grants": [{"deviceId": g.device_id, "expiresAt": g.expires_at} for g in access_service.grants()],
            "primary": primary.device_id if (primary := access_service.primary()) else None,
        }

    def set_primary(self, device_id: str, on: bool) -> None:
        """Celular principal: não pede mais código para ver tela, capturar, desligar e o chat."""
        done = isinstance(device_id, str) and (
            access_service.set_primary(device_id) if on else access_service.revoke(device_id)
        )
        if not done:
            raise PanelError("Aparelho não encontrado." if on else "Esse aparelho não é o principal.")

    def access_authorize(self, device_id: str) -> dict[str, Any]:
        cfg = self._settings().access
        chosen = next((r for r in access_service.pending_requests() if r.device_id == device_id), None)
        if chosen is None:
            raise PanelError("Esse aparelho não tem pedido de acesso pendente.")
        code, expires = access_service.create_code(chosen.device_id, cfg.code_minutes)
        return {"code": code, "expiresAt": expires, "hours": cfg.hours, "deviceName": chosen.device_name}

    def access_revoke(self, device_id: str) -> None:
        if not isinstance(device_id, str) or not access_service.revoke(device_id):
            raise PanelError("Esse aparelho não está liberado.")

    # ------------------------------------------------------------- terminal
    def terminal_requests(self) -> list[dict[str, Any]]:
        return [
            {"deviceId": r.device_id, "deviceName": r.device_name, "requestedAt": r.requested_at}
            for r in terminal_service.pending_requests()
        ]

    def terminal_authorize(self, device_id: str) -> dict[str, Any]:
        settings = self._settings()
        if not settings.terminal.enabled:
            raise PanelError("O terminal remoto está desligado. Ligue em Configuração.")
        chosen = next((r for r in terminal_service.pending_requests() if r.device_id == device_id), None)
        if chosen is None:
            raise PanelError("Esse aparelho não tem pedido de acesso pendente.")
        code, expires = terminal_service.create_code(chosen.device_id, settings.terminal.code_minutes)
        return {"code": code, "expiresAt": expires, "minutes": settings.terminal.code_minutes,
                "deviceName": chosen.device_name, "shell": settings.terminal.shell}

    def terminal_close_all(self) -> None:
        terminal_service.request_close_all()

    # -------------------------------------------------------- configuração
    def set_option(self, key: str, value: object) -> dict[str, Any]:
        try:
            config_edit.set_option(key, value)
        except config_edit.ConfigEditError as err:
            raise PanelError(str(err)) from None
        # A seção [agents] é lida a cada uso: vale na hora.
        live = key.startswith("agents.")
        return {"restartNeeded": not live and self._needs_restart()}

    def save_ai_key(self, provider: str, key: str) -> dict[str, Any]:
        var = AI_KEY_VARS.get(provider)
        if not var:
            raise PanelError("Escolha o provedor da IA (OpenAI ou Anthropic).")
        key = (key or "").strip()
        if not KEY_PATTERN.match(key):
            raise PanelError("Essa chave não parece válida. Copie a chave inteira do site do provedor.")
        try:
            winreg_utils.set_user_env(var, key)
        except OSError as err:
            raise PanelError(f"Não foi possível salvar a chave: {err}") from None
        return {"restartNeeded": self._server.state() in ("running", "starting")}

    def set_autostart(self, on: bool) -> bool:
        try:
            winreg_utils.set_autostart(bool(on))
        except OSError as err:
            raise PanelError(str(err)) from None
        return winreg_utils.autostart_enabled()

    def _theme(self) -> str:
        """Tema salvo. Um que não existe mais (ex.: laranja) vira o padrão."""
        saved = self._prefs().get("theme")
        return saved if saved in THEMES else THEMES[0]

    def set_theme(self, theme: str) -> None:
        if theme not in THEMES:
            raise PanelError("Tema desconhecido.")
        self._save_pref("theme", theme)

    def _language(self) -> str:
        saved = self._prefs().get("language")
        return saved if saved in LANGUAGES else LANGUAGES[0]

    def set_language(self, language: str) -> None:
        """Idioma das telas do painel. O celular guarda o dele no próprio navegador."""
        if language not in LANGUAGES:
            raise PanelError("Idioma desconhecido.")
        self._save_pref("language", language)

    # --------------------------------------------------------------- servidor
    def server_start(self) -> str:
        refresh_ai_keys_from_registry()
        return self._server.start()

    def server_stop(self) -> str:
        self._server.stop()
        return self._server.state()

    def server_restart(self) -> str:
        refresh_ai_keys_from_registry()
        return self._server.restart()

    # ----------------------------------------------------------------- abrir
    def open_config(self) -> None:
        config_edit.ensure_config()
        _open_with("notepad.exe", config_path())

    def open_folder(self, which: str) -> None:
        folders = {"data": data_dir(), "logs": data_dir() / "logs", "config": config_path().parent}
        folder = folders.get(which)
        if folder is None:
            raise PanelError("Pasta desconhecida.")
        folder.mkdir(parents=True, exist_ok=True)
        _open_with("explorer.exe", folder)

    def open_url(self, url: str) -> None:
        if not isinstance(url, str) or not url.startswith(("https://", "http://")):
            raise PanelError("Endereço inválido.")
        webbrowser.open(url)

    def quit(self) -> None:
        if self._on_quit:
            self._on_quit()


def _open_with(program: str, target: Path) -> None:
    if sys.platform != "win32":
        raise PanelError("Disponível só no Windows.")
    subprocess.Popen([program, str(target)], close_fds=True)  # noqa: S603


def refresh_ai_keys_from_registry() -> None:
    """Chaves (e o token do ntfy) salvas no Windows depois que o painel abriu passam para o servidor."""
    for var in (*AI_KEY_VARS.values(), NTFY_TOKEN_VAR):
        value = winreg_utils.user_env(var)
        if value:
            os.environ[var] = value
