from pathlib import Path

import pytest

from app.core.config import ConfigError, load_settings


def write(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8")


def test_defaults_without_file() -> None:
    s = load_settings()
    assert s.network.mode == "tailscale"
    assert s.network.host == "127.0.0.1"
    assert s.network.port == 8000
    assert s.ai.provider == ""
    assert s.dev.debug is False


def test_reads_toml(isolated_config: Path) -> None:
    write(isolated_config, '[ai]\nprovider = "anthropic"\n[network]\nport = 8100\n')
    s = load_settings()
    assert s.ai.provider == "anthropic"
    assert s.network.port == 8100


def test_env_overrides_toml(isolated_config: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    write(isolated_config, "[network]\nport = 8100\n")
    monkeypatch.setenv("PARADGMA_NETWORK__PORT", "8200")
    assert load_settings().network.port == 8200


@pytest.mark.parametrize(
    ("toml", "expected"),
    [
        ('[network]\nhost = "0.0.0.0"\n', 'use host = "127.0.0.1"'),
        ('[network]\nmode = "lan"\nhost = "0.0.0.0"\n', "todas as interfaces"),
        ('[network]\nmode = "lan"\nhost = "192.168.0.10"\n', "exige HTTPS"),
        ('[network]\nmode = "internet"\n', "network.mode"),
        ("[network]\nport = 70000\n", "network.port"),
        ("[network]\nprot = 8000\n", "opção desconhecida"),
        ('[ai]\nprovider = "openai"\napi_key = "sk-123"\n', "não pode ficar no config.toml"),
        ('[ai]\nprovider = "gemini"\n', "ai.provider"),
        ("[network\n", "Não foi possível ler"),
    ],
)
def test_invalid_config(isolated_config: Path, toml: str, expected: str) -> None:
    write(isolated_config, toml)
    with pytest.raises(ConfigError) as err:
        load_settings()
    assert expected in str(err.value)


def test_secret_value_not_echoed(isolated_config: Path) -> None:
    write(isolated_config, '[ai]\napi_key = "sk-SEGREDO"\n')
    with pytest.raises(ConfigError) as err:
        load_settings()
    assert "sk-SEGREDO" not in str(err.value)


def test_lan_with_certificate(isolated_config: Path, tmp_path: Path) -> None:
    cert, key = tmp_path / "c.pem", tmp_path / "k.pem"
    cert.write_text("x")
    key.write_text("x")
    write(
        isolated_config,
        f'[network]\nmode = "lan"\nhost = "192.168.0.10"\ntls_cert = "{cert.as_posix()}"\ntls_key = "{key.as_posix()}"\n',
    )
    assert load_settings().network.mode == "lan"


def test_example_file_is_valid(isolated_config: Path) -> None:
    example = Path(__file__).resolve().parents[1] / "config.example.toml"
    write(isolated_config, example.read_text(encoding="utf-8"))
    assert load_settings().network.mode == "tailscale"
