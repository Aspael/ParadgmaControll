"""Desenha as imagens do instalador em packaging/installer (Chrome ou Edge).

    uv run --project api --extra desktop python scripts/build_installer_art.py

Só é preciso rodar ao mudar a arte ou os prints de docs/assets/telas: os PNGs
ficam no repositório, então o release não depende do navegador. Cada imagem sai
em 100, 150 e 200%, e o instalador escolhe a certa para a escala da tela.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SCREENS = ROOT / "docs" / "assets" / "telas"
OUT = ROOT / "packaging" / "installer"
SCALES = (100, 150, 200)
ART_W, ART_H = 236, 404  # coluna da esquerda (a mesma medida do installer.iss)
ICON = 34

# Traços de app/src/components/ui/Icon.tsx.
ICONS = {
    "saude": "M3 12h4l3-8 4 16 3-8h4",
    "programas": "M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4zM14 14h6v6h-6z",
    "tela": "M3 4h18v12H3zM8 20h8M12 16v4",
    "ia": "M4 5h16v11H9l-5 4V5Z",
    "comandos": "M12 3v9M6.5 6.5a8 8 0 1 0 11 0",
    "seguro": "M6 11h12v9H6zM8.5 11V8a3.5 3.5 0 0 1 7 0v3",
}
# Slide -> print do app.
SLIDES = {
    "saude": "02-metricas",
    "programas": "05-programas",
    "tela": "08-ver-tela",
    "ia": "10-integracoes",
    "comandos": "06-ferramentas",
    "seguro": "04-parar",
}

LOGO = """<svg class="logo" viewBox="0 0 256 256"><rect x="8" y="8" width="240" height="240" rx="56" fill="#fff"/>
<path d="M84 196V60h58a40 40 0 0 1 0 80h-30v56Z" fill="none" stroke="#ea580c" stroke-width="28" stroke-linejoin="round"/>
<circle cx="176" cy="188" r="16" fill="#ea580c"/></svg>"""

CSS = f"""
*{{box-sizing:border-box;margin:0}} body{{background:transparent;font-family:"Segoe UI",sans-serif}}
.art{{position:absolute;top:0;width:{ART_W}px;height:{ART_H}px;overflow:hidden;
  background:linear-gradient(160deg,#fb923c,#ea580c 48%,#b93a0a)}}
.art::before,.art::after{{content:"";position:absolute;border-radius:50%;background:#fff;opacity:.09}}
.art::before{{width:230px;height:230px;right:-96px;top:-86px}}
.art::after{{width:190px;height:190px;left:-92px;bottom:-62px}}
.brand{{position:absolute;left:24px;top:24px;display:flex;align-items:center;gap:10px;color:#fff;
  font-size:19px;font-weight:700;letter-spacing:-.3px;z-index:2}}
.logo{{width:32px;height:32px}}
.head{{position:absolute;top:{ART_H + 6}px;width:58px;height:58px;padding:10px}} .head svg{{width:38px;height:38px}}
.phone{{position:absolute;left:33px;width:170px;height:326px;border-radius:26px;background:#2a1d14;padding:6px;z-index:1;
  box-shadow:0 16px 34px rgba(70,20,0,.42)}}
.phone div{{width:100%;height:100%;border-radius:20px;overflow:hidden;background:#fffaf5}}
.phone img{{width:158px;display:block}}
.face{{position:absolute;left:18px;top:112px;width:200px;overflow:visible;z-index:1;filter:drop-shadow(0 14px 20px rgba(70,20,0,.35))}}
.ico{{position:absolute;top:{ART_H + 20}px;width:{ICON}px;height:{ICON}px;border-radius:9px;
  background:linear-gradient(135deg,#f97316,#c2410c);display:grid;place-items:center}}
.ico svg{{width:19px;height:19px;fill:none;stroke:#fff;stroke-width:1.9;stroke-linecap:round;stroke-linejoin:round}}
"""

# Logo laranja do cabeçalho das páginas internas (58x58, com respiro).
HEADER = 58
HEADER_LOGO = LOGO.replace("#fff", "#tmp").replace("#ea580c", "#fff").replace("#tmp", "#ea580c")

BRAND = f'<div class="brand">{LOGO}Paradgma</div>'


def phone(screen: str, top: int) -> str:
    src = (SCREENS / f"{screen}.webp").as_uri()
    return f'<div class="phone" style="top:{top}px"><div><img src="{src}"></div></div>'


def monitor(mouth: str, eyes: str, extra: str) -> str:
    return f"""<svg class="face" viewBox="0 0 200 200" fill="none" stroke-linecap="round" stroke-linejoin="round">
<path d="M82 140h36l5 26H77z" fill="#ffd9bd"/><rect x="58" y="162" width="84" height="11" rx="5.5" fill="#fff"/>
<rect x="18" y="24" width="164" height="120" rx="18" fill="#fff"/><rect x="28" y="34" width="144" height="100" rx="11" fill="#fff1e6"/>
<g stroke="#2a1d14" stroke-width="6">{eyes}{mouth}</g>
<g fill="#fdba74"><circle cx="54" cy="94" r="8"/><circle cx="146" cy="94" r="8"/></g>{extra}</svg>"""


WAVE = """<g transform="rotate(16 166 142)"><rect x="146" y="106" width="42" height="74" rx="9" fill="#2a1d14"/>
<rect x="150.5" y="111" width="33" height="64" rx="5" fill="#fff"/>
<path d="M167 153c-7-5-11-9-11-14a5.5 5.5 0 0 1 11-2 5.5 5.5 0 0 1 11 2c0 5-4 9-11 14z" fill="#ea580c"/></g>
<g stroke="#fff" stroke-width="4"><path d="M190 92q9 6 11 17"/><path d="M144 176q-8-4-11-12"/></g>"""

ARTS = {
    "boas-vindas": BRAND + phone("06-ferramentas", 92),
    "pronto": BRAND + monitor('<path d="M80 92q20 24 40 0"/>', '<path d="M72 76v6M128 76v6"/>', """
<circle cx="164" cy="142" r="25" fill="#16a34a" stroke="#fff" stroke-width="5"/>
<path d="M153 142l8 8 14-15" stroke="#fff" stroke-width="6"/>"""),
    "desinstalar": BRAND + monitor('<path d="M88 104q12-8 24 0"/>', '<path d="M72 76v6M128 76v6"/>', ""),
    "ate-a-proxima": BRAND + monitor('<path d="M80 92q20 24 40 0"/>',
                                     '<path d="M64 82q8-10 16 0M120 82q8-10 16 0"/>', WAVE),
    **{f"slide-{name}": phone(screen, 39) for name, screen in SLIDES.items()},
}


def sheet() -> tuple[str, dict[str, tuple[int, int, int, int]]]:
    """Página com todas as imagens lado a lado e o retângulo de cada uma."""
    boxes: dict[str, tuple[int, int, int, int]] = {}
    body = []
    for i, (name, inner) in enumerate(ARTS.items()):
        x = i * (ART_W + 20)
        boxes[name] = (x, 0, ART_W, ART_H)
        body.append(f'<div class="art" style="left:{x}px">{inner}</div>')
    for i, (name, path) in enumerate(ICONS.items()):
        x = i * (ICON + 20)
        boxes[f"icone-{name}"] = (x, ART_H + 20, ICON, ICON)
        body.append(f'<div class="ico" style="left:{x}px"><svg viewBox="0 0 24 24"><path d="{path}"/></svg></div>')
    x = len(ICONS) * (ICON + 20)
    boxes["logo"] = (x, ART_H + 6, HEADER, HEADER)
    body.append(f'<div class="head" style="left:{x}px">{HEADER_LOGO}</div>')
    return f'<!doctype html><meta charset="utf-8"><style>{CSS}</style>{"".join(body)}', boxes


def find_browser() -> str:
    for name in ("chrome", "msedge"):
        if found := shutil.which(name):
            return found
    for base in (os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)"), os.environ.get("LOCALAPPDATA")):
        for sub in ("Google/Chrome/Application/chrome.exe", "Microsoft/Edge/Application/msedge.exe"):
            if base and (Path(base) / sub).is_file():
                return str(Path(base) / sub)
    sys.exit("Chrome ou Edge não encontrado.")


def render(browser: str, tmp: Path, page: Path, boxes: dict[str, tuple[int, int, int, int]], scale: int) -> None:
    shot = tmp / f"{scale}.png"
    width = len(ARTS) * (ART_W + 20)
    subprocess.run(
        [browser, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--allow-file-access-from-files",
         f"--user-data-dir={tmp / f'perfil-{scale}'}", "--no-first-run", "--default-background-color=00000000",
         f"--force-device-scale-factor={scale / 100}", f"--window-size={width},{ART_H + HEADER + 20}",
         f"--screenshot={shot}", page.as_uri()],
        check=True, capture_output=True, timeout=60,
    )
    with Image.open(shot) as im:
        for name, (x, y, w, h) in boxes.items():
            part = im.crop(tuple(round(v * scale / 100) for v in (x, y, x + w, y + h)))
            if name in ARTS:
                part = part.convert("RGB")
            part.save(OUT / f"{name}-{scale}.png", compress_level=9)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    html, boxes = sheet()
    browser = find_browser()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        tmp = Path(folder)
        page = tmp / "arte.html"
        page.write_text(html, encoding="utf-8")
        with ThreadPoolExecutor() as pool:
            list(pool.map(lambda s: render(browser, tmp, page, boxes, s), SCALES))
    print(f"{len(boxes) * len(SCALES)} imagens em {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
