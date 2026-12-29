"""Painel do PC (Paradgma.exe / paradgma desktop), sem abrir janela nem mexer no registro."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from app import __main__ as cli
from app import procs
from app.core import config as config_mod
from app.desktop import config_edit, panel, winreg_utils
from app.desktop.panel import PanelApi, PanelError
from app.desktop.server import ServerController
from app.services import auth_service, tailscale_service, terminal_service
from app.services.tailscale_service import TailscaleStatus


class FakeServer:
    def __init__(self, state: str = "running") -> None:
        self._state = state
        self.messages: list[str] = []
        self.calls: list[str] = []

    def state(self) -> str:
        return self._state

    def start(self) -> str:
        self.calls.append("start")
        return "starting"

    def stop(self) -> None:
        self.calls.append("stop")

    def restart(self) -> str:
        self.calls.append("restart")
        return "starting"


@pytest.fixture
def registry(monkeypatch: pytest.MonkeyPatch) -> dict[str, str]:
    """Registro do Windows de mentira (variáveis do usuário)."""
    store: dict[str, str] = {}
    monkeypatch.setattr(winreg_utils, "user_env", lambda name: store.get(name))

    def set_env(name: str, value: str) -> None:
        store[name] = value

    monkeypatch.setattr(winreg_utils, "set_user_env", set_env)
    monkeypatch.setattr(winreg_utils, "autostart_enabled", lambda: False)
    return store


@pytest.fixture
def ready_tailnet(monkeypatch: pytest.MonkeyPatch) -> None:
    status = TailscaleStatus(installed=True, running=True, dns_name="meu-pc.tailXXXX.ts.net", https_enabled=True, serving=True)
    monkeypatch.setattr(tailscale_service, "get_status", lambda port: status)


@pytest.fixture
def api(registry: dict[str, str]) -> PanelApi:
    return PanelApi(FakeServer())  # type: ignore[arg-type]


def write_config(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8")


# ------------------------------------------------------------- config.toml
def test_set_option_keeps_comments(isolated: Path) -> None:
    write_config(isolated, '# meu comentário\n[terminal]\nenabled = false  # desligado\n')
    config_edit.set_option("terminal.enabled", True)
    text = isolated.read_text(encoding="utf-8")
    assert "# meu comentário" in text and "enabled = true" in text
    assert config_mod.load_settings().terminal.enabled is True


def test_set_option_creates_config_from_example(isolated: Path) -> None:
    assert not isolated.exists()
    config_edit.set_option("ai.provider", "anthropic")
    assert isolated.is_file()
    assert config_mod.load_settings().ai.provider == "anthropic"
    assert "[network]" in isolated.read_text(encoding="utf-8")  # veio do exemplo, com o resto


@pytest.mark.parametrize(
    ("key", "value"),
    [("network.port", 9000), ("ai.provider", "gemini"), ("terminal.enabled", "sim"), ("terminal.shell", "bash")],
)
def test_set_option_rejects_unknown_or_invalid(isolated: Path, key: str, value: object) -> None:
    with pytest.raises(config_edit.ConfigEditError):
        config_edit.set_option(key, value)


def test_set_option_reverts_when_file_becomes_invalid(isolated: Path) -> None:
    broken = "[terminal]\nenabled = false\nsession_minutes = 9999\n"  # já inválido: acima do limite
    write_config(isolated, broken)
    with pytest.raises(config_edit.ConfigEditError):
        config_edit.set_option("terminal.enabled", True)
    assert isolated.read_text(encoding="utf-8") == broken


# ------------------------------------------------------------------ painel
def test_status_reports_config_and_ai_key(isolated: Path, api: PanelApi, registry: dict[str, str]) -> None:
    write_config(isolated, '[ai]\nprovider = "openai"\n')
    status = api.status()
    assert status["configPath"] == str(isolated)
    assert status["ai"] == {"provider": "openai", "keyVar": "PARADGMA_OPENAI_API_KEY", "keyConfigured": False}
    registry["PARADGMA_OPENAI_API_KEY"] = "sk-" + "x" * 30
    assert api.status()["ai"]["keyConfigured"] is True
    assert "sk-" not in str(api.status())  # a chave nunca volta para o painel


def test_status_shows_config_error(isolated: Path, api: PanelApi) -> None:
    write_config(isolated, "[network]\nport = 0\n")
    status = api.status()
    assert status["configError"] and "network.port" in status["configError"]


def test_pair_returns_code_link_and_qr(api: PanelApi, ready_tailnet: None) -> None:
    result = api.pair()
    assert len(result["code"]) == 8
    assert result["url"] == "https://meu-pc.tailXXXX.ts.net"
    # O código vai no fragmento: o navegador não manda para o servidor.
    assert result["link"] == f"https://meu-pc.tailXXXX.ts.net/pair/#{result['code']}"
    assert result["qr"].startswith("<svg")
    assert auth_service.pair(result["code"], "Teste") is not None  # o código funciona de verdade


def test_pair_without_ready_tailnet_has_no_link(api: PanelApi, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(tailscale_service, "get_status", lambda port: TailscaleStatus(installed=False))
    result = api.pair()
    assert len(result["code"]) == 8 and result["url"] is None and result["qr"] is None


def test_devices_and_revoke(api: PanelApi) -> None:
    code, _ = auth_service.create_pairing_code(5)
    device, _ = auth_service.pair(code, "Android · Chrome")  # type: ignore[misc]
    assert [d["name"] for d in api.devices()] == ["Android · Chrome"]
    assert api.revoke(device.id) == []
    with pytest.raises(PanelError):
        api.revoke(device.id)


def test_terminal_authorize(isolated: Path, api: PanelApi) -> None:
    code, _ = auth_service.create_pairing_code(5)
    device, _ = auth_service.pair(code, "Android · Chrome")  # type: ignore[misc]
    terminal_service.request_access(device.id, device.name)

    with pytest.raises(PanelError, match="desligado"):
        api.terminal_authorize(device.id)

    write_config(isolated, "[terminal]\nenabled = true\n")
    assert [r["deviceName"] for r in api.terminal_requests()] == ["Android · Chrome"]
    granted = api.terminal_authorize(device.id)
    assert granted["deviceName"] == "Android · Chrome" and len(granted["code"]) == 8
    assert terminal_service.consume_code(device.id, granted["code"])
    with pytest.raises(PanelError, match="pendente"):
        api.terminal_authorize("outro-aparelho")


def test_save_ai_key(api: PanelApi, registry: dict[str, str]) -> None:
    with pytest.raises(PanelError):
        api.save_ai_key("gemini", "x" * 40)
    with pytest.raises(PanelError):
        api.save_ai_key("openai", "curta")
    with pytest.raises(PanelError):
        api.save_ai_key("openai", "sk-com espaço " + "x" * 30)
    api.save_ai_key("anthropic", "  sk-ant-" + "a" * 40 + "  ")
    assert registry["PARADGMA_ANTHROPIC_API_KEY"] == "sk-ant-" + "a" * 40


def test_set_option_asks_restart(isolated: Path, api: PanelApi) -> None:
    assert api.set_option("terminal.shell", "powershell") == {"restartNeeded": True}
    with pytest.raises(PanelError):
        api.set_option("network.host", "0.0.0.0")


def test_open_url_only_http(api: PanelApi, monkeypatch: pytest.MonkeyPatch) -> None:
    opened: list[str] = []
    monkeypatch.setattr(panel.webbrowser, "open", opened.append)
    api.open_url("https://tailscale.com/download")
    for bad in ("file:///C:/Windows", "javascript:alert(1)", "C:\\Windows"):
        with pytest.raises(PanelError):
            api.open_url(bad)
    assert opened == ["https://tailscale.com/download"]


def test_theme_is_saved(api: PanelApi) -> None:
    api.set_theme("amoled")
    assert api.status()["theme"] == "amoled"
    with pytest.raises(PanelError):
        api.set_theme("<script>")


def test_language_is_saved(api: PanelApi) -> None:
    assert api.status()["language"] == "pt"
    api.set_language("es")
    assert api.status()["language"] == "es"
    with pytest.raises(PanelError):
        api.set_language("fr")


def test_removed_theme_falls_back_to_default(api: PanelApi) -> None:
    api._save_pref("theme", "laranja")
    assert api.status()["theme"] == "claro"


def test_panel_exposes_no_private_attributes(api: PanelApi) -> None:
    """O pywebview expõe ao JavaScript só o que não começa com "_"."""
    public = {name for name in vars(api) if not name.startswith("_")}
    assert public == set()


# ---------------------------------------------------------------- servidor
def test_server_detects_external_instance() -> None:
    server = ServerController(lambda: 8123, probe=lambda url, timeout: True, is_listening=lambda port: True)
    assert server.state() == "external"
    assert server.start() == "external"  # não sobe um segundo servidor na mesma porta


def test_server_stopped_without_probe_when_port_closed() -> None:
    probed: list[str] = []
    server = ServerController(
        lambda: 8123, probe=lambda url, timeout: probed.append(url) or True, is_listening=lambda port: False
    )
    assert server.state() == "stopped"
    assert probed == []  # porta fechada: nem tenta o health check (que demora no Windows)


# ------------------------------------------------------------ Paradgma.exe
def test_self_command(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delattr(sys, "frozen", raising=False)
    assert procs.self_command("serve") == [sys.executable, "-m", "app", "serve"]
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    assert procs.self_command("serve") == [sys.executable, "serve"]


def test_frozen_config_path_prefers_portable(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("PARADGMA_CONFIG")
    monkeypatch.setenv("APPDATA", str(tmp_path / "appdata"))
    exe = tmp_path / "app" / "Paradgma.exe"
    exe.parent.mkdir()
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(exe))
    assert config_mod.config_path() == tmp_path / "appdata" / "Paradgma" / "config.toml"
    (exe.parent / "config.toml").write_text("", encoding="utf-8")
    assert config_mod.config_path() == exe.parent / "config.toml"


def test_frozen_without_command_opens_desktop(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[tuple[bool, str | None]] = []
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(cli, "_setup_frozen_stdio", lambda command: None)
    monkeypatch.setattr(cli, "cmd_desktop", lambda args: seen.append((args.minimized, args.section)))
    parser = cli.build_parser()
    monkeypatch.setattr(cli, "build_parser", lambda: _with_desktop(parser, cli.cmd_desktop))
    cli.main([])
    cli.main(["--minimized"])
    assert seen == [(False, None), (True, None)]


def _with_desktop(parser, func):  # noqa: ANN001, ANN202
    parser._subparsers._group_actions[0].choices["desktop"].set_defaults(func=func)  # noqa: SLF001
    return parser


def test_internal_commands_run_window_modules(monkeypatch: pytest.MonkeyPatch) -> None:
    import app.screen_indicator as indicator

    called: list[str] = []
    monkeypatch.setattr(indicator, "main", lambda: called.append("indicator"))
    cli.main(["_screen-indicator"])
    assert called == ["indicator"]


@pytest.mark.parametrize(("option", "field"), [("allow_start", "allowStart"), ("allow_full", "allowFull")])
def test_agent_switches_apply_without_restart(isolated: Path, api: PanelApi, option: str, field: str) -> None:
    off = {"allowStart": False, "allowFull": False}
    assert api.status()["agents"] == off
    assert api.set_option(f"agents.{option}", True) == {"restartNeeded": False}
    assert api.status()["agents"] == {**off, field: True}


def test_no_console_window_from_the_exe() -> None:
    """O Paradgma.exe não tem console: programa chamado sem creationflags pisca uma janela do cmd."""
    import ast

    app_dir = Path(cli.__file__).parent
    missing = []
    for file in [*(app_dir / "services").glob("*.py"), *(app_dir / "desktop").glob("*.py")]:
        for node in ast.walk(ast.parse(file.read_text(encoding="utf-8"))):
            if (isinstance(node, ast.Call) and ast.unparse(node.func) in ("subprocess.run", "subprocess.Popen")
                    and "creationflags" not in [k.arg for k in node.keywords]):
                missing.append((file.name, ast.unparse(node.args[0])))
    assert missing == [("panel.py", "[program, str(target)]")]  # Bloco de Notas e Explorer têm janela própria


# ---------------------------------------------------------------- conexão
def test_switch_to_vps_and_back(isolated: Path, api: PanelApi) -> None:
    assert api.connection()["mode"] == "tailscale"
    assert api.set_connection("vps", "paradgma.exemplo.com/") == {"restartNeeded": True}
    now = api.connection()
    assert (now["mode"], now["vpsUrl"], now["vpnIp"]) == ("vps", "https://paradgma.exemplo.com", "10.13.13.2")
    assert "10.13.13.1" in now["firewallCommand"]

    api.set_connection("tailscale")
    assert config_mod.load_settings().network.public_url == ""
    # O endereço da VPS continua no formulário, para voltar sem digitar.
    assert api.connection() == {**now, "mode": "tailscale"}


@pytest.mark.parametrize("args", [("vps", ""), ("vps", "http://exemplo.com"), ("vps", "exemplo.com", "8.8.8.8"), ("lan", ""), ("local", "")])
def test_invalid_connection_changes_nothing(isolated: Path, api: PanelApi, args: tuple[str, ...]) -> None:
    with pytest.raises(PanelError):
        api.set_connection(*args)
    assert config_mod.load_settings().network.mode == "tailscale"


def test_tailscale_keeps_custom_address(isolated: Path, api: PanelApi) -> None:
    write_config(isolated, '[network]\npublic_url = "https://meu-pc.tailXXXX.ts.net"\n')
    api.set_connection("tailscale")
    assert config_mod.load_settings().network.public_url == "https://meu-pc.tailXXXX.ts.net"


def test_ntfy_token_goes_to_windows_only(isolated: Path, api: PanelApi, registry: dict[str, str]) -> None:
    assert api.save_ntfy("https://ntfy.exemplo.com/paradgma") == {"restartNeeded": False}
    assert api.save_ntfy("https://ntfy.exemplo.com/paradgma", "tk_abcdefghij1234") == {"restartNeeded": True}
    assert registry == {config_mod.NTFY_TOKEN_VAR: "tk_abcdefghij1234"}
    assert "tk_" not in config_mod.config_path().read_text(encoding="utf-8")
    assert api.connection()["ntfyToken"] is True
    for bad in (("https://ntfy.exemplo.com/paradgma", "senha"), ("http://ntfy.exemplo.com/x", "")):
        with pytest.raises(PanelError):
            api.save_ntfy(*bad)


def test_ntfy_test_reports_the_problem(isolated: Path, api: PanelApi) -> None:
    with pytest.raises(PanelError, match="desligados"):
        api.ntfy_test()
