"""Muda opções do config.toml pelo painel e pela tela Integrações, sem perder os comentários do arquivo.

Só as opções da lista EDITABLE podem ser mudadas por aqui; o resto se edita no
próprio arquivo (botão "Abrir config.toml"). Depois de gravar, o arquivo é
validado: se ficar inválido, volta ao conteúdo anterior.
"""

from __future__ import annotations

import shutil
import threading

import tomlkit

from app.core.config import EXAMPLE_PATH, ConfigError, config_path, load_settings

_lock = threading.Lock()

# opção -> valores aceitos (None = qualquer booleano; str = qualquer texto,
# já validado por quem chama)
EDITABLE: dict[str, tuple[object, ...] | type[str] | None] = {
    "ai.provider": ("", "openai", "anthropic"),
    "terminal.enabled": None,
    "terminal.shell": ("cmd", "powershell"),
    "agents.allow_start": None,
    "agents.allow_full": None,
    "agents.opencode_url": str,
    "agents.codex_url": str,
    "agents.ollama_url": str,
}


class ConfigEditError(Exception):
    pass


def ensure_config() -> bool:
    """Cria o config.toml a partir do exemplo, se ainda não existir. True se criou."""
    target = config_path()
    if target.exists() or not EXAMPLE_PATH.is_file():
        return False
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(EXAMPLE_PATH, target)
    return True


def set_option(key: str, value: object) -> None:
    if key not in EDITABLE:
        raise ConfigEditError(f"A opção {key} não pode ser mudada pelo painel.")
    allowed = EDITABLE[key]
    if allowed is None:
        if not isinstance(value, bool):
            raise ConfigEditError(f"{key} precisa ser verdadeiro ou falso.")
    elif allowed is str:
        if not isinstance(value, str):
            raise ConfigEditError(f"{key} precisa ser um texto.")
    elif value not in allowed:  # type: ignore[operator]
        raise ConfigEditError(f"Valor inválido para {key}.")

    with _lock:
        _write({key: value})


def set_section(section: str, values: dict[str, object]) -> None:
    """Várias opções da mesma seção de uma vez (já conferidas por quem chama): ou valem todas, ou nenhuma."""
    with _lock:
        _write({f"{section}.{name}": value for name, value in values.items()})


def _write(changes: dict[str, object]) -> None:
    ensure_config()
    path = config_path()
    before = path.read_text(encoding="utf-8") if path.is_file() else ""
    doc = tomlkit.parse(before)
    for key, value in changes.items():
        section, name = key.split(".", 1)
        if section not in doc:
            doc.add(section, tomlkit.table())
        doc[section][name] = value  # type: ignore[index]
    path.write_text(tomlkit.dumps(doc), encoding="utf-8")
    try:
        load_settings()
    except ConfigError as err:
        path.write_text(before, encoding="utf-8")
        raise ConfigEditError(str(err)) from None
