"""Desligamento agendado para um dia e hora exatos (um por vez).

O horário fica no banco, então sobrevive a reinícios do Paradgma. Quem dispara é
o servidor: 60 s antes, pede ao Windows para desligar na hora marcada (o Windows
mostra o aviso). Com o Paradgma fechado nada acontece, e um horário que já passou
(PC desligado ou suspenso) é ignorado, nunca executado atrasado.
"""

from __future__ import annotations

import math
import threading
from dataclasses import dataclass
from datetime import datetime, timedelta

from app.core.db import connect, iso, now, parse_iso
from app.services import history_service, pc_service

WARN_SECONDS = pc_service.SHUTDOWN_DELAY_SECONDS
MIN_AHEAD = timedelta(minutes=2)
MAX_AHEAD = timedelta(days=365)
POLL_SECONDS = 5.0


class ScheduleError(Exception):
    pass


@dataclass(frozen=True)
class Schedule:
    at: datetime
    device_id: str | None
    warning: bool = False  # True = o Windows já está contando os segundos finais


_lock = threading.Lock()
_firing: Schedule | None = None  # já entregue ao Windows, ainda cancelável


def _read() -> Schedule | None:
    with connect() as db:
        row = db.execute("SELECT at, device_id FROM shutdown_schedule WHERE id = 1").fetchone()
    return Schedule(parse_iso(row["at"]), row["device_id"]) if row else None


def _clear() -> bool:
    with connect() as db:
        return db.execute("DELETE FROM shutdown_schedule WHERE id = 1").rowcount == 1


def current() -> Schedule | None:
    if _firing and _firing.at > now():
        return _firing
    return _read()


def label(at: datetime) -> str:
    return at.astimezone().strftime("%d/%m/%Y às %H:%M")  # horário do PC


def set_schedule(at: datetime, device_id: str) -> Schedule:
    global _firing
    ahead = at - now()
    if ahead < MIN_AHEAD:
        raise ScheduleError("Escolha um horário pelo menos 2 minutos à frente.")
    if ahead > MAX_AHEAD:
        raise ScheduleError("Escolha uma data dentro de 1 ano.")
    with _lock:
        if _firing and _firing.at > now():
            raise ScheduleError("O PC já está desligando. Cancele antes de agendar outro horário.")
        _firing = None
        history_service.record(device_id, "Agendar desligamento", "completed", f"PC será desligado em {label(at)}.")
        with connect() as db:
            db.execute(
                "INSERT INTO shutdown_schedule (id, at, device_id) VALUES (1, ?, ?) "
                "ON CONFLICT(id) DO UPDATE SET at = excluded.at, device_id = excluded.device_id",
                (iso(at), device_id),
            )
    return Schedule(at, device_id)


def cancel(device_id: str | None) -> bool:
    global _firing
    with _lock:
        cancelled = _clear()
        if _firing and _firing.at > now():
            cancelled = pc_service.backend.cancel_shutdown() or cancelled
        _firing = None
    if cancelled:
        history_service.record(device_id, "Cancelar o desligamento agendado", "completed", "Desligamento cancelado.")
    return cancelled


def forget_firing() -> None:
    """O desligamento do Windows foi cancelado por outro caminho."""
    global _firing
    _firing = None


def tick() -> float:
    """Dispara o que estiver na hora. Devolve quantos segundos esperar até olhar de novo."""
    global _firing
    with _lock:
        plan = _read()
        if plan is None:
            return POLL_SECONDS
        left = (plan.at - now()).total_seconds()
        if left > WARN_SECONDS:
            return min(POLL_SECONDS, left - WARN_SECONDS)
        # Apaga ANTES de executar: nunca dispara duas vezes, nem depois de religar o PC.
        _clear()
        task = history_service.record(plan.device_id, "Desligar o PC (agendado)")
        if left <= 0:
            history_service.finish(task, "failed", f"O horário ({label(plan.at)}) passou com o PC ou o Paradgma parado.")
            return POLL_SECONDS
        try:
            pc_service.backend.shutdown(max(1, math.ceil(left)))
        except Exception as err:  # noqa: BLE001 - o agendador nunca para
            message = str(err) if isinstance(err, pc_service.PcError) else "O Windows não respondeu a esse comando."
            history_service.finish(task, "failed", message)
            return POLL_SECONDS
        _firing = Schedule(plan.at, plan.device_id, warning=True)
        history_service.finish(task, "completed", f"PC desligando em {label(plan.at)}.")
    return POLL_SECONDS


class Scheduler:
    def __init__(self) -> None:
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="shutdown-schedule", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    def _run(self) -> None:
        wait = 0.0
        while not self._stop.wait(wait):
            try:
                wait = max(0.2, tick())
            except Exception:  # noqa: BLE001 - ex.: banco ocupado; tenta de novo
                wait = POLL_SECONDS


scheduler = Scheduler()
