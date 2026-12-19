"""Linha de comando do ParadgmaControll.

    uv run python -m app                  inicia o servidor (igual a "start")
    uv run python -m app config init      cria o config.toml a partir do exemplo
    uv run python -m app config check     valida o config.toml e mostra o resumo
    uv run python -m app config path      mostra onde fica o config.toml
    uv run python -m app tailscale status mostra se o acesso pela tailnet está pronto
    uv run python -m app tailscale up     publica o servidor com HTTPS na tailnet
    uv run python -m app tailscale down   para de publicar
"""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

from app import __version__
from app.core.config import ConfigError, Settings, config_path, load_settings
from app.main import web_dir
from app.services import tailscale_service
from app.services.tailscale_service import TailscaleError, TailscaleStatus

EXAMPLE = Path(__file__).resolve().parents[1] / "config.example.toml"


def _load() -> Settings:
    try:
        return load_settings()
    except ConfigError as err:
        print(err, file=sys.stderr)
        sys.exit(1)


def _print_tailscale(status: TailscaleStatus) -> None:
    if status.ready:
        print(f"  Tailscale:  pronto → {status.url}")
        return
    print("  Tailscale:  não está pronto")
    for problem in status.problems():
        print(f"    - {problem}")


def cmd_start(_: argparse.Namespace) -> None:
    import uvicorn

    settings = _load()
    net = settings.network
    scheme = "https" if net.mode == "lan" else "http"

    print(f"ParadgmaControll {__version__}")
    print(f"  Config:     {config_path()}" + ("" if config_path().is_file() else " (não existe; usando padrões)"))
    print(f"  Modo:       {net.mode}")
    print(f"  Local:      {scheme}://{net.host}:{net.port}")
    if (web_dir() / "index.html").is_file():
        print(f"  App:        servido em / (de {web_dir()})")
    else:
        print("  App:        não compilado; só a API responde. Use \"npm start\" na raiz do projeto.")
    if net.mode == "tailscale":
        _print_tailscale(tailscale_service.get_status(net.port))
    if not settings.ai.provider:
        print('  Aviso:      [ai] provider vazio; escolha "openai" ou "anthropic" no config.toml.')
    print()

    ssl = {"ssl_certfile": str(net.tls_cert), "ssl_keyfile": str(net.tls_key)} if net.mode == "lan" else {}
    uvicorn.run(
        "app.main:app_factory",
        factory=True,
        host=net.host,
        port=net.port,
        reload=settings.dev.debug,
        # Sem cabeçalho "server: uvicorn" e sem confiar em X-Forwarded-* de qualquer um.
        server_header=False,
        forwarded_allow_ips="127.0.0.1",
        **ssl,
    )


def cmd_config_init(args: argparse.Namespace) -> None:
    target = config_path()
    if target.exists() and not args.force:
        print(f"Já existe: {target}\nUse --force para substituir.", file=sys.stderr)
        sys.exit(1)
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(EXAMPLE, target)
    print(f"Criado: {target}")
    print('Agora defina [ai] provider = "openai" ou "anthropic".')


def cmd_config_check(_: argparse.Namespace) -> None:
    settings = _load()
    exists = config_path().is_file()
    print(f"OK: {config_path()}" + ("" if exists else " (não existe; usando padrões)"))
    print(f"  ai.provider = {settings.ai.provider or '(vazio)'}")
    print(f"  network     = {settings.network.mode} em {settings.network.host}:{settings.network.port}")
    print(f"  dev.debug   = {settings.dev.debug}")


def cmd_config_path(_: argparse.Namespace) -> None:
    print(config_path())


def cmd_tailscale(args: argparse.Namespace) -> None:
    settings = _load()
    port = settings.network.port
    if settings.network.mode != "tailscale" and args.action != "status":
        print(f'O modo de rede é "{settings.network.mode}". Mude para mode = "tailscale" no config.toml.', file=sys.stderr)
        sys.exit(1)
    try:
        if args.action == "up":
            status = tailscale_service.enable_serve(port)
        elif args.action == "down":
            status = tailscale_service.disable_serve(port)
            print("Publicação na tailnet removida." if not status.serving else "Ainda publicado.")
            return
        else:
            status = tailscale_service.get_status(port)
    except TailscaleError as err:
        print(f"Erro: {err}", file=sys.stderr)
        sys.exit(1)
    _print_tailscale(status)
    if status.ready:
        print("  Abra esse endereço no celular (com o Tailscale ligado nele também).")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m app", description="ParadgmaControll")
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command")

    sub.add_parser("start", help="inicia o servidor").set_defaults(func=cmd_start)

    config = sub.add_parser("config", help="config.toml").add_subparsers(dest="action", required=True)
    init = config.add_parser("init", help="cria o config.toml a partir do exemplo")
    init.add_argument("--force", action="store_true", help="substitui o arquivo existente")
    init.set_defaults(func=cmd_config_init)
    config.add_parser("check", help="valida o config.toml").set_defaults(func=cmd_config_check)
    config.add_parser("path", help="mostra o caminho do config.toml").set_defaults(func=cmd_config_path)

    ts = sub.add_parser("tailscale", help="acesso pela tailnet (tailscale serve)")
    ts.add_argument("action", choices=["status", "up", "down"])
    ts.set_defaults(func=cmd_tailscale)
    return parser


def main(argv: list[str] | None = None) -> None:
    args = build_parser().parse_args(argv)
    getattr(args, "func", cmd_start)(args)


if __name__ == "__main__":
    main()
