"""Métricas do PC e alertas determinísticos (docs/pt/arquitetura.md, "PC Insights").

Os alertas são calculados SÓ pelo código, com limites fixos. A IA, quando
existir, apenas explica o texto; nunca decide nem executa nada aqui.
"""

from __future__ import annotations

import os
import socket
import threading
import time
from collections import deque
from dataclasses import dataclass, field

import psutil

from app.core.db import iso, now

SAMPLE_SECONDS = 5
CPU_WINDOW_SECONDS = 5 * 60
_PROCESSES_ACTION = {"label": "Ver processos", "href": "/processes"}

# (atenção, crítico)
CPU_LIMITS = (85, 95)        # % sustentado por 5 min
RAM_LIMITS = (85, 95)        # %
DISK_FREE_LIMITS = (15, 5)   # % livre (abaixo de)
TEMP_LIMITS = (80, 90)       # °C
BATTERY_LIMITS = (20, 10)    # % sem carregador (abaixo de)


@dataclass
class Snapshot:
    cpu_percent: float
    ram_percent: float
    ram_used_gb: float
    ram_total_gb: float
    disk_percent: float
    disk_free_gb: float
    temperature_c: float | None
    battery_percent: float | None
    battery_charging: bool | None
    # Amostras de CPU dos últimos 5 minutos: (instante, %).
    cpu_history: list[tuple[float, float]] = field(default_factory=list)


def _level_above(value: float, limits: tuple[float, float]) -> str | None:
    return "critical" if value > limits[1] else "warning" if value > limits[0] else None


def _level_below(value: float, limits: tuple[float, float]) -> str | None:
    return "critical" if value < limits[1] else "warning" if value < limits[0] else None


def evaluate(s: Snapshot, at: float | None = None) -> list[dict]:
    """Regras fixas → alertas. Função pura (testável)."""
    alerts: list[dict] = []
    at = time.monotonic() if at is None else at

    # CPU: só alerta se houver amostras cobrindo a janela inteira de 5 min.
    window = [cpu for t, cpu in s.cpu_history if at - t <= CPU_WINDOW_SECONDS]
    covered = bool(s.cpu_history) and at - s.cpu_history[0][0] >= CPU_WINDOW_SECONDS - SAMPLE_SECONDS
    if covered and window:
        level = _level_above(min(window), CPU_LIMITS)
        if level:
            limit = CPU_LIMITS[1] if level == "critical" else CPU_LIMITS[0]
            alerts.append({
                "metric": "cpu", "level": level, "action": _PROCESSES_ACTION,
                "message": f"CPU acima de {limit}% há 5 minutos ({round(s.cpu_percent)}%).",
            })

    if level := _level_above(s.ram_percent, RAM_LIMITS):
        alerts.append({
            "metric": "ram", "level": level, "action": _PROCESSES_ACTION,
            "message": f"Memória RAM em {round(s.ram_percent)}% ({s.ram_used_gb:.1f} de {s.ram_total_gb:.0f} GB).",
        })

    free = 100 - s.disk_percent
    if level := _level_below(free, DISK_FREE_LIMITS):
        alerts.append({
            "metric": "disk", "level": level,
            "message": f"Disco do sistema com só {free:.0f}% livre ({s.disk_free_gb:.0f} GB).",
        })

    if s.temperature_c is not None and (level := _level_above(s.temperature_c, TEMP_LIMITS)):
        alerts.append({
            "metric": "temperature", "level": level, "action": _PROCESSES_ACTION,
            "message": f"Temperatura da CPU em {round(s.temperature_c)} °C.",
        })

    if s.battery_percent is not None and s.battery_charging is False:
        if level := _level_below(s.battery_percent, BATTERY_LIMITS):
            alerts.append({
                "metric": "battery", "level": level,
                "message": f"Bateria em {round(s.battery_percent)}% e fora da tomada.",
            })
    return alerts


class CpuSampler:
    """Amostra a CPU a cada 5 s em segundo plano (para a regra "por 5 minutos")."""

    def __init__(self) -> None:
        self._samples: deque[tuple[float, float]] = deque()
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        psutil.cpu_percent(interval=None)  # primeira leitura serve só de referência
        self._thread = threading.Thread(target=self._run, name="cpu-sampler", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    def _run(self) -> None:
        while not self._stop.wait(SAMPLE_SECONDS):
            self.add(time.monotonic(), psutil.cpu_percent(interval=None))

    def add(self, at: float, value: float) -> None:
        with self._lock:
            self._samples.append((at, value))
            while self._samples and at - self._samples[0][0] > CPU_WINDOW_SECONDS:
                self._samples.popleft()

    def history(self) -> list[tuple[float, float]]:
        with self._lock:
            return list(self._samples)


sampler = CpuSampler()


def _system_drive() -> str:
    return (os.environ.get("SystemDrive", "C:") + "\\") if os.name == "nt" else "/"


def collect() -> Snapshot:
    history = sampler.history()
    cpu = history[-1][1] if history else psutil.cpu_percent(interval=0.3)
    mem = psutil.virtual_memory()
    disk = psutil.disk_usage(_system_drive())
    battery = psutil.sensors_battery()
    return Snapshot(
        cpu_percent=round(cpu, 1),
        ram_percent=round(mem.percent, 1),
        ram_used_gb=round((mem.total - mem.available) / 1024**3, 1),
        ram_total_gb=round(mem.total / 1024**3, 1),
        disk_percent=round(disk.percent, 1),
        disk_free_gb=round(disk.free / 1024**3, 1),
        # No Windows o psutil não lê sensores; virá do LibreHardwareMonitor depois.
        temperature_c=None,
        battery_percent=round(battery.percent) if battery else None,
        battery_charging=battery.power_plugged if battery else None,
        cpu_history=history,
    )


def dashboard() -> dict:
    s = collect()
    return {
        "hostname": socket.gethostname(),
        "cpuPercent": s.cpu_percent,
        "ramPercent": s.ram_percent,
        "ramUsedGb": s.ram_used_gb,
        "ramTotalGb": s.ram_total_gb,
        "diskPercent": s.disk_percent,
        "diskFreeGb": s.disk_free_gb,
        "temperatureC": s.temperature_c,
        "batteryPercent": s.battery_percent,
        "batteryCharging": s.battery_charging,
        "alerts": evaluate(s),
        "updatedAt": iso(now()),
    }
