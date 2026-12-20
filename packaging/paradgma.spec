# Especificação do PyInstaller para o Paradgma.exe (uma pasta, sem console).
# Use o scripts/build_release.py, que compila o app do celular antes.
# -*- mode: python ; coding: utf-8 -*-
import os
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_submodules

ROOT = Path(SPECPATH).parent
API = ROOT / "api"
WEB = ROOT / "app" / "out"
ICON = API / "app" / "desktop" / "assets" / "paradgma.ico"
VERSION_FILE = os.environ.get("PARADGMA_VERSION_FILE")

if not (WEB / "desktop" / "index.html").is_file():
    raise SystemExit("app/out não está compilado: rode scripts/build_release.py")

hidden = [
    *collect_submodules("app"),
    *collect_submodules("uvicorn"),
    "winpty",
    "pycaw.pycaw",
    "comtypes.stream",
    "pystray._win32",
    "webview.platforms.edgechromium",
    "webview.platforms.winforms",
]

a = Analysis(
    [str(ROOT / "packaging" / "entry.py")],
    pathex=[str(API)],
    datas=[
        (str(WEB), "web"),
        (str(API / "config.example.toml"), "."),
        (str(ICON), "app/desktop/assets"),
        # Terminal remoto: o ConPTY do pywinpty abre o shell por estes .exe.
        *collect_data_files("winpty", includes=["*.exe"]),
    ],
    hiddenimports=hidden,
    excludes=["pytest", "httpx2", "IPython", "matplotlib", "numpy.tests"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="Paradgma",
    icon=str(ICON),
    console=False,
    version=VERSION_FILE,
    upx=False,
)
coll = COLLECT(exe, a.binaries, a.datas, name="Paradgma", upx=False)
