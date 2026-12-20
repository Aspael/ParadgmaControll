"""Configuração do ParadgmaControll, lida do `config.toml`.

Onde fica o arquivo:
- `%APPDATA%\\ParadgmaControll\\config.toml` (padrão, ver docs/seguranca.md);
- ou o caminho em `PARADGMA_CONFIG` (útil em desenvolvimento e testes).

Ordem de prioridade: variáveis de ambiente > config.toml > padrões seguros.
Seções aninhadas via ambiente usam `__`, ex.: `PARADGMA_NETWORK__PORT=8001`.

Sem config.toml, valem os padrões seguros (modo tailscale, 127.0.0.1:8000).
"""

from __future__ import annotations

import ipaddress
import os
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator
from pydantic_settings import (
    BaseSettings,
    PydanticBaseSettingsSource,
    SettingsConfigDict,
    TomlConfigSettingsSource,
)

APP_DIR_NAME = "ParadgmaControll"
LOOPBACK_HOSTS = {"127.0.0.1", "::1", "localhost"}


def config_dir() -> Path:
    base = os.environ.get("APPDATA")
    return Path(base) / APP_DIR_NAME if base else Path.home() / ".config" / APP_DIR_NAME


def data_dir() -> Path:
    """Banco de dados e arquivos do servidor. PARADGMA_DATA_DIR muda o local (testes)."""
    custom = os.environ.get("PARADGMA_DATA_DIR")
    return Path(custom).expanduser() if custom else config_dir()


def config_path() -> Path:
    custom = os.environ.get("PARADGMA_CONFIG")
    return Path(custom).expanduser() if custom else config_dir() / "config.toml"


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
        # As chaves de API nunca ficam no config.toml (docs/seguranca.md, "Credenciais").
        if isinstance(data, dict):
            for key in data:
                if any(word in str(key).lower() for word in ("key", "token", "secret", "password")):
                    raise ValueError(
                        f'"{key}" não pode ficar no config.toml. Guarde a chave no Gerenciador de '
                        "Credenciais do Windows ou em PARADGMA_OPENAI_API_KEY / PARADGMA_ANTHROPIC_API_KEY."
                    )
        return data


class NetworkConfig(_Section):
    mode: Literal["tailscale", "lan", "local"] = "tailscale"
    host: str = "127.0.0.1"
    port: int = Field(8000, ge=1, le=65535)
    # Só no modo "lan": certificado HTTPS (obrigatório, o cookie de sessão é Secure).
    tls_cert: Path | None = None
    tls_key: Path | None = None

    @model_validator(mode="after")
    def _check_mode(self) -> NetworkConfig:
        if self.mode in ("tailscale", "local"):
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


class DevConfig(_Section):
    # Documentação em /api/docs e recarregamento automático. Nunca em uso normal.
    debug: bool = False


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="PARADGMA_", env_nested_delimiter="__", extra="forbid")

    ai: AiConfig = AiConfig()
    network: NetworkConfig = NetworkConfig()
    auth: AuthConfig = AuthConfig()
    permissions: PermissionsConfig = PermissionsConfig()
    limits: LimitsConfig = LimitsConfig()
    history: HistoryConfig = HistoryConfig()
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
