"""Supervisor: reinicia a API quando ela cai ou trava. Tudo falso: nenhum processo real."""

from __future__ import annotations

import pytest

from app.supervisor import Policy, Supervisor


class Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.now += seconds


class FakeProc:
    """Processo que cai em `dies_at` (segundos do relógio) ou nunca."""

    def __init__(self, clock: Clock, pid: int, dies_at: float | None = None, code: int = 1) -> None:
        self.clock, self.pid, self.dies_at, self.code = clock, pid, dies_at, code
        self.killed = False

    def poll(self) -> int | None:
        if self.killed:
            return -9
        if self.dies_at is not None and self.clock.now >= self.dies_at:
            return self.code
        return None

    def wait(self, timeout: float | None = None) -> int:
        return self.poll() or 0


POLICY = Policy(health_url="http://127.0.0.1:8000/api/health")


def make(clock: Clock, scripts: list[dict], probe=lambda url, t: True, sleeps: list[float] | None = None):
    """scripts: um dict por processo iniciado: {'life': segundos até cair (None = nunca)}."""
    procs: list[FakeProc] = []
    logs: list[str] = []

    def spawn(cmd):
        i = len(procs)
        life = scripts[i].get("life") if i < len(scripts) else None
        p = FakeProc(clock, pid=1000 + i, dies_at=None if life is None else clock.now + life)
        procs.append(p)
        return p

    def kill(p):
        p.killed = True

    def sleep(seconds):
        if sleeps is not None and seconds >= 1:
            sleeps.append(seconds)
        clock.sleep(seconds)

    sup = Supervisor(["api"], POLICY, spawn=spawn, probe=probe, kill=kill, sleep=sleep, clock=clock, log=logs.append)
    return sup, procs, logs


def test_restarts_when_api_crashes():
    clock = Clock()
    sup, procs, logs = make(clock, [{"life": 3}, {"life": 3}, {"life": 3}])
    assert sup.run(max_restarts=2) == 1
    assert len(procs) == 3
    assert "A API parou (código 1)" in logs[0]
    assert "reinício nº 1" in logs[0]


def test_backoff_doubles_up_to_the_limit_and_resets_when_stable():
    clock = Clock()
    sleeps: list[float] = []
    lives = [{"life": 3}] * 7 + [{"life": 120}, {"life": 3}]
    sup, procs, _ = make(clock, lives, sleeps=sleeps)
    sup.run(max_restarts=8)
    assert sleeps == [1, 2, 4, 8, 16, 30, 30, 1]


def test_restarts_when_api_hangs():
    clock = Clock()
    state = {"answering": True}

    def probe(url, timeout):
        assert url == POLICY.health_url
        return state["answering"]

    sup, procs, logs = make(clock, [{"life": None}, {"life": 2}], probe=probe)
    # Responde no começo, depois trava (processo vivo, sem resposta).
    orig_sleep = sup.sleep

    def sleep(seconds):
        orig_sleep(seconds)
        if clock.now > 30 and len(procs) == 1:
            state["answering"] = False

    sup.sleep = sleep
    sup.run(max_restarts=1)
    assert procs[0].killed
    assert "travou" in logs[0]
    assert "3 verificações" in logs[0]


def test_restarts_when_api_never_answers_after_starting():
    clock = Clock()
    sup, procs, logs = make(clock, [{"life": None}, {"life": 1}], probe=lambda url, t: False)
    sup.run(max_restarts=1)
    assert procs[0].killed
    assert "não respondeu em 45s" in logs[0]


def test_ctrl_c_stops_without_restarting():
    clock = Clock()
    sup, procs, logs = make(clock, [{"life": None}])

    def sleep(seconds):
        clock.sleep(seconds)
        if clock.now > 5:
            raise KeyboardInterrupt

    sup.sleep = sleep
    assert sup.run() == 0
    assert len(procs) == 1
    assert logs == ["Encerrado (Ctrl+C)."]


def test_ctrl_c_during_backoff_does_not_start_again():
    clock = Clock()
    sup, procs, logs = make(clock, [{"life": 1}])
    orig = sup.sleep

    def sleep(seconds):
        if seconds >= 1:  # a espera entre tentativas
            raise KeyboardInterrupt
        orig(seconds)

    sup.sleep = sleep
    assert sup.run() == 0
    assert len(procs) == 1


def test_logs_when_api_is_back():
    clock = Clock()
    sup, procs, logs = make(clock, [{"life": 1}, {"life": 30}])
    sup.run(max_restarts=1)
    assert any("voltou a responder" in m for m in logs)


def test_hint_only_after_repeated_failures_without_answer():
    clock = Clock()
    sup, procs, logs = make(clock, [{"life": 30}] * 3, probe=lambda url, t: False)
    sup.run(max_restarts=2)
    assert "porta ocupada" not in logs[0]  # uma queda só pode ser acaso
    assert "porta ocupada" in logs[1]


def test_no_hint_when_it_was_answering():
    clock = Clock()
    sup, procs, logs = make(clock, [{"life": 30}] * 3)
    sup.run(max_restarts=2)
    assert not any("porta ocupada" in m for m in logs)
