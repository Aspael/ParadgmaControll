"""Reverter o que a IA mudou nos arquivos durante uma resposta do chat.

Antes de cada resposta a pasta da conversa é copiada (só o que mudou desde a última
cópia) e, no fim, comparada. Fora da pasta, ou no que passou dos limites, vale o que o
programa informa: o arquivo é copiado quando a IA o lê, antes de editar.

Regras:
- reverter só mexe no arquivo que ainda está como a IA deixou; se alguém mudou depois,
  ele fica como está e o motivo aparece no celular;
- sem certeza do conteúdo anterior, o arquivo é listado mas não pode ser revertido;
- mudanças feitas por comandos fora da pasta da conversa não são vistas;
- as cópias ficam em data_dir/chat/undo e somem com a conversa.
"""

from __future__ import annotations

import hashlib
import os
import shutil
import stat
import threading
import time
from dataclasses import dataclass
from pathlib import Path

MAX_FILES = 20_000           # pasta maior que isso: só o que o programa informar
MAX_FILE = 10 * 1024 * 1024
MAX_STORE = 200 * 1024 * 1024
SCAN_SECONDS = 10
COPY_SECONDS = 10
MAX_SEEN = 500
OLD_SECONDS = 2 * 24 * 3600  # sobra de um servidor que caiu
SKIP_DIRS = frozenset({".git", "node_modules", ".venv", "venv", "__pycache__", ".next"})
# Arquivo só na nuvem (OneDrive): ler faria o Windows baixar.
_CLOUD = 0x1000 | 0x40000 | 0x400000


class UndoError(Exception):
    pass


@dataclass
class Entry:
    size: int
    mtime: int
    sha: str | None = None  # None = existe, mas não foi copiado


@dataclass
class Change:
    path: Path
    kind: str              # created | modified | deleted
    before: str | None     # cópia do conteúdo anterior
    after: str | None      # como a IA deixou
    can: bool


def _key(path: Path | str) -> str:
    return os.path.normcase(os.path.abspath(path))


def _text(data: bytes) -> str | None:
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return None


class Undo:
    def __init__(self, folder: Path, store: Path) -> None:
        self.folder, self.store = Path(os.path.abspath(folder)), store
        self.turns: list[list[Change]] = []
        self.commands = False  # a IA rodou comandos nesta resposta
        self._index: dict[str, tuple[Path, Entry]] | None = {}
        self._failed: set[str] = set()
        self._seen: dict[str, tuple[Path, Entry]] = {}
        self._notes: dict[str, tuple[Path, bool, str | None]] = {}
        self._stored: dict[str, int] = {}
        self._lock = threading.Lock()
        _purge(store.parent)
        store.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------ cópias
    def _save(self, data: bytes) -> str | None:
        """Guarda o conteúdo; None se não couber."""
        sha = hashlib.sha256(data).hexdigest()
        if sha not in self._stored:
            if sum(self._stored.values()) + len(data) > MAX_STORE:
                return None
            (self.store / sha).write_bytes(data)
            self._stored[sha] = len(data)
        return sha

    def _entry(self, path: Path) -> Entry | None:
        """Copia um arquivo avulso. None = não existe."""
        try:
            info = os.lstat(path)
        except FileNotFoundError:
            return None
        except OSError:
            return Entry(-1, -1)
        entry = Entry(info.st_size, info.st_mtime_ns)
        if stat.S_ISREG(info.st_mode) and not _is_cloud(info) and info.st_size <= MAX_FILE:
            try:
                entry.sha = self._save(path.read_bytes())
            except OSError:
                pass
        return entry

    def _scan(self, old: dict[str, tuple[Path, Entry]]) -> dict[str, tuple[Path, Entry]] | None:
        """Estado da pasta; None se ela for grande demais para comparar com segurança."""
        found: dict[str, tuple[Path, Entry]] = {}
        todo: list[tuple[int, str]] = []
        limit = time.monotonic() + SCAN_SECONDS
        skip = _key(self.store.parent)

        def failed(err: OSError) -> None:
            if err.filename:
                self._failed.add(_key(err.filename) + os.sep)

        for root, dirs, files in os.walk(self.folder, onerror=failed):
            dirs[:] = [d for d in dirs if d.lower() not in SKIP_DIRS and _key(os.path.join(root, d)) != skip]
            if time.monotonic() > limit:
                return None
            for name in files:
                if len(found) >= MAX_FILES:
                    return None
                path = Path(root, name)
                key = _key(path)
                try:
                    info = os.lstat(path)
                except OSError:
                    found[key] = (path, Entry(-1, -1))
                    continue
                entry = Entry(info.st_size, info.st_mtime_ns)
                found[key] = (path, entry)
                before = old.get(key)
                if before and before[1].sha and (before[1].size, before[1].mtime) == (entry.size, entry.mtime):
                    entry.sha = before[1].sha
                elif stat.S_ISREG(info.st_mode) and not _is_cloud(info) and info.st_size <= MAX_FILE:
                    todo.append((info.st_size, key))
        limit = time.monotonic() + COPY_SECONDS
        for _, key in sorted(todo):  # os menores primeiro: cabem mais arquivos
            if time.monotonic() > limit:
                break
            path, entry = found[key]
            try:
                entry.sha = self._save(path.read_bytes())
            except OSError:
                pass
        return found

    # --------------------------------------------------------- durante a resposta
    def begin(self) -> None:
        self.commands, self._notes = False, {}
        if self._index is not None:
            self._index = self._scan(self._index)
        for key, (path, entry) in list(self._seen.items()):
            try:
                info = os.lstat(path)
                same = (info.st_size, info.st_mtime_ns) == (entry.size, entry.mtime)
            except OSError:
                same = False
            if not same:
                now = self._entry(path)
                if now:
                    self._seen[key] = (path, now)
                else:
                    del self._seen[key]

    def _path(self, path: object) -> Path | None:
        if not isinstance(path, str) or not path or "\0" in path:
            return None
        return Path(os.path.abspath(self.folder / path))

    def _known(self, key: str) -> Entry | None:
        found = (self._index or {}).get(key)
        return found[1] if found and found[1].sha else None

    def saw(self, path: object) -> None:
        """A IA leu este arquivo: guarda como está agora, antes de uma possível edição."""
        target = self._path(path)
        if target is None:
            return
        key = _key(target)
        if key in self._seen or key in self._notes or self._known(key) or len(self._seen) >= MAX_SEEN:
            return
        entry = self._entry(target)
        if entry:
            self._seen[key] = (target, entry)

    def wrote(self, path: object, created: bool = False, original: str | None = None) -> None:
        """A IA alterou este arquivo. Vale a primeira alteração da resposta."""
        target = self._path(path)
        if target is not None:
            self._notes.setdefault(_key(target), (target, created, original))

    def _before(self, key: str, original: str | None, now: bytes | None) -> str | None:
        seen = self._seen.get(key)
        sha = seen[1].sha if seen else None
        if original is None:
            return sha
        plain = original.replace("\r\n", "\n")
        if sha:
            copy = _text((self.store / sha).read_bytes())
            if copy is None or copy.replace("\r\n", "\n") == plain:
                return sha
        # O programa informa o texto com "\n": o fim de linha vem do arquivo atual.
        current = _text(now) if now is not None else ""
        if current is None or "\ufffd" in original:
            return None
        if "\r\n" in current and "\n" not in current.replace("\r\n", ""):
            plain = plain.replace("\n", "\r\n")
        return self._save(plain.encode("utf-8"))

    def finish(self) -> list[Change]:
        """Compara com o começo da resposta e guarda a lista do que mudou."""
        old, new = self._index, None
        if old is not None:
            new = self._scan(old)
        changes: list[Change] = []
        if old is not None and new is not None:
            for key in sorted(old.keys() | new.keys()):
                if key in self._notes and not (key in old and old[key][1].sha):
                    continue  # sem cópia da pasta: decide pelo que o programa informou
                if any(key.startswith(folder) for folder in self._failed):
                    continue
                path, before = old.get(key, (None, None))
                path, after = new.get(key, (path, None))
                if before and after and (before.size, before.mtime) == (after.size, after.mtime):
                    continue
                if before and after and before.sha and before.sha == after.sha:
                    continue
                kind = "created" if not before else "modified" if after else "deleted"
                if kind != "created" and not before.sha and key in self._seen:
                    before = self._seen[key][1]
                can = bool((not before or before.sha) and (not after or after.sha))
                changes.append(Change(path, kind, before.sha if before else None, after.sha if after else None, can))
        done = {_key(c.path) for c in changes}
        for key, (path, created, original) in self._notes.items():
            if key in done or (old is not None and new is not None and key in old and old[key][1].sha):
                continue
            after = self._entry(path)
            data = (self.store / after.sha).read_bytes() if after and after.sha else None
            # Arquivo que já existia no começo da resposta nunca é tratado como criado.
            created = created and key not in self._seen and not (old and key in old)
            before_sha = None if created else self._before(key, original, data)
            if after is None and created:
                continue  # criou e apagou
            if after and after.sha and after.sha == before_sha:
                continue
            kind = "created" if created else "modified" if after else "deleted"
            can = bool((created or before_sha) and (not after or after.sha))
            changes.append(Change(path, kind, before_sha, after.sha if after else None, can))
        self._index = new
        if changes:
            self.turns.append(changes)
        return changes

    def label(self, path: Path) -> str:
        """Nome mostrado no celular: relativo à pasta, ou completo se estiver fora dela."""
        try:
            return str(path.relative_to(self.folder))
        except ValueError:
            return str(path)

    # ----------------------------------------------------------------- reverter
    def revert(self, turn: int, files: list[int] | None = None) -> tuple[list[int], list[dict]]:
        if not 0 <= turn < len(self.turns):
            raise UndoError("Essas mudanças não existem mais.")
        changes = self.turns[turn]
        chosen = range(len(changes)) if files is None else sorted(set(files))
        if any(not 0 <= i < len(changes) for i in chosen):
            raise UndoError("Arquivo inválido.")
        done, failed = [], []
        with self._lock:
            for i in chosen:
                reason = self._revert(changes[i])
                if reason:
                    failed.append({"index": i, "reason": reason})
                else:
                    done.append(i)
        return done, failed

    def _revert(self, change: Change) -> str | None:
        """Motivo de não ter revertido, ou None se deu certo."""
        if not change.can:
            return "Sem cópia do conteúdo anterior."
        path = change.path
        try:
            if path.is_symlink():
                return "O arquivo virou um atalho."
            now = hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None
            if now == change.before:
                return None  # já está como antes
            if now != change.after:
                return "O arquivo mudou depois da resposta."
            if change.before is None:
                path.unlink()
            else:
                data = (self.store / change.before).read_bytes()
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
        except OSError:
            return "O Windows não deixou alterar o arquivo. Ele pode estar aberto em um programa."
        return None

    def close(self) -> None:
        shutil.rmtree(self.store, ignore_errors=True)


def _is_cloud(info: os.stat_result) -> bool:
    return bool(getattr(info, "st_file_attributes", 0) & _CLOUD)


def _purge(root: Path) -> None:
    """Apaga cópias esquecidas por um servidor que fechou sem limpar."""
    try:
        for item in root.iterdir():
            if item.is_dir() and time.time() - item.stat().st_mtime > OLD_SECONDS:
                shutil.rmtree(item, ignore_errors=True)
    except OSError:
        pass
