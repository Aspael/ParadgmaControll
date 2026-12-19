"""Configuração da API, lida de variáveis de ambiente com prefixo PARADGMA_.

Exemplo: PARADGMA_PORT=8001 PARADGMA_DEBUG=true
"""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="PARADGMA_", env_file=".env", extra="ignore")

    # Segurança: escuta só no próprio PC. O acesso remoto é feito pelo
    # `tailscale serve` (ver harness/seguranca.md), nunca por 0.0.0.0.
    host: str = "127.0.0.1"
    port: int = 8000

    # Liga a documentação interativa em /api/docs. Desligado por padrão.
    debug: bool = False


settings = Settings()
