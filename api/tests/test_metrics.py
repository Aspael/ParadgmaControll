from fastapi.testclient import TestClient

from app.services.metrics_service import Snapshot, evaluate


def snap(**kw: object) -> Snapshot:
    base = dict(
        cpu_percent=20.0, ram_percent=40.0, ram_used_gb=6.0, ram_total_gb=16.0, disk_percent=50.0,
        disk_free_gb=200.0, temperature_c=None, battery_percent=None, battery_charging=None, cpu_history=[],
    )
    base.update(kw)
    return Snapshot(**base)  # type: ignore[arg-type]


def history(value: float, minutes: float) -> list[tuple[float, float]]:
    return [(t, value) for t in range(0, int(minutes * 60) + 1, 5)]


def metrics(alerts: list[dict]) -> dict[str, str]:
    return {a["metric"]: a["level"] for a in alerts}


def test_no_alerts_when_healthy() -> None:
    assert evaluate(snap(cpu_history=history(20, 6)), at=360) == []


def test_cpu_needs_five_full_minutes() -> None:
    assert evaluate(snap(cpu_percent=99, cpu_history=history(99, 2)), at=120) == []
    alerts = evaluate(snap(cpu_percent=99, cpu_history=history(99, 5)), at=300)
    assert metrics(alerts) == {"cpu": "critical"}
    assert "95%" in alerts[0]["message"]


def test_cpu_one_low_sample_breaks_the_streak() -> None:
    h = history(90, 5)
    h[10] = (h[10][0], 30)
    assert evaluate(snap(cpu_percent=90, cpu_history=h), at=300) == []


def test_thresholds() -> None:
    a = evaluate(snap(ram_percent=90, disk_percent=97, temperature_c=91, battery_percent=15, battery_charging=False))
    assert metrics(a) == {"ram": "warning", "disk": "critical", "temperature": "critical", "battery": "warning"}


def test_battery_charging_is_fine() -> None:
    assert evaluate(snap(battery_percent=5, battery_charging=True)) == []


def test_dashboard_route(paired: TestClient) -> None:
    d = paired.get("/api/dashboard").json()
    for key in ("hostname", "cpuPercent", "ramPercent", "diskPercent", "alerts", "updatedAt"):
        assert key in d
    assert 0 <= d["cpuPercent"] <= 100


def test_insight_unavailable_without_ai(paired: TestClient) -> None:
    assert paired.get("/api/dashboard/insight").status_code == 503
