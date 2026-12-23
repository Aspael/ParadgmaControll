"""Aviso de versão nova, sem acessar a internet."""

from pathlib import Path

import pytest

from app.desktop.panel import PanelApi
from app.services import update_service as up


class FakeServer:
    messages: list[str] = []

    def state(self) -> str:
        return "stopped"


@pytest.fixture
def github(monkeypatch: pytest.MonkeyPatch) -> dict:
    fake: dict = {"tag": "v0.10.0", "calls": 0}

    def fetch() -> str:
        fake["calls"] += 1
        if isinstance(fake["tag"], Exception):
            raise fake["tag"]
        return fake["tag"]

    monkeypatch.setattr(up, "_fetch", fetch)
    monkeypatch.setattr(up, "__version__", "0.9.0")
    monkeypatch.setattr(up, "_latest", None)
    monkeypatch.setattr(up, "_next_check", 0.0)
    return fake


def test_newer_version_and_one_check_a_day(github: dict) -> None:
    assert up.available() == "0.10.0"  # compara números, não texto
    assert up.available() == "0.10.0" and github["calls"] == 1


@pytest.mark.parametrize("tag", ["v0.9.0", "v0.8.5", "v1.0.0-beta", "<b>9.9.9</b>", "", OSError("sem internet"), KeyError("tag_name")])
def test_no_notice(github: dict, tag: object) -> None:
    github["tag"] = tag
    assert up.available() is None
    up.available()
    assert github["calls"] == 1  # falha também não insiste


def test_panel_switch_and_single_tray_notice(isolated: Path, github: dict) -> None:
    api = PanelApi(FakeServer())  # type: ignore[arg-type]
    api.set_update_check(False)
    assert api.status()["updateCheck"] is False
    assert api.update() is None and github["calls"] == 0  # desligado: nem consulta
    api.set_update_check(True)
    assert api.update() == {"version": "0.10.0", "url": up.DOWNLOAD_PAGE}
    assert api._new_update() == "0.10.0" and api._new_update() is None
    api.set_theme("amoled")
    assert api.status()["updateCheck"] is True and api._new_update() is None
