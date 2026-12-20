"""Terminal remoto: o cmd (ou PowerShell) do PC aberto no celular.

Segurança (docs/pt/seguranca.md, "Terminal remoto"):
- Desligado por padrão: só funciona com `[terminal] enabled = true` no config.toml.
- Cada acesso exige uma senha gerada NO PC (`paradgma remote terminal authorize`),
  ligada ao aparelho que pediu, de uso único e com validade curta. Prova que há
  alguém no PC autorizando.
- A sessão vale enquanto a tela do terminal estiver aberta no celular, com tempo
  máximo e tempo parado configuráveis. Nada fica salvo no aparelho.
- O PC mostra uma faixa de aviso enquanto houver terminal aberto.
- A IA nunca usa o terminal: não existe ferramenta para isso.

Os pedidos, as senhas (só o hash) e o pedido de "encerrar tudo" ficam no banco,
porque o comando `paradgma` roda em outro processo. As sessões ficam na memória
do servidor e terminam junto com ele.
"""

from __future__ import annotations

import hashlib
import os
import secrets
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import timedelta
from pathlib import Path
from typing import Protocol

from app.core.db import connect, iso, now, parse_iso
from app.services import history_service
from app.services.auth_service import PAIR_ALPHABET, list_devices, normalize_code
from app.services.screen_service import ScreenIndicator

CODE_LENGTH = 8
REQUEST_MINUTES = 10          # pedido do celular esperando a senha
MAX_SESSIONS = 3              # sessões abertas ao mesmo tempo (todos os aparelhos)
MAX_BUFFER = 256 * 1024       # saída guardada para o celular buscar (caracteres)
MAX_INPUT = 4096              # caracteres por envio
REAP_SECONDS = 2.0

SHELLS = {
    "cmd": ["cmd.exe"],
    "powershell": ["powershell.exe", "-NoLogo"],
}


def _hash(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


# ---------------------------------------------------------------------------
# Pedidos e senhas (banco: usados pelo servidor e pelo comando paradgma)


@dataclass(frozen=True)
class AccessRequest:
    device_id: str
    device_name: str
    requested_at: str


def request_access(device_id: str, device_name: str) -> None:
    """O celular tocou em "Pedir acesso": fica esperando a senha gerada no PC."""
    with connect() as db:
        db.execute(
            "INSERT INTO terminal_requests (device_id, device_name, requested_at) VALUES (?, ?, ?) "
            "ON CONFLICT(device_id) DO UPDATE SET device_name = excluded.device_name, requested_at = excluded.requested_at",
            (device_id, device_name[:60], iso(now())),
        )


def pending_requests() -> list[AccessRequest]:
    limit = iso(now() - timedelta(minutes=REQUEST_MINUTES))
    with connect() as db:
        db.execute("DELETE FROM terminal_requests WHERE requested_at < ?", (limit,))
        rows = db.execute(
            "SELECT device_id, device_name, requested_at FROM terminal_requests ORDER BY requested_at DESC"
        ).fetchall()
    return [AccessRequest(r["device_id"], r["device_name"], r["requested_at"]) for r in rows]


def has_pending_request(device_id: str) -> bool:
    return any(r.device_id == device_id for r in pending_requests())


def create_code(device_id: str, minutes: int) -> tuple[str, str]:
    """Senha de uso único para ESTE aparelho. Retorna (senha, expira_em ISO)."""
    code = "".join(secrets.choice(PAIR_ALPHABET) for _ in range(CODE_LENGTH))
    expires = iso(now() + timedelta(minutes=minutes))
    with connect() as db:
        db.execute("DELETE FROM terminal_codes WHERE expires_at < ? OR used = 1", (iso(now()),))
        # Uma senha válida por aparelho: gerar outra invalida a anterior.
        db.execute("DELETE FROM terminal_codes WHERE device_id = ?", (device_id,))
        db.execute(
            "INSERT INTO terminal_codes (code_hash, device_id, expires_at) VALUES (?, ?, ?)",
            (_hash(code), device_id, expires),
        )
    return code, expires


def consume_code(device_id: str, code: str) -> bool:
    code = normalize_code(code)
    if len(code) != CODE_LENGTH:
        return False
    with connect() as db:
        # UPDATE condicional: só um pedido consegue usar a senha, mesmo em paralelo.
        used = db.execute(
            "UPDATE terminal_codes SET used = 1 WHERE code_hash = ? AND device_id = ? AND used = 0 AND expires_at >= ?",
            (_hash(code), device_id, iso(now())),
        ).rowcount
        if used == 1:
            db.execute("DELETE FROM terminal_requests WHERE device_id = ?", (device_id,))
    return used == 1


def request_close_all() -> None:
    """Comando do PC: encerra todas as sessões abertas (o servidor confere a cada 2 s)."""
    with connect() as db:
        db.execute(
            "INSERT INTO terminal_control (key, value) VALUES ('close_before', ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (iso(now()),),
        )
        db.execute("DELETE FROM terminal_requests")
        db.execute("DELETE FROM terminal_codes")


def close_requested_at() -> str | None:
    with connect() as db:
        row = db.execute("SELECT value FROM terminal_control WHERE key = 'close_before'").fetchone()
    return row["value"] if row else None


# ---------------------------------------------------------------------------
# Sessões (memória do servidor)


class Pty(Protocol):
    def read(self, size: int) -> str: ...
    def write(self, data: str) -> object: ...
    def setwinsize(self, rows: int, cols: int) -> None: ...
    def isalive(self) -> bool: ...
    def terminate(self, force: bool = False) -> object: ...


def _clean_env() -> dict[str, str]:
    # O terminal não herda a configuração nem as chaves de IA do servidor.
    return {k: v for k, v in os.environ.items() if not k.upper().startswith("PARADGMA_")}


def spawn_shell(shell: str, cols: int, rows: int) -> Pty:
    from winpty import PtyProcess  # só existe no Windows

    argv = SHELLS[shell]
    return PtyProcess.spawn(argv, cwd=str(Path.home()), env=_clean_env(), dimensions=(rows, cols))


class TerminalError(Exception):
    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status


@dataclass
class Session:
    token_hash: str
    device_id: str
    device_name: str
    shell: str
    pty: Pty
    started: float = field(default_factory=time.monotonic)
    started_at: str = field(default_factory=lambda: iso(now()))
    last_input: float = field(default_factory=time.monotonic)
    chunks: list[tuple[int, str]] = field(default_factory=list)  # (posição inicial, texto)
    end: int = 0                 # posição depois do último caractere recebido
    closed_reason: str | None = None
    cond: threading.Condition = field(default_factory=threading.Condition)

    def append(self, data: str) -> None:
        with self.cond:
            self.chunks.append((self.end, data))
            self.end += len(data)
            size = sum(len(c) for _, c in self.chunks)
            while self.chunks and size > MAX_BUFFER:
                size -= len(self.chunks.pop(0)[1])
            self.cond.notify_all()

    def output_after(self, after: int) -> tuple[str, int]:
        """Texto a partir da posição `after` (o que já saiu do buffer é pulado)."""
        parts = []
        for start, text in self.chunks:
            stop = start + len(text)
            if stop <= after:
                continue
            parts.append(text[max(0, after - start):])
        return "".join(parts), self.end


def terminal_banner(names: list[str]) -> str:
    if not names:
        return ""
    who = names[0] if len(names) == 1 else f"{len(names)} aparelhos"
    return f"●  Terminal deste PC aberto remotamente por {who}"


class TerminalManager:
    def __init__(self, spawner: Callable[[str, int, int], Pty] = spawn_shell) -> None:
        self._spawner = spawner
        self._sessions: dict[str, Session] = {}
        self._lock = threading.Lock()
        self._reaper: threading.Thread | None = None
        self.indicator = ScreenIndicator(
            banner=terminal_banner, current_names=self.device_names, on_empty=lambda: None
        )

    # --- consulta ---

    def device_names(self) -> list[str]:
        with self._lock:
            return [s.device_name for s in self._sessions.values() if s.closed_reason is None]

    def active_count(self) -> int:
        return len(self.device_names())

    def get(self, token: str | None, device_id: str) -> Session:
        if not token:
            raise TerminalError(401, "Sessão do terminal não informada.")
        with self._lock:
            session = self._sessions.get(_hash(token))
        if session is None or session.device_id != device_id:
            raise TerminalError(401, "Sessão do terminal encerrada. Peça acesso de novo.")
        return session

    # --- ciclo de vida ---

    def open(self, device_id: str, device_name: str, shell: str, cols: int, rows: int) -> str:
        self.close_device(device_id, "Uma nova sessão foi aberta neste aparelho.")
        with self._lock:
            if sum(1 for s in self._sessions.values() if s.closed_reason is None) >= MAX_SESSIONS:
                raise TerminalError(429, f"Já há {MAX_SESSIONS} terminais abertos neste PC.")
        try:
            pty = self._spawner(shell, cols, rows)
        except Exception as err:  # noqa: BLE001 - sem pywinpty, shell ausente etc.
            raise TerminalError(503, f"Não foi possível abrir o {shell} neste PC.") from err
        token = secrets.token_urlsafe(32)
        session = Session(token_hash=_hash(token), device_id=device_id, device_name=device_name, shell=shell, pty=pty)
        with self._lock:
            self._sessions[session.token_hash] = session
        threading.Thread(target=self._read_loop, args=(session,), name="terminal-read", daemon=True).start()
        self._ensure_reaper()
        self.indicator.update(self.device_names())
        history_service.record(device_id, f"Abrir o terminal remoto ({shell})", "completed", "Sessão aberta com senha gerada no PC.")
        return token

    def _read_loop(self, session: Session) -> None:
        while session.closed_reason is None:
            try:
                data = session.pty.read(4096)
            except (EOFError, OSError):
                break
            if data:
                session.append(data)
            elif not session.pty.isalive():
                break
        self.close(session, f"O {session.shell} foi encerrado no PC.")

    def close(self, session: Session, reason: str) -> None:
        with session.cond:
            if session.closed_reason is not None:
                return
            session.closed_reason = reason
            session.cond.notify_all()
        try:
            session.pty.terminate(force=True)
        except Exception:  # noqa: BLE001 - já encerrado
            pass
        with self._lock:
            self._sessions.pop(session.token_hash, None)
        minutes = max(1, round((time.monotonic() - session.started) / 60))
        history_service.record(session.device_id, "Fechar o terminal remoto", "completed", f"{reason} (cerca de {minutes} min).")
        self.indicator.update(self.device_names())

    def close_device(self, device_id: str, reason: str) -> None:
        with self._lock:
            sessions = [s for s in self._sessions.values() if s.device_id == device_id]
        for s in sessions:
            self.close(s, reason)

    def close_all(self, reason: str) -> None:
        with self._lock:
            sessions = list(self._sessions.values())
        for s in sessions:
            self.close(s, reason)
        self.indicator.close()

    # --- uso ---

    def write(self, session: Session, data: str) -> None:
        if session.closed_reason is not None:
            raise TerminalError(410, session.closed_reason)
        session.last_input = time.monotonic()
        session.pty.write(data)

    def resize(self, session: Session, cols: int, rows: int) -> None:
        if session.closed_reason is None:
            session.pty.setwinsize(rows, cols)

    def read(self, session: Session, after: int, wait: float) -> tuple[str, int, str | None]:
        """Saída nova depois de `after`. Espera até `wait` segundos se não houver nada."""
        with session.cond:
            if session.end <= after and session.closed_reason is None:
                session.cond.wait(timeout=wait)
            data, end = session.output_after(after)
            return data, end, session.closed_reason

    # --- limites (tempo máximo, tempo parado, "encerrar tudo" pelo PC) ---

    def _ensure_reaper(self) -> None:
        if self._reaper and self._reaper.is_alive():
            return
        self._reaper = threading.Thread(target=self._reap_loop, name="terminal-reaper", daemon=True)
        self._reaper.start()

    def _reap_loop(self) -> None:
        while True:
            time.sleep(REAP_SECONDS)
            with self._lock:
                sessions = list(self._sessions.values())
            if not sessions:
                return
            self.reap(sessions)

    def reap(self, sessions: list[Session] | None = None) -> None:
        from app.core.config import get_settings

        cfg = get_settings().terminal
        if sessions is None:
            with self._lock:
                sessions = list(self._sessions.values())
        close_before = close_requested_at()
        paired = {d.id for d in list_devices()}
        t = time.monotonic()
        for s in sessions:
            if s.device_id not in paired:
                self.close(s, "Este aparelho foi removido no PC.")
            elif not cfg.enabled:
                self.close(s, "O terminal remoto foi desativado no PC.")
            elif close_before and parse_iso(s.started_at) <= parse_iso(close_before):
                self.close(s, "Sessão encerrada pelo PC.")
            elif t - s.started > cfg.session_minutes * 60:
                self.close(s, f"Tempo máximo de {cfg.session_minutes} min atingido.")
            elif t - s.last_input > cfg.idle_minutes * 60:
                self.close(s, f"Sessão parada por mais de {cfg.idle_minutes} min.")


manager = TerminalManager()
