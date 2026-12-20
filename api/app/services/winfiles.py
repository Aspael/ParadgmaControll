"""Leitura de atalhos (.lnk) e de metadados de executáveis no Windows."""

from __future__ import annotations

import ctypes
import os
from ctypes import wintypes
from pathlib import Path


def resolve_shortcut(lnk: Path) -> str | None:
    """Destino real do atalho, ou None. Usa o COM do Windows (WScript.Shell)."""
    try:
        import comtypes
        import comtypes.client

        comtypes.CoInitialize()
        try:
            shell = comtypes.client.CreateObject("WScript.Shell", dynamic=True)
            target = shell.CreateShortcut(str(lnk)).TargetPath
        finally:
            comtypes.CoUninitialize()
    except (OSError, ImportError, AttributeError):
        return None
    return str(target) if target else None


def _version_string(path: str, field: str) -> str | None:
    if os.name != "nt":
        return None
    version = ctypes.windll.version
    size = version.GetFileVersionInfoSizeW(path, None)
    if not size:
        return None
    buf = ctypes.create_string_buffer(size)
    if not version.GetFileVersionInfoW(path, 0, size, buf):
        return None
    ptr, length = ctypes.c_void_p(), wintypes.UINT()
    if not version.VerQueryValueW(buf, r"\VarFileInfo\Translation", ctypes.byref(ptr), ctypes.byref(length)):
        return None
    if length.value < 4:
        return None
    lang, codepage = ctypes.cast(ptr, ctypes.POINTER(ctypes.c_ushort * 2)).contents
    key = rf"\StringFileInfo\{lang:04x}{codepage:04x}\{field}"
    if not version.VerQueryValueW(buf, key, ctypes.byref(ptr), ctypes.byref(length)) or not length.value:
        return None
    return ctypes.wstring_at(ptr, length.value).rstrip("\x00").strip() or None


def original_filename(exe: str) -> str | None:
    """Nome original gravado no executável (pega cópias renomeadas, ex.: cmd.exe → app.exe)."""
    name = _version_string(exe, "OriginalFilename")
    if not name:
        return None
    name = name.lower()
    return name[:-4] if name.endswith(".mui") else name


def company_name(exe: str) -> str | None:
    return _version_string(exe, "CompanyName")


# --- Ícones -------------------------------------------------------------------

class _BitmapInfoHeader(ctypes.Structure):
    _fields_ = [
        ("biSize", wintypes.DWORD), ("biWidth", wintypes.LONG), ("biHeight", wintypes.LONG),
        ("biPlanes", wintypes.WORD), ("biBitCount", wintypes.WORD), ("biCompression", wintypes.DWORD),
        ("biSizeImage", wintypes.DWORD), ("biXPelsPerMeter", wintypes.LONG), ("biYPelsPerMeter", wintypes.LONG),
        ("biClrUsed", wintypes.DWORD), ("biClrImportant", wintypes.DWORD),
    ]


def extract_icon_png(exe: str, size: int = 64) -> bytes | None:
    """Ícone do executável como PNG (com transparência), ou None."""
    if os.name != "nt":
        return None
    import io

    from PIL import Image

    user32, gdi32 = ctypes.windll.user32, ctypes.windll.gdi32
    user32.PrivateExtractIconsW.argtypes = [
        wintypes.LPCWSTR, ctypes.c_int, ctypes.c_int, ctypes.c_int,
        ctypes.POINTER(wintypes.HICON), ctypes.POINTER(wintypes.UINT), wintypes.UINT, wintypes.UINT,
    ]
    user32.DrawIconEx.argtypes = [
        wintypes.HDC, ctypes.c_int, ctypes.c_int, wintypes.HICON, ctypes.c_int, ctypes.c_int,
        wintypes.UINT, wintypes.HBRUSH, wintypes.UINT,
    ]
    user32.DestroyIcon.argtypes = [wintypes.HICON]
    gdi32.CreateDIBSection.argtypes = [
        wintypes.HDC, ctypes.c_void_p, wintypes.UINT, ctypes.POINTER(ctypes.c_void_p), wintypes.HANDLE, wintypes.DWORD,
    ]
    gdi32.CreateDIBSection.restype = wintypes.HBITMAP
    gdi32.CreateCompatibleDC.restype = wintypes.HDC
    gdi32.SelectObject.argtypes = [wintypes.HDC, wintypes.HGDIOBJ]
    gdi32.SelectObject.restype = wintypes.HGDIOBJ
    gdi32.DeleteObject.argtypes = [wintypes.HGDIOBJ]
    gdi32.DeleteDC.argtypes = [wintypes.HDC]

    hicon = wintypes.HICON()
    icon_id = wintypes.UINT()
    if user32.PrivateExtractIconsW(exe, 0, size, size, ctypes.byref(hicon), ctypes.byref(icon_id), 1, 0) != 1:
        return None
    if not hicon:
        return None

    header = _BitmapInfoHeader(
        biSize=ctypes.sizeof(_BitmapInfoHeader), biWidth=size, biHeight=-size,  # negativo = de cima para baixo
        biPlanes=1, biBitCount=32, biCompression=0,
    )
    bits = ctypes.c_void_p()
    hdc = gdi32.CreateCompatibleDC(None)
    hbmp = gdi32.CreateDIBSection(hdc, ctypes.byref(header), 0, ctypes.byref(bits), None, 0)
    try:
        if not hbmp or not bits:
            return None
        old = gdi32.SelectObject(hdc, hbmp)
        user32.DrawIconEx(hdc, 0, 0, hicon, size, size, 0, None, 0x0003)  # DI_NORMAL
        gdi32.SelectObject(hdc, old)
        raw = ctypes.string_at(bits, size * size * 4)
    finally:
        if hbmp:
            gdi32.DeleteObject(hbmp)
        gdi32.DeleteDC(hdc)
        user32.DestroyIcon(hicon)

    img = Image.frombuffer("RGBA", (size, size), raw, "raw", "BGRA", 0, 1)
    if img.getchannel("A").getextrema() == (0, 0):  # ícone antigo sem canal alfa
        img = img.convert("RGB").convert("RGBA")
    out = io.BytesIO()
    img.save(out, "PNG", optimize=True)
    return out.getvalue()
