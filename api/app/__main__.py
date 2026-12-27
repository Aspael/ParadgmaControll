"""Linha de comando do Paradgma: o comando `paradgma`.

    paradgma start               inicia o servidor (compila o app na 1ª vez; reinicia sozinho se cair)
    paradgma start --no-restart  inicia sem o reinício automático
    paradgma build               recompila o app do celular (precisa do Node.js)
    paradgma pair                gera o código de pareamento (apelido: generate)
    paradgma devices             lista os aparelhos pareados
    paradgma devices revoke ID   remove um aparelho
    paradgma remote access       aparelhos liberados para ver tela, capturar e desligar
    paradgma remote access authorize [ID]
                                 gera o código que libera o aparelho que pediu
    paradgma remote access revoke [ID]
                                 tira a liberação (sem ID, de todos)
    paradgma remote terminal     mostra se o terminal remoto está ativo e quem pediu acesso
    paradgma remote terminal authorize [ID]
                                 gera a senha que libera o terminal no aparelho que pediu
    paradgma remote terminal close
                                 encerra todos os terminais remotos abertos
    paradgma tailscale status    mostra se o acesso pela tailnet está pronto
    paradgma tailscale up        publica o servidor com HTTPS na tailnet
    paradgma tailscale down      para de publicar
    paradgma vps status          mostra se o acesso pela sua VPS está pronto (alternativa ao Tailscale)
    paradgma ntfy test           envia um aviso de teste para o celular
    paradgma config check        valida o api/config.toml
    paradgma config init --force recria o api/config.toml a partir do modelo
    paradgma config path         mostra onde fica o config.toml
    paradgma desktop             abre o painel do PC com ícone na bandeja (é o que o Paradgma.exe abre)

Instalação do comando (uma vez, na pasta api/):  uv tool install --editable .
Sem instalar: uv run paradgma ...  (ou uv run python -m app ...)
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
    data_dir,
    is_frozen,
    load_settings,
)
from app.main import web_dir
from app.services import access_service, auth_service, ntfy_service, tailscale_service, terminal_service, vps_service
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
    else:
        print("  Tailscale:  não está pronto")
        for problem in status.problems():
            print(f"    - {problem}")
    for warning in status.warnings():
        print(f"    ! {warning}")


def _print_vps(status: vps_service.VpsStatus) -> None:
    if status.ready:
        print(f"  VPS:        pronta → {status.url}")
    else:
        print(f"  VPS:        não está pronta\n    - {status.problem}")


def _server_running(port: int) -> bool:
    import urllib.request

    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=3) as r:  # noqa: S310
            return r.status == 200
    except OSError:
        return False


APP_DIR = Path(__file__).resolve().parents[2] / "app"


def build_app() -> bool:
    """Compila o app do celular (Next.js) com o Node.js. True se deu certo."""
    import os
    import subprocess

    npm = shutil.which("npm")
    if not npm:
        print("O Node.js é necessário para compilar o app do celular: instale em https://nodejs.org/", file=sys.stderr)
        return False
    if not APP_DIR.is_dir():
        print(f"Pasta do app não encontrada: {APP_DIR}", file=sys.stderr)
        return False
    if not (APP_DIR / "node_modules" / "aspael-neurix").is_dir():  # última dependência adicionada
        print("Instalando as dependências do app (npm install)...")
        if subprocess.run([npm, "install"], cwd=APP_DIR).returncode != 0:
            return False
    print("Compilando o app do celular (npm run build)...")
    env = {**os.environ, "NEXT_PUBLIC_API_MODE": "live"}
    return subprocess.run([npm, "run", "build"], cwd=APP_DIR, env=env).returncode == 0


def cmd_build(_: argparse.Namespace) -> None:
    if not build_app():
        sys.exit(1)
    print("App compilado. Inicie com: paradgma start")


def cmd_start(args: argparse.Namespace) -> None:
    if not (web_dir() / "index.html").is_file() and not is_frozen() and not build_app():
        print("Continuando só com a API (o app do celular não foi compilado).", file=sys.stderr)
    ensure_config()
    settings = _load()
    net = settings.network
    scheme = "https" if net.mode == "lan" else "http"

    print(f"Paradgma {__version__}")
    print(f"  Config:     {config_path()}")
    print(f"  Modo:       {net.mode}")
    print(f"  Local:      {scheme}://{net.host}:{net.port}")
    if (web_dir() / "index.html").is_file():
        print(f"  App:        servido em / (de {web_dir()})")
    else:
        print("  App:        não compilado; só a API responde. Rode \"paradgma build\" (precisa do Node.js).")
    if net.mode == "tailscale":
        _print_tailscale(tailscale_service.get_status(net.port))
    if net.mode == "vps":
        print('  VPS:        confira com "paradgma vps status" depois que o servidor iniciar')
    if net.public_url:
        print(f"  Endereço:   {net.public_url}")
    if settings.terminal.enabled:
        print(f"  Terminal:   remoto ATIVO ({settings.terminal.shell}); cada acesso exige \"paradgma remote terminal authorize\"")
    if not settings.ai.provider:
        print('  Aviso:      provedor de IA vazio; defina [ai] provider no config.toml (openai ou anthropic).')
    elif not ai_key_configured(settings.ai.provider):
        print(f"  Aviso:      falta a chave da IA na variável de ambiente {AI_KEY_VARS[settings.ai.provider]}.")
    else:
        print(f"  IA:         {settings.ai.provider} (chave configurada)")  # nunca mostra a chave

    if _server_running(net.port):
        print(f"\nO Paradgma já está rodando na porta {net.port}.", file=sys.stderr)
        sys.exit(1)
    if getattr(args, "no_restart", False) or settings.dev.debug:
        # debug usa o recarregamento do uvicorn, que já tem o próprio vigia
        print()
        serve(settings)
        return
    print("  Reinício:   automático se a API cair ou travar (Ctrl+C encerra)")
    print()
    sys.exit(supervise(net.port))


def supervise(port: int) -> int:
    from datetime import datetime

    from app.supervisor import Policy, Supervisor

    log_file = data_dir() / "logs" / "supervisor.log"
    log_file.parent.mkdir(parents=True, exist_ok=True)

    def log(message: str) -> None:
        line = f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {message}"
        print(f"\n  Supervisor: {line}", flush=True)
        with log_file.open("a", encoding="utf-8") as fh:
            fh.write(line + "\n")

    policy = Policy(health_url=f"http://127.0.0.1:{port}/api/health")
    from app.procs import self_command

    return Supervisor(self_command("serve"), policy, log=log).run()


def cmd_serve(_: argparse.Namespace) -> None:
    serve(_load())


def serve(settings) -> None:  # noqa: ANN001
    import uvicorn

    net = settings.network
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
        # O painel do modo Ant deixa uma conexão aberta (SSE): não espera por ela para fechar.
        timeout_graceful_shutdown=3,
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
        print("              Inicie com \"paradgma start\".")


def cmd_vps(_: argparse.Namespace) -> None:
    net = _load().network
    if net.mode != "vps":
        print(f'O modo de rede é "{net.mode}". Para usar a sua VPS, veja docs/pt/vps.md.', file=sys.stderr)
        sys.exit(1)
    if not _server_running(net.port):
        print("  Servidor:   NÃO está rodando. Inicie com \"paradgma start\".")
    status = vps_service.get_status(net)
    _print_vps(status)
    if not status.ready:
        sys.exit(1)
    print("  Abra esse endereço no celular, com o WireGuard ligado.")


def cmd_ntfy(_: argparse.Namespace) -> None:
    try:
        ntfy_service.send("Paradgma", "Os avisos estão funcionando.")
    except ntfy_service.NtfyError as err:
        print(f"Erro: {err}", file=sys.stderr)
        sys.exit(1)
    print("Aviso enviado. Veja o app do ntfy no celular.")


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
        print("  O acesso pela tailnet ainda não está pronto: rode \"paradgma tailscale status\".")
    print()


def cmd_db(args: argparse.Namespace) -> None:
    from datetime import datetime

    from app import dbkit
    from app.core import db

    settings = _load()
    try:
        current = db.database()
        if args.action == "status":
            with current.connect() as conn:
                conn.execute("SELECT 1")
            print(f"OK: {current.label}")
            return
        if not settings.database.url:
            print("Coloque antes o endereço do Postgres em [database] url, no config.toml.", file=sys.stderr)
            sys.exit(1)
        if _server_running(settings.network.port):
            print("Feche o Paradgma antes: uma cópia com ele aberto perderia o que mudar no meio.", file=sys.stderr)
            sys.exit(1)
        file = Path(db.sqlite_file())
        if args.action == "to-postgres":
            if not file.is_file():
                print(f"Não há banco SQLite em {file}.", file=sys.stderr)
                sys.exit(1)
            copied = dbkit.copy(dbkit.open_database(file, db.SCHEMA), current)
        else:
            # Escreve num arquivo novo e só troca no fim: um erro no meio não estraga o atual.
            fresh = file.with_name("paradgma.novo.db")
            fresh.unlink(missing_ok=True)
            copied = dbkit.copy(current, dbkit.open_database(fresh, db.SCHEMA))
            if file.exists():
                backup = file.with_name(f"paradgma.{datetime.now():%Y%m%d-%H%M%S}.db")
                file.rename(backup)
                print(f"O SQLite antigo ficou guardado em {backup}")
            fresh.rename(file)
    except dbkit.DatabaseError as err:
        print(f"Banco: {err}", file=sys.stderr)
        sys.exit(1)
    print(f"{sum(copied.values())} linhas copiadas, em {sum(1 for n in copied.values() if n)} tabelas.")
    if args.action == "to-postgres":
        print(f"O Paradgma já usa o Postgres. O arquivo {file} não foi mexido.")
    else:
        print('Agora deixe [database] url = "" no config.toml para voltar ao SQLite.')


def cmd_devices(args: argparse.Namespace) -> None:
    if args.action == "revoke":
        if not args.id:
            print("Informe o ID: paradgma devices revoke <id>", file=sys.stderr)
            sys.exit(1)
        if not auth_service.revoke(args.id):
            print(f"Aparelho {args.id} não encontrado.", file=sys.stderr)
            sys.exit(1)
        print(f"Aparelho {args.id} removido. Ele precisará parear de novo.")
        return
    devices = auth_service.list_devices()
    if not devices:
        print("Nenhum aparelho pareado. Use: paradgma pair")
        return
    for d in devices:
        print(f"  {d.id}  {d.name:<36}  visto em {d.last_seen_at}")


TERMINAL_DISABLED = (
    "O terminal remoto está desativado (padrão). Para ativar, coloque no api/config.toml:\n\n"
    "    [terminal]\n    enabled = true\n\n"
    "e reinicie o Paradgma (paradgma start). Atenção: quem tiver a senha controla o PC pelo terminal."
)


def _when(value: str) -> str:
    from app.core.db import now, parse_iso

    seconds = int((now() - parse_iso(value)).total_seconds())
    return "agora" if seconds < 60 else f"há {seconds // 60} min"


def cmd_remote_terminal(args: argparse.Namespace) -> None:
    settings = _load()
    cfg = settings.terminal
    if args.action == "close":
        terminal_service.request_close_all()
        print("Todos os terminais remotos serão encerrados em até 2 segundos. Pedidos e senhas pendentes foram cancelados.")
        return
    if not cfg.enabled:
        print(TERMINAL_DISABLED, file=sys.stderr if args.action == "authorize" else sys.stdout)
        if args.action == "authorize":
            sys.exit(1)
        return

    requests = terminal_service.pending_requests()
    if args.action == "status":
        print(f"  Terminal remoto: ativo ({cfg.shell}; até {cfg.session_minutes} min por sessão, {cfg.idle_minutes} min parado)")
        if not requests:
            print("  Nenhum pedido de acesso. No celular: Ferramentas > Terminal > Pedir acesso.")
        for r in requests:
            print(f"  Pedido: {r.device_id}  {r.device_name:<36}  {_when(r.requested_at)}")
        if requests:
            print("  Para liberar: paradgma remote terminal authorize")
        return

    # authorize
    if args.id:
        chosen = next((r for r in requests if r.device_id == args.id), None)
        if chosen is None:
            print(f"Nenhum pedido de acesso do aparelho {args.id}. Veja: paradgma remote terminal", file=sys.stderr)
            sys.exit(1)
    elif len(requests) == 1:
        chosen = requests[0]
    elif not requests:
        print(
            "Nenhum pedido de acesso pendente. Primeiro, no celular: Ferramentas > Terminal > Pedir acesso.",
            file=sys.stderr,
        )
        sys.exit(1)
    else:
        print("Mais de um aparelho pediu acesso. Escolha pelo ID:", file=sys.stderr)
        for r in requests:
            print(f"  paradgma remote terminal authorize {r.device_id}   ({r.device_name}, {_when(r.requested_at)})", file=sys.stderr)
        sys.exit(1)

    code, _expires = terminal_service.create_code(chosen.device_id, cfg.code_minutes)
    print()
    print(f'  Senha do terminal remoto para "{chosen.device_name}":  {code[:4]} {code[4:]}')
    print(f"  Vale por {cfg.code_minutes} minutos, só uma vez e só nesse aparelho.")
    print(f"  Ela abre o {cfg.shell} deste PC no celular: só autorize se foi você quem pediu.")
    print()


def cmd_remote_access(args: argparse.Namespace) -> None:
    cfg = _load().access
    primary = access_service.primary()
    grants = [g for g in access_service.grants() if primary is None or g.device_id != primary.device_id]
    if primary:
        grants.insert(0, primary)
    requests = access_service.pending_requests()
    if args.action == "revoke":
        targets = [g for g in grants if args.id in (None, g.device_id)]
        if args.id and not targets:
            print(f"O aparelho {args.id} não está liberado. Veja: paradgma remote access", file=sys.stderr)
            sys.exit(1)
        for g in targets:
            access_service.revoke(g.device_id)
        print(f"Liberação retirada de {len(targets)} aparelho(s).")
        return
    if args.action == "status":
        for g in grants:
            until = "celular principal, sem prazo" if g is primary else f"até {g.expires_at}"
            print(f"  Liberado: {g.device_id}  {g.device_name:<36}  {until}")
        for r in requests:
            print(f"  Pedido:   {r.device_id}  {r.device_name:<36}  {_when(r.requested_at)}")
        if not grants and not requests:
            print("  Nenhum aparelho liberado nem pedido. No celular: Ferramentas > Ver tela > Pedir acesso.")
        if requests:
            print("  Para liberar: paradgma remote access authorize")
        return

    # authorize
    found = [r for r in requests if args.id in (None, r.device_id)]
    if not found:
        print("Nenhum pedido pendente. Primeiro, no celular: Ferramentas > Ver tela > Pedir acesso.", file=sys.stderr)
        sys.exit(1)
    if len(found) > 1:
        print("Mais de um aparelho pediu acesso. Escolha pelo ID:", file=sys.stderr)
        for r in found:
            print(f"  paradgma remote access authorize {r.device_id}   ({r.device_name}, {_when(r.requested_at)})", file=sys.stderr)
        sys.exit(1)
    code, _expires = access_service.create_code(found[0].device_id, cfg.code_minutes)
    print()
    print(f'  Código para "{found[0].device_name}":  {code[:4]} {code[4:]}')
    print(f"  Digite no celular em até {cfg.code_minutes} minutos. Libera ver tela, captura, desligamento e o chat com a IA por {cfg.hours} h.")
    print("  Só passe o código se foi você quem pediu.")
    print()


def cmd_desktop(args: argparse.Namespace) -> None:
    try:
        from app.desktop.gui import run_desktop
    except ImportError as err:
        print(
            f"O painel precisa das dependências do desktop ({err.name}). Na pasta api/: uv sync --extra desktop",
            file=sys.stderr,
        )
        sys.exit(1)
    sys.exit(run_desktop(minimized=args.minimized, section=args.section))


# Janelas do PC abertas pelo servidor (cada uma num processo): não aparecem na ajuda.
INTERNAL = {
    "_screen-indicator": "app.screen_indicator",
    "_screen-chat": "app.screen_chat_window",
}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="paradgma", description="Paradgma: controle o PC pelo celular")
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command")

    start = sub.add_parser("start", help="inicia o servidor (compila o app na 1ª vez; reinicia sozinho se cair)")
    start.add_argument("--no-restart", action="store_true", help="sem reinício automático")
    start.set_defaults(func=cmd_start)
    # Interno: o servidor em si, rodado pelo supervisor do "start".
    sub.add_parser("serve").set_defaults(func=cmd_serve)
    sub.add_parser("build", help="recompila o app do celular (precisa do Node.js)").set_defaults(func=cmd_build)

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

    vps = sub.add_parser("vps", help="acesso pela sua VPS, com WireGuard e Caddy (alternativa ao Tailscale)")
    vps.add_argument("action", nargs="?", choices=["status"], default="status")
    vps.set_defaults(func=cmd_vps)

    ntfy = sub.add_parser("ntfy", help="avisos no celular")
    ntfy.add_argument("action", nargs="?", choices=["test"], default="test")
    ntfy.set_defaults(func=cmd_ntfy)

    sub.add_parser(
        "pair", aliases=["generate"],
        help="gera o código de pareamento: 8 caracteres, 5 min, uso único (como um 2FA)",
    ).set_defaults(func=cmd_pair)
    dev = sub.add_parser("devices", help="aparelhos pareados")
    dev.add_argument("action", nargs="?", choices=["list", "revoke"], default="list")
    dev.add_argument("id", nargs="?")
    dev.set_defaults(func=cmd_devices)

    database = sub.add_parser("db", help="banco de dados: SQLite (padrão) ou Postgres")
    database.add_argument(
        "action", nargs="?", choices=["status", "to-postgres", "to-sqlite"], default="status",
        help="status (padrão): testa a conexão · to-postgres / to-sqlite: copia todos os dados",
    )
    database.set_defaults(func=cmd_db)

    remote = sub.add_parser("remote", help="acesso remoto ao PC").add_subparsers(dest="target", required=True)
    acc = remote.add_parser("access", help="libera ver tela, captura e desligamento por um tempo, com código gerado no PC")
    acc.add_argument("action", nargs="?", choices=["status", "authorize", "revoke"], default="status")
    acc.add_argument("id", nargs="?", help="ID do aparelho")
    acc.set_defaults(func=cmd_remote_access)

    term = remote.add_parser("terminal", help="terminal remoto (cmd) no celular, liberado por senha gerada no PC")
    term.add_argument(
        "action", nargs="?", choices=["status", "authorize", "close"], default="status",
        help="status (padrão): pedidos de acesso · authorize: gera a senha · close: encerra os terminais abertos",
    )
    term.add_argument("id", nargs="?", help="ID do aparelho (só quando mais de um pediu acesso)")
    term.set_defaults(func=cmd_remote_terminal)

    desktop = sub.add_parser("desktop", help="painel do PC com ícone na bandeja (o que o Paradgma.exe abre)")
    desktop.add_argument("--minimized", action="store_true", help="inicia só na bandeja, sem abrir a janela")
    desktop.add_argument("--section", choices=["server", "pair", "devices", "terminal", "settings"], help=argparse.SUPPRESS)
    desktop.set_defaults(func=cmd_desktop)
    return parser


def _setup_frozen_stdio(command: str | None) -> None:
    """O Paradgma.exe é um programa de janela: não tem console.

    - Comandos de texto (pair, devices...) digitados num terminal escrevem nele.
    - Servidor, painel e janelas do PC escrevem num arquivo de log.
    """
    if sys.stdout is not None and sys.stderr is not None:
        return
    if command not in (None, "desktop", "serve", *INTERNAL):
        try:
            import ctypes

            if ctypes.windll.kernel32.AttachConsole(-1):  # console de quem chamou
                sys.stdout = open("CONOUT$", "w", encoding="utf-8", errors="replace")  # noqa: SIM115
                sys.stderr = sys.stdout
                print()
                return
        except (AttributeError, OSError):
            pass
    log_dir = data_dir() / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    name = "desktop.log" if command in (None, "desktop") else "server-process.log"
    stream = open(log_dir / name, "a", encoding="utf-8", errors="replace", buffering=1)  # noqa: SIM115
    sys.stdout = sys.stdout or stream
    sys.stderr = sys.stderr or stream


def main(argv: list[str] | None = None) -> None:
    argv = sys.argv[1:] if argv is None else argv
    if is_frozen():
        _setup_frozen_stdio(argv[0] if argv else None)
        if not argv or argv[0] == "--minimized":
            argv = ["desktop", *argv]  # Paradgma.exe sem comando = painel
    if argv and argv[0] in INTERNAL:
        import importlib

        importlib.import_module(INTERNAL[argv[0]]).main()
        return
    args = build_parser().parse_args(argv)
    getattr(args, "func", cmd_start)(args)


if __name__ == "__main__":
    main()
