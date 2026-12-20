"""Tela remota SOMENTE PARA VER, com chat entre os aparelhos que estão vendo.

- Não existe nenhuma rota de mouse ou teclado: ninguém controla o PC por aqui.
- Enquanto houver alguém vendo, o PC mostra um aviso fixo no topo da tela
  (decisão do projeto: nunca visualizar em silêncio).
- O chat é entre os aparelhos pareados que estão na tela remota. Fica só na
  memória (some ao reiniciar) e nunca é enviado à IA.
"""

from __future__ import annotations

import io
import itertools
import json
import socket
import re
import subprocess
import sys
import threading
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from app.core.db import iso, now

VIEWER_TIMEOUT = 6.0      # sem pedir quadro por 6 s = saiu
MAX_MESSAGES = 100
MAX_TEXT = 500
FRAME_MAX_WIDTH = 1280
FRAME_QUALITY = 60


@dataclass
class Viewer:
    device_id: str
    name: str
    last_seen: float


@dataclass(frozen=True)
class Message:
    id: int
    device_id: str
    device_name: str
    text: str
    sent_at: str


def clean_message(text: str) -> str:
    text = re.sub(r"[\x00-\x08\x0b-\x1f\x7f\u200b-\u200f\u202a-\u202e\u2066-\u2069]", "", text)
    return text.strip()[:MAX_TEXT]


class ScreenRoom:
    def __init__(self) -> None:
        self._viewers: dict[str, Viewer] = {}
        self._messages: deque[Message] = deque(maxlen=MAX_MESSAGES)
        self._ids = itertools.count(1)
        self._lock = threading.Lock()

    def _expire(self, t: float) -> None:
        for dev in [d for d, v in self._viewers.items() if t - v.last_seen > VIEWER_TIMEOUT]:
            del self._viewers[dev]

    def touch(self, device_id: str, name: str) -> bool:
        """Marca o aparelho como vendo. True se acabou de entrar."""
        t = time.monotonic()
        with self._lock:
            self._expire(t)
            new = device_id not in self._viewers
            self._viewers[device_id] = Viewer(device_id, name, t)
        self._notify()
        if new:
            chat_window.joined(name)  # abre o chat no PC: quem está nele já pode escrever
        return new

    def leave(self, device_id: str) -> None:
        with self._lock:
            self._viewers.pop(device_id, None)
        self._notify()

    def _notify(self) -> None:
        names = self.viewer_names()
        indicator.update(names)
        if not names:
            chat_window.close()

    def viewers(self) -> list[Viewer]:
        with self._lock:
            self._expire(time.monotonic())
            return sorted(self._viewers.values(), key=lambda v: v.name)

    def viewer_names(self) -> list[str]:
        with self._lock:
            self._expire(time.monotonic())
            return sorted(v.name for v in self._viewers.values())

    def post(self, device_id: str, name: str, text: str) -> Message | None:
        text = clean_message(text)
        if not text:
            return None
        msg = Message(next(self._ids), device_id, name, text, iso(now()))
        with self._lock:
            self._messages.append(msg)
        chat_window.show(msg)
        return msg

    def recent(self, limit: int = 20) -> list[Message]:
        with self._lock:
            return list(self._messages)[-limit:]

    def messages_after(self, after: int) -> list[Message]:
        with self._lock:
            return [m for m in self._messages if m.id > after]

    def reset(self) -> None:
        with self._lock:
            self._viewers.clear()
            self._messages.clear()


def banner_text(names: list[str]) -> str:
    if not names:
        return ""
    who = names[0] if len(names) == 1 else f"{len(names)} aparelhos"
    return f"●  Sua tela está sendo vista remotamente por {who}  (somente visualização)"


class ScreenIndicator:
    """Mostra a faixa de aviso no PC enquanto alguém vê a tela.

    A faixa é um processo separado (app/screen_indicator.py): se o servidor
    cair, a entrada padrão dela fecha e ela some sozinha.
    """

    def __init__(
        self,
        banner: Callable[[list[str]], str] = banner_text,
        current_names: Callable[[], list[str]] | None = None,
        on_empty: Callable[[], None] | None = None,
    ) -> None:
        self._proc: subprocess.Popen[str] | None = None
        self._last = ""
        self._lock = threading.Lock()
        # Também usada pelo terminal remoto (terminal_service), com outro texto.
        self._banner = banner
        self._current_names = current_names or (lambda: room.viewer_names())
        self._on_empty = on_empty if on_empty is not None else (lambda: chat_window.close())

    def update(self, names: list[str]) -> None:
        text = self._banner(names)
        if not text:
            self._on_empty()  # tela: ninguém vendo, a janela de chat do PC fecha junto
        with self._lock:
            if not text:
                self._stop()
                return
            if self._proc is None or self._proc.poll() is not None:
                self._start()
            if text != self._last and self._proc and self._proc.stdin:
                try:
                    self._proc.stdin.write(text + "\n")
                    self._proc.stdin.flush()
                    self._last = text
                except OSError:
                    self._proc = None

    def _start(self) -> None:
        self._last = ""
        try:
            self._proc = subprocess.Popen(
                [sys.executable, "-m", "app.screen_indicator"],
                stdin=subprocess.PIPE, text=True, encoding="utf-8",
                cwd=str(Path(__file__).resolve().parents[2]),
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except OSError:
            self._proc = None
            return
        threading.Thread(target=self._watch, args=(self._proc,), name="screen-indicator", daemon=True).start()

    def _watch(self, proc: subprocess.Popen[str]) -> None:
        # Aparelhos que fecham o app sem avisar expiram; aí a faixa some.
        while proc.poll() is None:
            time.sleep(2)
            if self._proc is not proc:
                return
            self.update(self._current_names())

    def _stop(self) -> None:
        proc, self._proc, self._last = self._proc, None, ""
        if proc is None:
            return
        try:
            if proc.stdin:
                proc.stdin.close()
            proc.wait(timeout=3)
        except (OSError, subprocess.TimeoutExpired):
            proc.kill()

    def close(self) -> None:
        with self._lock:
            self._stop()


PC_DEVICE_ID = "pc"


def pc_name() -> str:
    return f"PC ({socket.gethostname()})"


class PcChatWindow:
    """Janela de chat no PC (app/screen_chat_window.py), com visual de terminal.

    NÃO é o cmd: só exibe texto e devolve o que a pessoa no PC digita, que vira
    mensagem do chat (nada é executado). Abre assim que um aparelho começa a
    ver a tela (o PC pode escrever primeiro) e fecha quando ninguém mais vê.
    """

    def __init__(self) -> None:
        self._proc: subprocess.Popen[str] | None = None
        self._lock = threading.Lock()

    def _running(self) -> bool:
        return self._proc is not None and self._proc.poll() is None

    def _ensure(self, before_id: int | None = None) -> bool:
        """Abre a janela se preciso, já com as mensagens anteriores."""
        if self._running():
            return True
        if not self._start():
            return False
        for m in room.recent():
            if before_id is None or m.id < before_id:
                self._write(m)
        return True

    def joined(self, name: str) -> None:
        with self._lock:
            if self._ensure():
                self._send({"system": True, "text": f"{name} começou a ver a tela. Escreva abaixo para conversar."})

    def show(self, msg: Message) -> None:
        with self._lock:
            if self._ensure(before_id=msg.id):
                self._write(msg)

    def _write(self, m: Message) -> None:
        self._send({"name": m.device_name, "text": m.text, "time": _local_time(m.sent_at), "pc": m.device_id == PC_DEVICE_ID})

    def _send(self, line: dict) -> None:
        if not self._proc or not self._proc.stdin:
            return
        try:
            self._proc.stdin.write(json.dumps(line, ensure_ascii=False) + "\n")
            self._proc.stdin.flush()
        except OSError:
            self._proc = None

    def _start(self) -> bool:
        try:
            self._proc = subprocess.Popen(
                [sys.executable, "-m", "app.screen_chat_window"],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8",
                cwd=str(Path(__file__).resolve().parents[2]),
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except OSError:
            self._proc = None
            return False
        threading.Thread(target=self._replies, args=(self._proc,), name="pc-chat", daemon=True).start()
        return True

    def _replies(self, proc: subprocess.Popen[str]) -> None:
        # Respostas digitadas no PC → mensagens do chat (como texto, nunca comando).
        assert proc.stdout is not None
        for line in proc.stdout:
            try:
                text = json.loads(line).get("text", "")
            except ValueError:
                continue
            if isinstance(text, str):
                room.post(PC_DEVICE_ID, pc_name(), text)

    def close(self) -> None:
        with self._lock:
            proc, self._proc = self._proc, None
        if proc is None:
            return
        try:
            if proc.stdin:
                proc.stdin.close()
            proc.wait(timeout=3)
        except (OSError, subprocess.TimeoutExpired):
            proc.kill()


def _local_time(iso_text: str) -> str:
    from datetime import datetime

    try:
        return datetime.fromisoformat(iso_text.replace("Z", "+00:00")).astimezone().strftime("%H:%M")
    except ValueError:
        return ""


room = ScreenRoom()
indicator = ScreenIndicator()
chat_window = PcChatWindow()


def frame_jpeg(raw_rgb: bytes, size: tuple[int, int], max_width: int = FRAME_MAX_WIDTH) -> bytes:
    """Reduz e comprime o quadro para JPEG (leve para os dados móveis)."""
    from PIL import Image

    img = Image.frombytes("RGB", size, raw_rgb)
    if img.width > max_width:
        img = img.resize((max_width, round(img.height * max_width / img.width)), Image.Resampling.BILINEAR)
    out = io.BytesIO()
    img.save(out, "JPEG", quality=FRAME_QUALITY, optimize=False)
    return out.getvalue()
