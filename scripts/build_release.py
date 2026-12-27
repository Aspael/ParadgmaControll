"""Monta o release do Paradgma para Windows.

    uv run --project api python scripts/build_release.py

Passos:
1. compila o app do celular e o painel do PC (Next.js, modo real) em app/out;
2. gera dist/Paradgma/Paradgma.exe com o PyInstaller (uma pasta, sem console);
3. compacta a versão portátil: release/Paradgma-<versão>-portable.zip;
4. gera o instalador release/Paradgma-<versão>-setup.exe, se o Inno Setup 6.7+
   (ISCC.exe) estiver instalado;
5. compacta a pasta vps/ (alternativa ao Tailscale): release/Paradgma-<versão>-vps.zip;
6. escreve release/SHA256SUMS.txt.

Opções: --skip-web (usa o app/out que já existe), --skip-installer.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
API = ROOT / "api"
APP = ROOT / "app"
PACKAGING = ROOT / "packaging"
BUILD = ROOT / "build"
DIST = ROOT / "dist"
RELEASE = ROOT / "release"


def version() -> str:
    text = (API / "app" / "__init__.py").read_text(encoding="utf-8")
    return text.split('__version__ = "', 1)[1].split('"', 1)[0]


def run(cmd: list[str], cwd: Path, env: dict[str, str] | None = None) -> None:
    print(f"\n> {' '.join(cmd)}  (em {cwd.relative_to(ROOT) if cwd != ROOT else '.'})", flush=True)
    done = subprocess.run(cmd, cwd=cwd, env=env, check=False)
    if done.returncode != 0:
        sys.exit(f"Falhou: {' '.join(cmd)}")


def build_web() -> None:
    npm = shutil.which("npm")
    if not npm:
        sys.exit("O Node.js é necessário para compilar o app: https://nodejs.org/")
    run([npm, "ci"] if (APP / "package-lock.json").is_file() else [npm, "install"], APP)
    run([npm, "run", "build"], APP, {**os.environ, "NEXT_PUBLIC_API_MODE": "live"})


def version_file(ver: str) -> Path:
    """Recurso de versão do .exe (aparece em Propriedades > Detalhes)."""
    parts = [int(p) for p in ver.split(".")[:3]] + [0]
    nums = ", ".join(str(n) for n in (parts + [0, 0, 0])[:4])
    BUILD.mkdir(exist_ok=True)
    path = BUILD / "version_info.txt"
    path.write_text(
        f"""VSVersionInfo(
  ffi=FixedFileInfo(filevers=({nums}), prodvers=({nums}), mask=0x3f, flags=0x0, OS=0x40004,
                    fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[
    StringFileInfo([StringTable('041604b0', [
      StringStruct('CompanyName', 'Paradgma'),
      StringStruct('FileDescription', 'Paradgma: controle o PC pelo celular'),
      StringStruct('FileVersion', '{ver}'),
      StringStruct('InternalName', 'Paradgma'),
      StringStruct('OriginalFilename', 'Paradgma.exe'),
      StringStruct('ProductName', 'Paradgma'),
      StringStruct('ProductVersion', '{ver}')])]),
    VarFileInfo([VarStruct('Translation', [0x0416, 1200])])
  ]
)
""",
        encoding="utf-8",
    )
    return path


def build_exe(ver: str) -> Path:
    env = {**os.environ, "PARADGMA_VERSION_FILE": str(version_file(ver))}
    run(
        [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean",
         "--distpath", str(DIST), "--workpath", str(BUILD / "pyinstaller"), str(PACKAGING / "paradgma.spec")],
        ROOT,
        env,
    )
    exe = DIST / "Paradgma" / "Paradgma.exe"
    if not exe.is_file():
        sys.exit("O PyInstaller não gerou o Paradgma.exe.")
    return exe.parent


def build_zip(folder: Path, ver: str) -> Path:
    target = RELEASE / f"Paradgma-{ver}-portable.zip"
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for file in sorted(folder.rglob("*")):
            if file.is_file():
                zf.write(file, Path("Paradgma") / file.relative_to(folder))
        zf.writestr("Paradgma/LEIA-ME.txt", PORTABLE_README.format(version=ver))
    return target


def build_vps_zip(ver: str) -> Path:
    """Os arquivos que vão para a VPS, só os que estão no Git (nunca um .env ou chaves locais)."""
    listed = subprocess.run(["git", "ls-files", "-z", "vps"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    target = RELEASE / f"Paradgma-{ver}-vps.zip"
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for name in filter(None, listed.split("\0")):
            if not name.endswith(".gitattributes"):
                zf.write(ROOT / name, Path("paradgma") / Path(name).relative_to("vps"))
    return target


PORTABLE_README = """Paradgma {version} (versão portátil)

1. Abra Paradgma.exe. Ele fica no ícone da bandeja (perto do relógio).
2. No painel, siga "Conectar celular".

Configuração: por padrão fica em %APPDATA%\\Paradgma\\config.toml.
Para uma instalação 100% portátil, copie o config.example.toml que está em
_internal para esta pasta com o nome config.toml: o Paradgma passa a usar esse.

Para usar o celular de qualquer lugar, instale o Tailscale
(https://tailscale.com/download) ou use uma VPS sua: Servidor > Conexão.
Documentação: https://github.com/Aspael/ParadgmaControll
"""


def find_iscc() -> str | None:
    found = shutil.which("ISCC") or shutil.which("iscc")
    if found:
        return found
    for base in (os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles"), os.environ.get("LOCALAPPDATA")):
        if not base:
            continue
        for sub in ("Inno Setup 6", "Programs/Inno Setup 6"):
            candidate = Path(base) / sub / "ISCC.exe"
            if candidate.is_file():
                return str(candidate)
    return None


def build_installer(folder: Path, ver: str) -> Path | None:
    iscc = find_iscc()
    if not iscc:
        print("\nInno Setup 6 não encontrado: o instalador não foi gerado (o .zip portátil foi).")
        print("Instale em https://jrsoftware.org/isdl.php ou use o workflow do GitHub Actions.")
        return None
    run(
        [iscc, f"/DAppVersion={ver}", f"/DSourceDir={folder}", f"/DOutputDir={RELEASE}",
         str(PACKAGING / "installer.iss")],
        ROOT,
    )
    return RELEASE / f"Paradgma-{ver}-setup.exe"


def checksums(files: list[Path]) -> Path:
    lines = []
    for f in files:
        digest = hashlib.sha256(f.read_bytes()).hexdigest()
        lines.append(f"{digest}  {f.name}")
    target = RELEASE / "SHA256SUMS.txt"
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return target


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--skip-web", action="store_true", help="usa o app/out que já existe")
    parser.add_argument("--skip-installer", action="store_true", help="não gera o instalador")
    args = parser.parse_args()

    if sys.platform != "win32":
        sys.exit("O release do Paradgma é montado no Windows.")
    ver = version()
    print(f"Paradgma {ver}: montando o release")
    if not args.skip_web:
        build_web()
    folder = build_exe(ver)
    if RELEASE.exists():
        shutil.rmtree(RELEASE)
    RELEASE.mkdir()
    outputs = [build_zip(folder, ver), build_vps_zip(ver)]
    if not args.skip_installer:
        installer = build_installer(folder, ver)
        if installer:
            outputs.append(installer)
    outputs.append(checksums(outputs))
    print("\nPronto:")
    for f in outputs:
        print(f"  {f.relative_to(ROOT)}  ({f.stat().st_size / 1024 / 1024:.1f} MB)")


if __name__ == "__main__":
    main()
