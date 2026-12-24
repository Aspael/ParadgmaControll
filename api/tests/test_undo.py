"""Reverter: só volta o que a IA mudou e nunca passa por cima de outra mudança."""

import os
import time
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.services import chat_service as c
from app.services import undo_service as u
from tests.conftest import ORIGIN
from tests.test_chat import collect, post, program  # noqa: F401 - fixture


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    path = tmp_path / "projeto"
    path.mkdir()
    return path


@pytest.fixture
def undo(tmp_path: Path, folder: Path) -> u.Undo:
    return u.Undo(folder, tmp_path / "undo" / "a")


def summary(undo: u.Undo, changes: list[u.Change]) -> list[tuple[str, str, bool]]:
    return [(undo.label(x.path), x.kind, x.can) for x in changes]


def test_folder_changes_are_restored_byte_by_byte(undo: u.Undo, folder: Path) -> None:
    (folder / "sub").mkdir()
    original = "olá\r\nmundo\n".encode("cp1252")
    (folder / "a.txt").write_bytes(original)
    (folder / "sub" / "b.bin").write_bytes(b"\0\1")
    (folder / "igual.txt").write_text("x")
    undo.begin()
    (folder / "a.txt").write_text("outro")
    (folder / "sub" / "b.bin").unlink()
    (folder / "sub").rmdir()
    (folder / "novo.txt").write_text("n")
    assert summary(undo, undo.finish()) == [
        ("a.txt", "modified", True), ("novo.txt", "created", True), (os.path.join("sub", "b.bin"), "deleted", True)]
    assert undo.revert(0) == ([0, 1, 2], [])
    assert (folder / "a.txt").read_bytes() == original and (folder / "sub" / "b.bin").read_bytes() == b"\0\1"
    assert not (folder / "novo.txt").exists() and (folder / "igual.txt").exists()
    assert undo.revert(0) == ([0, 1, 2], [])  # repetir não estraga nada


def test_later_changes_are_kept(undo: u.Undo, folder: Path) -> None:
    for name in ("a", "b"):
        (folder / name).write_text("1")
    undo.begin()
    for name in ("a", "b", "novo"):
        (folder / name).write_text("da IA")
    undo.finish()
    (folder / "a").write_text("meu trabalho")
    (folder / "novo").write_text("meu também")
    done, failed = undo.revert(0)
    assert done == [1] and [f["index"] for f in failed] == [0, 2]
    assert (folder / "a").read_text() == "meu trabalho" and (folder / "novo").read_text() == "meu também"
    assert (folder / "b").read_text() == "1"


def test_turns_revert_from_last_to_first(undo: u.Undo, folder: Path) -> None:
    (folder / "a").write_text("0")
    for text in ("um", "dois"):
        undo.begin()
        (folder / "a").write_text(text)
        undo.finish()
    assert undo.revert(0)[0] == []  # a segunda resposta mudou depois
    assert undo.revert(1)[0] == [0] and (folder / "a").read_text() == "um"
    assert undo.revert(0)[0] == [0] and (folder / "a").read_text() == "0"
    undo.begin()
    assert undo.finish() == []


def test_outside_the_folder(undo: u.Undo, tmp_path: Path) -> None:
    read, told, unknown, new = (tmp_path / n for n in ("lido.txt", "informado.txt", "sem.txt", "novo.txt"))
    read.write_bytes(b"a\r\nb\r\n")
    told.write_bytes(b"\xef\xbb\xbfa\r\nb\r\n")
    unknown.write_text("x")
    undo.begin()
    undo.saw(str(read))
    read.write_bytes(b"a\r\n2\r\n")
    undo.wrote(str(read))
    told.write_bytes(b"\xef\xbb\xbfa\r\n2\r\n")
    undo.wrote(str(told), original="\ufeffa\nb\n")
    unknown.write_text("y")
    undo.wrote(str(unknown))
    new.write_text("n")
    undo.wrote(str(new), created=True)
    changes = undo.finish()
    assert [(x.path.name, x.kind, x.can) for x in changes] == [
        ("lido.txt", "modified", True), ("informado.txt", "modified", True), ("sem.txt", "modified", False), ("novo.txt", "created", True)]
    done, failed = undo.revert(0)
    assert done == [0, 1, 3] and failed[0]["index"] == 2
    assert read.read_bytes() == b"a\r\nb\r\n" and told.read_bytes() == b"\xef\xbb\xbfa\r\nb\r\n"
    assert unknown.read_text() == "y" and not new.exists()


def test_existing_file_is_never_deleted_as_created(undo: u.Undo, tmp_path: Path) -> None:
    file = tmp_path / "f.txt"
    file.write_text("meu")
    undo.begin()
    undo.saw(str(file))
    file.write_text("da IA")
    undo.wrote(str(file), created=True)  # o programa disse "criado", mas ele já existia
    undo.finish()
    undo.revert(0)
    assert file.read_text() == "meu"


def test_big_folder_never_guesses(undo: u.Undo, folder: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(u, "MAX_FILES", 2)
    for name in "abc":
        (folder / name).write_text(name)
    undo.begin()
    undo.saw("a")
    (folder / "a").write_text("2")
    undo.wrote("a")
    (folder / "d").write_text("de outra pessoa")
    assert summary(undo, undo.finish()) == [("a", "modified", True)]
    assert undo.revert(0) == ([0], []) and (folder / "a").read_text() == "a" and (folder / "d").exists()


def test_file_over_the_limit_is_listed_but_not_reverted(undo: u.Undo, folder: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(u, "MAX_FILE", 3)
    (folder / "grande").write_text("12345")
    undo.begin()
    (folder / "grande").write_text("123456")
    assert summary(undo, undo.finish()) == [("grande", "modified", False)]
    assert undo.revert(0)[0] == [] and (folder / "grande").read_text() == "123456"


def test_skipped_folders_and_cleanup(undo: u.Undo, folder: Path, tmp_path: Path) -> None:
    undo.begin()
    (folder / "node_modules").mkdir()
    (folder / "node_modules" / "x").write_text("x")
    assert undo.finish() == []
    old = tmp_path / "undo" / "velho"
    old.mkdir()
    os.utime(old, (time.time() - u.OLD_SECONDS - 60,) * 2)
    u.Undo(folder, tmp_path / "undo" / "b")
    assert not old.exists() and undo.store.exists()
    undo.close()
    assert not undo.store.exists()


def test_revert_from_the_phone(granted: TestClient, program: dict, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    real, target = c.spawn, c._work_dir() / "vazia" / "nota.txt"
    target.parent.mkdir(exist_ok=True)
    target.write_text("antes")

    def spawn(*args: Any) -> Any:
        target.write_text("da IA")
        return real(*args)

    monkeypatch.setattr(c, "spawn", spawn)

    def revert(**body: Any) -> Any:
        return granted.post("/api/integrations/claude_code/chat/revert", json=body, headers=ORIGIN)

    chat = post(granted, level="edit").json()["id"]
    events = collect(granted, chat)
    assert events[-2] == {"type": "changes", "turn": 0, "total": 1, "commands": False,
                          "files": [{"path": "nota.txt", "kind": "modified", "can": True}]}
    assert revert(chat="outro", turn=0).status_code == 404
    assert revert(chat=chat, turn=5).status_code == 404 and revert(chat=chat, turn=0, files=[7]).status_code == 404
    assert target.read_text() == "da IA"
    assert revert(chat=chat, turn=0, files=[0]).json() == {"done": [0], "failed": []}
    assert target.read_text() == "antes"
    out = granted.get(f"/api/integrations/claude_code/chat/events?chat={chat}&after={len(events)}&wait=0").json()
    assert out["events"] == [{"type": "changes.reverted", "turn": 0, "done": [0], "failed": []}] and out["busy"] is False
    store = c._chats[next(iter(c._chats))].undo.store
    assert store.exists()
    collect(granted, post(granted).json()["id"])  # conversa nova: as cópias somem
    assert not store.exists()


def test_revert_needs_grant(paired: TestClient) -> None:
    body = {"chat": "x", "turn": 0}
    assert paired.post("/api/integrations/claude_code/chat/revert", json=body, headers=ORIGIN).status_code == 403
