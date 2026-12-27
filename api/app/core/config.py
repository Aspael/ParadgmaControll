"""Configuração do Paradgma, lida do `config.toml`.

Onde fica o arquivo:
- no código-fonte: `api/config.toml`, criado a partir do `api/config.example.toml`
  na primeira vez que o servidor inicia. Fica fora do Git (.gitignore);
- no Paradgma.exe: `config.toml` ao lado do .exe (modo portátil), se existir;
  senão `%APPDATA%\\Paradgma\\config.toml`;
- ou o caminho em `PARADGMA_CONFIG` (útil em testes).

Os dados (banco, ícones) ficam em `%APPDATA%\\Paradgma\\`.

Ordem de prioridade: variáveis de ambiente > config.toml > padrões seguros.
Seções aninhadas via ambiente usam `__`, ex.: `PARADGMA_NETWORK__PORT=8001`.

Sem config.toml, valem os padrões seguros (modo tailscale, 127.0.0.1:8000).
"""

from __future__ import annotations

import ipaddress
import sys
from urllib.parse import parse_qs, urlsplit
import os
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

from pydantic import field_validator, BaseModel, ConfigDict, Field, ValidationError, model_validator
from pydantic_settings import (
    BaseSettings,
    PydanticBaseSettingsSource,
    SettingsConfigDict,
    TomlConfigSettingsSource,
)

APP_DIR_NAME = "Paradgma"
LEGACY_APP_DIR_NAME = "ParadgmaControll"  # nome antigo do projeto
LOOPBACK_HOSTS = {"127.0.0.1", "::1", "localhost"}


def is_frozen() -> bool:
    """True quando roda como Paradgma.exe (PyInstaller)."""
    return bool(getattr(sys, "frozen", False))


def bundle_dir() -> Path:
    """Arquivos que acompanham o programa: a pasta api/ no código-fonte, ou a
    pasta _internal do Paradgma.exe."""
    if is_frozen():
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    return Path(__file__).resolve().parents[2]


API_DIR = Path(__file__).resolve().parents[2]  # pasta api/ (código-fonte)
EXAMPLE_PATH = bundle_dir() / "config.example.toml"


def app_data_dir() -> Path:
    base = os.environ.get("APPDATA")
    root = Path(base) if base else Path.home() / ".config"
    folder = root / APP_DIR_NAME
    legacy = root / LEGACY_APP_DIR_NAME
    if not folder.exists() and legacy.is_dir():
        # Migra os dados da pasta do nome antigo (aparelhos pareados, histórico, ícones).
        try:
            legacy.rename(folder)
        except OSError:
            return legacy
    return folder


def data_dir() -> Path:
    """Banco de dados e arquivos do servidor. PARADGMA_DATA_DIR muda o local (testes)."""
    custom = os.environ.get("PARADGMA_DATA_DIR")
    return Path(custom).expanduser() if custom else app_data_dir()


def config_path() -> Path:
    custom = os.environ.get("PARADGMA_CONFIG")
    if custom:
        return Path(custom).expanduser()
    if is_frozen():
        portable = Path(sys.executable).parent / "config.toml"
        return portable if portable.is_file() else app_data_dir() / "config.toml"
    return API_DIR / "config.toml"


AI_KEY_VARS = {"openai": "PARADGMA_OPENAI_API_KEY", "anthropic": "PARADGMA_ANTHROPIC_API_KEY"}


def ai_key_configured(provider: str) -> bool:
    """Chave da IA na variável de ambiente do Windows (nunca no config.toml)."""
    var = AI_KEY_VARS.get(provider)
    return bool(var and os.environ.get(var))


class ConfigError(Exception):
    """Configuração inválida: a mensagem já vem pronta para mostrar ao usuário."""


class _Section(BaseModel):
    # Chave desconhecida é erro: pega erros de digitação (ex.: "prot" em vez de "port").
    model_config = ConfigDict(extra="forbid")


class AiConfig(_Section):
    provider: Literal["", "openai", "anthropic"] = ""
    model: str = ""

    @model_validator(mode="before")
    @classmethod
    def _no_secrets(cls, data: Any) -> Any:
        # As chaves de API nunca ficam no config.toml (docs/pt/seguranca.md, "Credenciais").
        if isinstance(data, dict):
            for key in data:
                if any(word in str(key).lower() for word in ("key", "token", "secret", "password")):
                    raise ValueError(
                        f'"{key}" não pode ficar no config.toml. Guarde a chave no Gerenciador de '
                        "Credenciais do Windows ou em PARADGMA_OPENAI_API_KEY / PARADGMA_ANTHROPIC_API_KEY."
                    )
        return data


_HOME_NETWORKS = [ipaddress.ip_network(n) for n in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")]


class NetworkConfig(_Section):
    mode: Literal["tailscale", "vps", "lan", "local"] = "tailscale"
    host: str = "127.0.0.1"
    port: int = Field(8000, ge=1, le=65535)
    # Só no modo "lan": certificado HTTPS (obrigatório, o cookie de sessão é Secure).
    tls_cert: Path | None = None
    tls_key: Path | None = None
    # Endereço público do PC (ex.: https://meu-pc.tailXXXX.ts.net). Vazio = detecta pelo Tailscale.
    public_url: str = ""
    # Só no modo "vps" (docs/pt/vps.md): o IP do PC e o da VPS dentro da VPN.
    vpn_ip: str = "10.13.13.2"
    vpn_gateway: str = "10.13.13.1"

    @field_validator("public_url")
    @classmethod
    def _check_public_url(cls, v: str) -> str:
        v = v.strip().rstrip("/")
        if not v:
            return ""
        parsed = urlsplit(v)
        if parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.path or parsed.query:
            raise ValueError(f'public_url deve ser só o endereço, ex.: "https://meu-pc.tailXXXX.ts.net" (recebido "{v}").')
        return v

    @property
    def public_host(self) -> str | None:
        return urlsplit(self.public_url).hostname if self.public_url else None

    @model_validator(mode="after")
    def _check_mode(self) -> NetworkConfig:
        if self.mode == "vps":
            if not self.public_url.startswith("https://"):
                raise ValueError('o modo "vps" precisa de public_url com o endereço da sua VPS, ex.: "https://paradgma.exemplo.com".')
            for name, value in (("vpn_ip", self.vpn_ip), ("vpn_gateway", self.vpn_gateway)):
                try:
                    ip = ipaddress.IPv4Address(value)
                except ValueError:
                    ip = None
                if ip is None or not any(ip in net for net in _HOME_NETWORKS):
                    raise ValueError(f'{name} deve ser um IP da VPN, ex.: "10.13.13.2" (recebido "{value}").')
        if self.mode in ("tailscale", "vps", "local"):
            if self.host not in LOOPBACK_HOSTS:
                raise ValueError(
                    f'no modo "{self.mode}" o servidor escuta só no próprio PC: use host = "127.0.0.1". '
                    'Para a rede local, use mode = "lan".'
                )
            return self

        # Modo LAN: IP específico de uma interface, nunca todas, e HTTPS obrigatório.
        try:
            ip = ipaddress.ip_address(self.host)
        except ValueError:
            raise ValueError(f'no modo "lan", host deve ser o IP do PC na rede (ex.: "192.168.0.10"), não "{self.host}".')
        if ip.is_unspecified:
            raise ValueError(f'"{self.host}" escuta em todas as interfaces; informe o IP do PC na rede local.')
        if ip.is_loopback:
            raise ValueError('no modo "lan", host deve ser o IP do PC na rede, não 127.0.0.1 (para isso use mode = "local").')
        if not (self.tls_cert and self.tls_key):
            raise ValueError('o modo "lan" exige HTTPS: informe tls_cert e tls_key.')
        for name, path in (("tls_cert", self.tls_cert), ("tls_key", self.tls_key)):
            if not path.expanduser().is_file():
                raise ValueError(f'{name}: arquivo "{path}" não encontrado.')
        return self


class AgentsConfig(_Section):
    """Servidores das integrações (tela "Integrações"). Só do próprio PC ou da tailnet."""

    # Deixa o celular iniciar o servidor do OpenCode e do Ollama. Só se liga no PC.
    allow_start: bool = False
    # Deixa o chat do celular rodar comandos no PC (nível "arquivos e comandos").
    allow_commands: bool = False
    # Deixa o chat do celular alcançar o PC inteiro (nível "acesso completo"). Só se liga no PC.
    allow_full: bool = False
    opencode_url: str = ""   # endereço do "opencode --server"
    codex_url: str = ""      # ex.: ws://127.0.0.1:4500 ("codex app-server --listen")
    ollama_url: str = ""     # vazio = http://127.0.0.1:11434
    langgraph_url: str = ""  # ex.: http://127.0.0.1:2024 ("langgraph dev")


class AuthConfig(_Section):
    session_days: int = Field(30, ge=1, le=365)
    pairing_code_minutes: int = Field(5, ge=1, le=30)


class PermissionsConfig(_Section):
    allowed_folders: list[str] = ["~/Desktop", "~/Documents", "~/Downloads", "~/Pictures"]
    project_folders: list[str] = []
    medium_risk: Literal["confirm", "allow"] = "confirm"
    critical_risk: Literal["deny", "confirm"] = "deny"


class LimitsConfig(_Section):
    max_tool_calls: int = Field(15, ge=1, le=50)
    task_timeout_seconds: int = Field(300, ge=10, le=3600)
    tasks_per_hour: int = Field(20, ge=1, le=200)


class HistoryConfig(_Section):
    retention_days: int = Field(90, ge=1, le=3650)


class TerminalConfig(_Section):
    """Terminal remoto (docs/pt/seguranca.md, "Terminal remoto"). Desligado por padrão."""

    enabled: bool = False
    shell: Literal["cmd", "powershell"] = "cmd"
    session_minutes: int = Field(30, ge=1, le=240)   # tempo máximo de uma sessão
    idle_minutes: int = Field(10, ge=1, le=120)      # encerra se ficar parada
    code_minutes: int = Field(5, ge=1, le=30)        # validade da senha gerada no PC


class AccessConfig(_Section):
    """Código do PC que libera ver tela, captura, desligar e agendar, por um tempo."""

    hours: int = Field(24, ge=1, le=720)         # por quanto tempo o aparelho fica liberado
    code_minutes: int = Field(5, ge=1, le=30)    # validade do código gerado no PC


# Tailscale (100.64.0.0/10) e redes de casa, que a tailnet alcança por um subnet router.
_WAKE_NETWORKS = [ipaddress.ip_network(n) for n in ("100.64.0.0/10",)] + _HOME_NETWORKS


def check_wake_url(url: str) -> str:
    """Endereço do equipamento que liga o PC. As mensagens não repetem o valor: ele pode levar uma chave."""
    url = url.strip()
    try:
        parts = urlsplit(url)
        parts.port  # noqa: B018 - porta inválida levanta ValueError
    except ValueError:
        raise ValueError("Endereço inválido.") from None
    host = (parts.hostname or "").lower()
    if parts.scheme not in ("http", "https") or not host or "@" in parts.netloc or not url.isprintable() or " " in url or "\\" in url:
        raise ValueError("Endereço inválido: use http:// ou https://, sem usuário e senha.")
    if not host.endswith(".ts.net"):
        try:
            ip = ipaddress.ip_address(host)
        except ValueError:
            ip = None
        if ip is None or not any(ip in net for net in _WAKE_NETWORKS):
            raise ValueError("Use um endereço da sua tailnet (*.ts.net ou 100.x.x.x) ou da rede de casa.")
    return url


class WakeConfig(_Section):
    """Ligar computador (docs/pt/ligar-computador.md)."""

    # Endpoint do equipamento que liga o PC. Vazio = o endereço salvo pelo app.
    url: str = Field("", max_length=300)

    @field_validator("url")
    @classmethod
    def _check_url(cls, v: str) -> str:
        return check_wake_url(v) if v.strip() else ""


class AntConfig(_Section):
    """Modo Ant (docs/pt/modo-ant.md)."""

    # Onde fica a pasta de cada plano (plan.md, claims.md...). Vazio = Documentos/Paradgma Ant.
    folder: str = Field("", max_length=260)
    # Nível "arquivos e comandos": terminal, programas e sites. O "acesso completo" segue [agents] allow_full.
    allow_commands: bool = True


NTFY_TOKEN_VAR = "PARADGMA_NTFY_TOKEN"


class NtfyConfig(_Section):
    """Avisos no celular (docs/pt/vps.md#avisos-com-o-ntfy)."""

    # Servidor e tópico. Vazio = sem avisos. O token fica em PARADGMA_NTFY_TOKEN.
    url: str = Field("", max_length=300)

    @field_validator("url")
    @classmethod
    def _check_url(cls, v: str) -> str:
        v = v.strip().rstrip("/")
        if not v:
            return ""
        parts = urlsplit(v)
        topic = parts.path.strip("/")
        if (parts.scheme != "https" or not parts.hostname or "@" in parts.netloc or parts.query or parts.fragment
                or not topic.replace("-", "").replace("_", "").isalnum() or not topic.isascii()):
            raise ValueError('url deve ser o servidor e o tópico, ex.: "https://ntfy.exemplo.com/paradgma".')
        return v


DB_PASSWORD_VAR = "PARADGMA_DB_PASSWORD"


class DatabaseConfig(_Section):
    """Banco do Paradgma (docs/pt/banco-de-dados.md)."""

    # Vazio = SQLite local. Ex.: postgresql://usuario@localhost:5432/paradgma (sem a senha).
    url: str = Field("", max_length=500)

    @field_validator("url")
    @classmethod
    def _check_url(cls, v: str) -> str:
        v = v.strip()
        if not v:
            return ""
        try:
            parts = urlsplit(v)
            _ = parts.port
        except ValueError:
            raise ValueError("endereço inválido") from None
        if parts.scheme not in ("postgresql", "postgres") or len(parts.path) < 2:
            raise ValueError("use postgresql://usuario@servidor:5432/banco, ou deixe vazio para o SQLite")
        if parts.password is not None or "password" in parse_qs(parts.query):
            raise ValueError(f"não coloque a senha no endereço: use a variável de ambiente {DB_PASSWORD_VAR}")
        return v


class DevConfig(_Section):
    # Documentação em /api/docs e recarregamento automático. Nunca em uso normal.
    debug: bool = False
    app_port: int = Field(3000, ge=1, le=65535)  # porta do app no "npm run dev"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="PARADGMA_", env_nested_delimiter="__", extra="forbid")

    ai: AiConfig = AiConfig()
    network: NetworkConfig = NetworkConfig()
    agents: AgentsConfig = AgentsConfig()
    auth: AuthConfig = AuthConfig()
    permissions: PermissionsConfig = PermissionsConfig()
    limits: LimitsConfig = LimitsConfig()
    history: HistoryConfig = HistoryConfig()
    terminal: TerminalConfig = TerminalConfig()
    access: AccessConfig = AccessConfig()
    wake: WakeConfig = WakeConfig()
    ant: AntConfig = AntConfig()
    ntfy: NtfyConfig = NtfyConfig()
    database: DatabaseConfig = DatabaseConfig()
    dev: DevConfig = DevConfig()

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        return (init_settings, env_settings, TomlConfigSettingsSource(settings_cls, toml_file=config_path()))


def _format_errors(err: ValidationError) -> str:
    lines = [f"Configuração inválida em {config_path()}:"]
    for e in err.errors():
        where = ".".join(str(p) for p in e["loc"]) or "(raiz)"
        msg = e["msg"].removeprefix("Value error, ")
        if e["type"] == "extra_forbidden":
            msg = "opção desconhecida (erro de digitação?)"
        lines.append(f"  - {where}: {msg}")
    return "\n".join(lines)


def load_settings() -> Settings:
    try:
        return Settings()
    except ValidationError as err:
        raise ConfigError(_format_errors(err)) from None
    except (OSError, ValueError) as err:  # TOML malformado ou ilegível
        raise ConfigError(f"Não foi possível ler {config_path()}: {err}") from None


@lru_cache
def get_settings() -> Settings:
    return load_settings()
