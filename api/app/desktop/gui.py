"""Janela do painel (WebView2) + ícone na bandeja do Windows.

- Abrir o Paradgma.exe de novo só traz a janela já aberta para a frente.
- Fechar a janela esconde: o servidor continua na bandeja. "Sair" encerra tudo.
- O painel é a página /desktop do app (a mesma pasta web que o servidor usa),
  servida aqui por um servidor HTTP só em 127.0.0.1 numa porta aleatória, e as
  ações chegam ao Python pela ponte JS do pywebview (window.pywebview.api).
"""

from __future__ import annotations

import ctypes
import json
import secrets
import threading
import time
import urllib.request
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from app.core.config import ConfigError, bundle_dir, data_dir, load_settings
from app.desktop import config_edit, winreg_utils
from app.desktop.panel import PanelApi, refresh_ai_keys_from_registry
from app.desktop.server import ServerController
from app.main import web_dir
from app.services import access_service, terminal_service

MUTEX_NAME = "Local\\ParadgmaDesktop"
ERROR_ALREADY_EXISTS = 183
SHOW_PATH = "/__paradgma/show"


def icon_path() -> Path:
    return bundle_dir() / "app" / "desktop" / "assets" / "paradgma.ico"


def _lock_file() -> Path:
    return data_dir() / "desktop.lock"


def _configured_port() -> int:
    try:
        return load_settings().network.port
    except ConfigError:
        return 8000


# ------------------------------------------------------------- instância única
def _acquire_single_instance() -> object | None:
    """Mutex do Windows: None se outro Paradgma.exe já está aberto."""
    kernel32 = ctypes.windll.kernel32
    handle = kernel32.CreateMutexW(None, False, MUTEX_NAME)
    if kernel32.GetLastError() == ERROR_ALREADY_EXISTS:
        kernel32.CloseHandle(handle)
        return None
    return handle


def _wake_running_instance(section: str | None) -> bool:
    try:
        info = json.loads(_lock_file().read_text(encoding="utf-8"))
        query = f"token={info['token']}" + (f"&section={section}" if section else "")
        with urllib.request.urlopen(f"http://127.0.0.1:{int(info['port'])}{SHOW_PATH}?{query}", timeout=3):  # noqa: S310
            return True
    except (OSError, ValueError, KeyError):
        return False


# --------------------------------------------------------- páginas do painel
class _Handler(SimpleHTTPRequestHandler):
    token = ""
    on_show: Any = None

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        pass

    def end_headers(self) -> None:
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        super().end_headers()

    def do_GET(self) -> None:
        if self.path.startswith(SHOW_PATH):
            from urllib.parse import parse_qs, urlsplit

            params = parse_qs(urlsplit(self.path).query)
            if secrets.compare_digest(params.get("token", [""])[0], self.token) and self.on_show:
                self.on_show(params.get("section", [None])[0])
                self.send_response(204)
            else:
                self.send_response(403)
            self.end_headers()
            return
        super().do_GET()


def _start_page_server(on_show: Any) -> tuple[ThreadingHTTPServer, str]:
    token = secrets.token_urlsafe(24)
    handler = type("Handler", (_Handler,), {"token": token, "on_show": staticmethod(on_show)})
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), partial(handler, directory=str(web_dir())))
    threading.Thread(target=httpd.serve_forever, name="paradgma-panel-pages", daemon=True).start()
    port = httpd.server_address[1]
    lock = _lock_file()
    lock.parent.mkdir(parents=True, exist_ok=True)
    lock.write_text(json.dumps({"port": port, "token": token}), encoding="utf-8")
    return httpd, f"http://127.0.0.1:{port}"


MISSING_PAGE = """<!doctype html><meta charset="utf-8"><body style="font-family:Segoe UI;padding:32px;background:#f5f5f6;color:#18181b">
<h2>Painel não encontrado</h2><p>A página do painel não foi compilada. No código-fonte, rode <code>paradgma build</code>
(precisa do Node.js) e abra de novo.</p></body>"""


# ------------------------------------------------------------------- app
class DesktopApp:
    def __init__(self, minimized: bool, section: str | None = None) -> None:
        self.minimized = minimized
        self.section = section
        self.server = ServerController(_configured_port)
        self.api = PanelApi(self.server, on_quit=self.quit)
        self.window: Any = None
        self.tray: Any = None
        self.quitting = False
        self._hinted_tray = False
        self._seen_requests: set[str] = set()

    # janela
    def show(self, section: str | None = None) -> None:
        if self.window is None:
            return
        self.window.show()
        self.window.restore()
        if section in ("server", "pair", "devices", "terminal", "settings"):
            self.window.evaluate_js(
                f"window.dispatchEvent(new CustomEvent('paradgma:desktop', {{detail: {json.dumps(section)}}}))"
            )

    def _on_closing(self) -> bool:
        if self.quitting:
            return True
        self.window.hide()
        if not self._hinted_tray and self.tray is not None:
            self._hinted_tray = True
            self._notify("O Paradgma continua rodando aqui na bandeja. Para encerrar, clique com o botão direito > Sair.")
        return False  # cancela o fechamento: só esconde

    def quit(self) -> None:
        if self.quitting:
            return
        self.quitting = True

        def finish() -> None:
            self.server.stop()
            if self.tray is not None:
                self.tray.stop()
            if self.window is not None:
                self.window.destroy()

        threading.Thread(target=finish, name="paradgma-quit", daemon=True).start()

    # bandeja
    def _notify(self, message: str) -> None:
        try:
            self.tray.notify(message, "Paradgma")
        except Exception:  # noqa: BLE001 (notificação é opcional)
            pass

    def _start_tray(self) -> None:
        import pystray
        from PIL import Image

        menu = pystray.Menu(
            pystray.MenuItem("Abrir o Paradgma", lambda: self.show(), default=True),
            pystray.MenuItem("Gerar código de pareamento", lambda: self.show("pair")),
            pystray.MenuItem("Aparelhos conectados", lambda: self.show("devices")),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(
                "Iniciar com o Windows",
                self._toggle_autostart,
                checked=lambda _: winreg_utils.autostart_enabled(),
                enabled=winreg_utils.autostart_supported(),
            ),
            pystray.MenuItem("Sair", lambda: self.quit()),
        )
        self.tray = pystray.Icon("Paradgma", Image.open(icon_path()), "Paradgma", menu)
        threading.Thread(target=self.tray.run, name="paradgma-tray", daemon=True).start()

    def _toggle_autostart(self) -> None:
        try:
            winreg_utils.set_autostart(not winreg_utils.autostart_enabled())
        except OSError:
            pass

    # vigia: pedidos do terminal e estado do servidor na dica do ícone
    def _watch(self) -> None:
        labels = {"running": "rodando", "starting": "iniciando…", "external": "rodando (fora do painel)",
                  "stopped": "parado"}
        while not self.quitting:
            try:
                for r in terminal_service.pending_requests():
                    if r.device_id not in self._seen_requests:
                        self._seen_requests.add(r.device_id)
                        self._notify(f"{r.device_name} pediu acesso ao terminal remoto. Abra o painel para liberar.")
                for r in access_service.pending_requests():
                    key = f"{r.device_id}:{r.requested_at}"
                    if key not in self._seen_requests:
                        self._seen_requests.add(key)
                        self._notify(f"{r.device_name} pediu para ver a tela, desligar e usar o chat com a IA. Abra o painel, em Aparelhos.")
                if version := self.api._new_update():
                    self._notify(f"A versão {version} do Paradgma está disponível. Abra o painel para baixar.")
                if self.tray is not None:
                    self.tray.title = f"Paradgma: servidor {labels.get(self.server.state(), '')}"
            except Exception:  # noqa: BLE001 (o vigia nunca derruba o painel)
                pass
            time.sleep(3)

    def run(self) -> int:
        import webview

        config_edit.ensure_config()
        refresh_ai_keys_from_registry()
        self.server.start()

        _, base = _start_page_server(lambda section: self.show(section))
        page = web_dir() / "desktop" / "index.html"
        self.window = webview.create_window(
            "PARADGMA",
            url=f"{base}/desktop/#{self.section or ''}" if page.is_file() else None,
            html=None if page.is_file() else MISSING_PAGE,
            js_api=self.api,
            width=1120, height=780, min_size=(860, 620),
            hidden=self.minimized,
            background_color="#f5f5f6",
        )
        self.window.events.closing += self._on_closing
        self._start_tray()
        threading.Thread(target=self._watch, name="paradgma-watch", daemon=True).start()
        webview.start(gui="edgechromium", debug=False)
        # Janela destruída (Sair): garante que o servidor também parou.
        self.quitting = True
        self.server.stop()
        if self.tray is not None:
            self.tray.stop()
        return 0


def run_desktop(minimized: bool = False, section: str | None = None) -> int:
    handle = _acquire_single_instance()
    if handle is None:
        _wake_running_instance(section)
        return 0
    return DesktopApp(minimized, section).run()
