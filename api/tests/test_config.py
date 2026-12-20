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


def test_public_url(isolated_config: Path) -> None:
    from app.main import allowed_hosts

    isolated_config.write_text('[network]\npublic_url = "https://meu-pc.tailXXXX.ts.net/"\n', encoding="utf-8")
    s = load_settings()
    assert s.network.public_url == "https://meu-pc.tailXXXX.ts.net"
    assert "meu-pc.tailxxxx.ts.net" in allowed_hosts(s)


@pytest.mark.parametrize("bad", ["meu-pc.ts.net", "ftp://x.ts.net", "https://x.ts.net/pagina", "https://x.ts.net?a=1"])
def test_public_url_rejects(isolated_config: Path, bad: str) -> None:
    isolated_config.write_text(f'[network]\npublic_url = "{bad}"\n', encoding="utf-8")
    with pytest.raises(ConfigError, match="public_url"):
        load_settings()


def test_ai_key_only_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.core.config import ai_key_configured

    monkeypatch.delenv("PARADGMA_ANTHROPIC_API_KEY", raising=False)
    assert not ai_key_configured("anthropic")
    monkeypatch.setenv("PARADGMA_ANTHROPIC_API_KEY", "sk-ant-teste")
    assert ai_key_configured("anthropic")


def test_config_lives_in_api_folder(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.core.config import API_DIR, config_path

    monkeypatch.delenv("PARADGMA_CONFIG")
    assert config_path() == API_DIR / "config.toml"
    assert (API_DIR / "config.example.toml").is_file()
