"""Catálogo de programas instalados (docs/pt/arquitetura.md, "App Catalog").

Fonte: atalhos do Menu Iniciar (os mesmos que o usuário vê no Windows).
Terminais e executores de script nunca entram nem podem ser abertos; a checagem
usa o executável real e o nome original gravado nele, não o nome exibido.
"""

from __future__ import annotations

import hashlib
import os
import re
import threading
import time
from dataclasses import dataclass
from pathlib import Path

import psutil

from app.core.config import data_dir
from app.core.db import connect
from app.services import winfiles

CATEGORIES = ("browser", "code_editor", "music", "video", "communication", "game", "office", "other")

# docs/pt/arquitetura.md, "Programas bloqueados". A lista só pode ser ampliada.
BLOCKED_EXES = {
    # Terminais e shells (inclui lançadores que abrem um terminal)
    "cmd.exe", "powershell.exe", "powershell_ise.exe", "pwsh.exe", "windowsterminal.exe", "wt.exe",
    "conhost.exe", "openconsole.exe", "bash.exe", "wsl.exe", "wslhost.exe", "git-bash.exe", "git-cmd.exe",
    "mintty.exe", "ubuntu.exe", "debian.exe", "kali.exe",
    # Executores de script e interpretadores (executam código digitado)
    "wscript.exe", "cscript.exe", "mshta.exe", "rundll32.exe", "python.exe", "pythonw.exe", "py.exe", "pyw.exe",
    "node.exe", "deno.exe", "bun.exe", "perl.exe", "ruby.exe", "irb.exe", "php.exe", "lua.exe",
    # Administração do sistema
    "regedit.exe", "regedt32.exe", "mmc.exe", "msconfig.exe", "control.exe", "taskmgr.exe", "mdsched.exe",
    "recoverydrive.exe", "rstrui.exe", "systemreset.exe", "cleanmgr.exe", "dfrgui.exe", "perfmon.exe",
    "resmon.exe", "eventvwr.exe", "psr.exe", "inetmgr.exe", "iscsicpl.exe", "odbcad32.exe", "msiexec.exe",
    "diskpart.exe", "bcdedit.exe", "systempropertiesadvanced.exe", "usbcheck.exe",
    # Binários do Windows usados para executar ou baixar código (LOLBins)
    "regsvr32.exe", "certutil.exe", "bitsadmin.exe", "msbuild.exe", "installutil.exe", "msdt.exe", "wmic.exe",
    "schtasks.exe", "sc.exe", "netsh.exe", "reg.exe", "forfiles.exe", "pcalua.exe", "cmstp.exe",
}
BLOCKED_EXTENSIONS = {".bat", ".cmd", ".ps1", ".psm1", ".vbs", ".vbe", ".js", ".jse", ".wsf", ".wsh", ".msc",
                      ".hta", ".scr", ".cpl", ".com", ".pif", ".reg", ".msi"}
# Não são programas para abrir pelo celular.
_SKIP_NAME = re.compile(r"uninstall|desinstal|unins\d*|remove|readme|leia-me|help|ajuda|manual|license|licen", re.I)

# Classificação local: palavras inteiras no nome do executável ou do atalho.
_RULES: list[tuple[str, re.Pattern[str]]] = [
    (cat, re.compile(rf"\b(?:{words})\b"))
    for cat, words in (
        ("browser", r"chrome|firefox|msedge|microsoft edge|brave|opera|vivaldi|tor browser|librewolf|waterfox"),
        ("code_editor", r"code|visual studio|devenv|pycharm\w*|intellij|idea64|webstorm\w*|sublime[ _]text|"
                        r"notepad\+\+|cursor|android studio|rider\w*|clion\w*|goland\w*|eclipse"),
        ("music", r"spotify|itunes|deezer|tidal|foobar2000|musicbee|aimp|winamp"),
        ("video", r"vlc|mpc-hc\w*|mpc-be\w*|potplayer\w*|obs\d*|obs studio|netflix|kodi|plex|davinci resolve|"
                  r"premiere|handbrake|mpv"),
        ("communication", r"discord|whatsapp|telegram|teams|ms-teams|slack|zoom|skype|signal|outlook|thunderbird"),
        ("game", r"steam|epic games launcher|epicgameslauncher|battle\.net|riot client|ea app|ubisoft connect|"
                 r"gog galaxy|xbox|minecraft\w*|roblox\w*"),
        ("office", r"winword|excel|powerpnt|onenote|word|powerpoint|libreoffice|soffice|acrobat|notion|obsidian|wps"),
    )
]

CACHE_SECONDS = 300


@dataclass(frozen=True)
class CatalogEntry:
    id: str
    name: str
    shortcut: str
    target: str
    publisher: str | None
    category: str


def clean_text(value: str, limit: int = 80) -> str:
    """Texto de terceiros (nome de programa): sem caracteres de controle e curto."""
    value = re.sub(r"[\t\r\n]", " ", value)
    value = re.sub(r"[\x00-\x1f\x7f\u200b-\u200f\u202a-\u202e\u2066-\u2069]", "", value)
    return re.sub(r"\s+", " ", value).strip()[:limit]


def classify(name: str, target: str) -> str:
    haystack = f"{Path(target).stem} {name}".lower()
    for category, pattern in _RULES:
        if pattern.search(haystack):
            return category
    return "other"


def is_blocked(target: str, original: str | None = None) -> bool:
    path = Path(target)
    if path.suffix.lower() in BLOCKED_EXTENSIONS:
        return True
    if path.name.lower() in BLOCKED_EXES:
        return True
    return bool(original and original.lower() in BLOCKED_EXES)


def start_menu_roots() -> list[Path]:
    roots = []
    for var in ("ProgramData", "APPDATA"):
        base = os.environ.get(var)
        if base:
            roots.append(Path(base) / "Microsoft" / "Windows" / "Start Menu" / "Programs")
    return [r for r in roots if r.is_dir()]


def _app_id(target: str) -> str:
    return hashlib.sha256(target.lower().encode()).hexdigest()[:16]


def scan() -> list[CatalogEntry]:
    entries: dict[str, CatalogEntry] = {}
    for root in start_menu_roots():
        for lnk in sorted(root.rglob("*.lnk")):
            name = clean_text(lnk.stem)
            if not name or _SKIP_NAME.search(name):
                continue
            target = winfiles.resolve_shortcut(lnk)
            if not target or Path(target).suffix.lower() != ".exe" or not Path(target).is_file():
                continue
            if _SKIP_NAME.search(Path(target).stem):
                continue
            if is_blocked(target, winfiles.original_filename(target)):
                continue
            app_id = _app_id(target)
            if app_id in entries:  # mesmo programa com dois atalhos
                continue
            publisher = winfiles.company_name(target)
            entries[app_id] = CatalogEntry(
                id=app_id,
                name=name,
                shortcut=str(lnk),
                target=target,
                publisher=clean_text(publisher) if publisher else None,
                category=classify(name, target),
            )
    return sorted(entries.values(), key=lambda e: e.name.lower())


class Catalog:
    def __init__(self) -> None:
        self._entries: list[CatalogEntry] | None = None
        self._at = 0.0
        self._lock = threading.Lock()

    def entries(self, refresh: bool = False) -> list[CatalogEntry]:
        with self._lock:
            if refresh or self._entries is None or time.monotonic() - self._at > CACHE_SECONDS:
                self._entries = scan()
                self._at = time.monotonic()
            return self._entries

    def get(self, app_id: str) -> CatalogEntry | None:
        return next((e for e in self.entries() if e.id == app_id), None)

    def invalidate(self) -> None:
        with self._lock:
            self._entries = None


catalog = Catalog()


def _overrides() -> dict[str, str]:
    with connect() as db:
        return {r["app_id"]: r["category"] for r in db.execute("SELECT app_id, category FROM app_overrides")}


def _running_exes() -> set[str]:
    running = set()
    for p in psutil.process_iter(["exe"]):
        exe = p.info.get("exe")
        if exe:
            running.add(exe.lower())
    return running


def list_apps() -> list[dict]:
    overrides = _overrides()
    running = _running_exes()
    result = []
    for e in catalog.entries():
        user = overrides.get(e.id)
        result.append({
            "id": e.id,
            "displayName": e.name,
            "publisher": e.publisher,
            "category": user or e.category,
            "categorySource": "user" if user else "local",
            "running": e.target.lower() in running,
            "iconUrl": f"/api/apps/{e.id}/icon",
        })
    return result


def set_category(app_id: str, category: str) -> bool:
    if category not in CATEGORIES or catalog.get(app_id) is None:
        return False
    with connect() as db:
        db.execute(
            "INSERT INTO app_overrides (app_id, category) VALUES (?, ?) "
            "ON CONFLICT(app_id) DO UPDATE SET category = excluded.category",
            (app_id, category),
        )
    return True


def open_app(app_id: str) -> CatalogEntry | None:
    entry = catalog.get(app_id)
    if entry is None:
        return None
    # Confere de novo na hora de abrir: o atalho pode ter mudado desde a leitura.
    target = winfiles.resolve_shortcut(Path(entry.shortcut))
    if not target or Path(target).resolve() != Path(entry.target).resolve():
        catalog.invalidate()
        return None
    if is_blocked(target, winfiles.original_filename(target)):
        return None
    os.startfile(entry.shortcut)  # type: ignore[attr-defined]  # abre como o Menu Iniciar abriria
    return entry


def icon_png(app_id: str) -> bytes | None:
    """Ícone extraído do .exe, guardado em cache no disco (%APPDATA%\\ParadgmaControll\\icons)."""
    if not re.fullmatch(r"[0-9a-f]{16}", app_id):
        return None
    cache = data_dir() / "icons" / f"{app_id}.png"
    if cache.is_file():
        return cache.read_bytes()
    entry = catalog.get(app_id)
    if entry is None:
        return None
    png = winfiles.extract_icon_png(entry.target)
    if png:
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_bytes(png)
    return png
