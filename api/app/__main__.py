"""Linha de comando do ParadgmaControll.

    uv run python -m app                  inicia o servidor (igual a "start")
    uv run python -m app config init      recria o api/config.toml a partir do exemplo (--force)
    uv run python -m app config check     valida o config.toml e mostra o resumo
    uv run python -m app config path      mostra onde fica o config.toml
    uv run python -m app tailscale status mostra se o acesso pela tailnet está pronto
    uv run python -m app tailscale up     publica o servidor com HTTPS na tailnet
    uv run python -m app tailscale down   para de publicar
    uv run python -m app pair             gera o código para parear um aparelho
    uv run python -m app devices          lista os aparelhos pareados
    uv run python -m app devices revoke ID  remove um aparelho
"""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

from app import __version__
from app.core.config import (
    AI_KEY_VARS,
    EXAMPLE_PATH,
    ConfigError,
    Settings,
    ai_key_configured,
    config_path,
    load_settings,
)
from app.main import web_dir
from app.services import auth_service, tailscale_service
from app.services.tailscale_service import TailscaleError, TailscaleStatus

EXAMPLE = EXAMPLE_PATH


def ensure_config() -> None:
    """Na primeira vez, cria o config.toml a partir do config.example.toml."""
    target = config_path()
    if not target.exists() and EXAMPLE.is_file():
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(EXAMPLE, target)
        print(f"Criado {target} a partir do config.example.toml.")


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


def _server_running(port: int) -> bool:
    import urllib.request

    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=3) as r:  # noqa: S310
            return r.status == 200
    except OSError:
        return False


def cmd_start(_: argparse.Namespace) -> None:
    import uvicorn

    ensure_config()
    settings = _load()
    net = settings.network
    scheme = "https" if net.mode == "lan" else "http"

    print(f"ParadgmaControll {__version__}")
    print(f"  Config:     {config_path()}")
    print(f"  Modo:       {net.mode}")
    print(f"  Local:      {scheme}://{net.host}:{net.port}")
    if (web_dir() / "index.html").is_file():
        print(f"  App:        servido em / (de {web_dir()})")
    else:
        print("  App:        não compilado; só a API responde. Use \"npm start\" na raiz do projeto.")
    if net.mode == "tailscale":
        _print_tailscale(tailscale_service.get_status(net.port))
    if net.public_url:
        print(f"  Endereço:   {net.public_url}")
    if not settings.ai.provider:
        print('  Aviso:      provedor de IA vazio; defina [ai] provider no config.toml (openai ou anthropic).')
    elif not ai_key_configured(settings.ai.provider):
        print(f"  Aviso:      falta a chave da IA na variável de ambiente {AI_KEY_VARS[settings.ai.provider]}.")
    else:
        print(f"  IA:         {settings.ai.provider} (chave configurada)")  # nunca mostra a chave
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


def cmd_config_ports(_: argparse.Namespace) -> None:
    """Usado pelo scripts/run.mjs: "porta_da_api porta_do_app"."""
    ensure_config()
    settings = _load()
    print(settings.network.port, settings.dev.app_port)


def cmd_config_check(_: argparse.Namespace) -> None:
    settings = _load()
    exists = config_path().is_file()
    print(f"OK: {config_path()}" + ("" if exists else " (não existe; usando padrões)"))
    print(f"  ai.provider = {settings.ai.provider or '(vazio)'}")
    if settings.ai.provider:
        print(f"  chave da IA = {'configurada' if ai_key_configured(settings.ai.provider) else 'FALTANDO'}")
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
    if not status.ready:
        return
    if _server_running(port):
        print("  Servidor:   rodando")
        print("  Abra esse endereço no celular (com o Tailscale ligado nele também).")
    else:
        print(f"  Servidor:   NÃO está rodando na porta {port} — o endereço vai dar erro 502.")
        print("              Inicie com \"npm start\" na raiz do projeto.")


def cmd_pair(_: argparse.Namespace) -> None:
    settings = _load()
    minutes = settings.auth.pairing_code_minutes
    code, _expires = auth_service.create_pairing_code(minutes)
    port = settings.network.port
    if settings.network.public_url:
        url = settings.network.public_url
    elif settings.network.mode == "tailscale":
        status = tailscale_service.get_status(port)
        url = status.url if status.ready else None
    elif settings.network.mode == "lan":
        url = f"https://{settings.network.host}:{port}"
    else:
        url = f"http://127.0.0.1:{port}"
    print()
    print(f"  Código de pareamento:  {code[:4]} {code[4:]}")
    print(f"  Vale por {minutes} minutos e só pode ser usado uma vez.")
    print()
    if url:
        print(f"  No aparelho, abra {url}/pair/ e digite o código.")
    else:
        print("  O acesso pela tailnet ainda não está pronto: rode \"python -m app tailscale status\".")
    print()


def cmd_devices(args: argparse.Namespace) -> None:
    if args.action == "revoke":
        if not args.id:
            print("Informe o ID: python -m app devices revoke <id>", file=sys.stderr)
            sys.exit(1)
        if not auth_service.revoke(args.id):
            print(f"Aparelho {args.id} não encontrado.", file=sys.stderr)
            sys.exit(1)
        print(f"Aparelho {args.id} removido. Ele precisará parear de novo.")
        return
    devices = auth_service.list_devices()
    if not devices:
        print("Nenhum aparelho pareado. Use: python -m app pair")
        return
    for d in devices:
        print(f"  {d.id}  {d.name:<36}  visto em {d.last_seen_at}")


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
    config.add_parser("ports", help="mostra as portas da API e do app").set_defaults(func=cmd_config_ports)
    config.add_parser("path", help="mostra o caminho do config.toml").set_defaults(func=cmd_config_path)

    ts = sub.add_parser("tailscale", help="acesso pela tailnet (tailscale serve)")
    ts.add_argument("action", choices=["status", "up", "down"])
    ts.set_defaults(func=cmd_tailscale)

    sub.add_parser("pair", help="gera o código para parear um aparelho").set_defaults(func=cmd_pair)
    dev = sub.add_parser("devices", help="aparelhos pareados")
    dev.add_argument("action", nargs="?", choices=["list", "revoke"], default="list")
    dev.add_argument("id", nargs="?")
    dev.set_defaults(func=cmd_devices)
    return parser


def main(argv: list[str] | None = None) -> None:
    args = build_parser().parse_args(argv)
    getattr(args, "func", cmd_start)(args)


if __name__ == "__main__":
    main()
