import subprocess
import sys

import psutil
from fastapi.testclient import TestClient

from app.services.process_service import is_protected
from tests.conftest import ORIGIN


def test_protected_names() -> None:
    for name in ("lsass.exe", "csrss.exe", "explorer.exe", "SVCHOST.EXE", "System", "MemCompression", "MsMpEng.exe"):
        assert is_protected(1234, name, own=set())
    assert not is_protected(1234, "chrome.exe", own=set())
    assert is_protected(555, "python.exe", own={555})


def test_only_own_user_processes_can_stop() -> None:
    me = "PC\\maria"
    assert not is_protected(1234, "chrome.exe", own=set(), owner="PC\\Maria", me=me)
    assert is_protected(1234, "chrome.exe", own=set(), owner="NT AUTHORITY\\SYSTEM", me=me)
    assert is_protected(1234, "chrome.exe", own=set(), owner=None, me=me)  # dono ilegível


def test_list(paired: TestClient) -> None:
    procs = paired.get("/api/processes").json()
    assert procs and {"pid", "name", "cpuPercent", "memoryMb", "protected"} <= procs[0].keys()


def test_cannot_stop_self(paired: TestClient) -> None:
    import os

    r = paired.post(f"/api/processes/{os.getpid()}/stop", headers=ORIGIN)
    assert r.status_code == 403


def test_stop_and_history(paired: TestClient) -> None:
    # Processo descartável criado pelo próprio teste.
    child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    try:
        r = paired.post(f"/api/processes/{child.pid}/stop", headers=ORIGIN)
        assert r.status_code == 204, r.text
        assert not psutil.pid_exists(child.pid) or psutil.Process(child.pid).status() == psutil.STATUS_ZOMBIE
    finally:
        child.kill()
    last = paired.get("/api/tasks").json()[0]
    assert last["status"] == "completed" and str(child.pid) in last["request"]


def test_stop_missing_process(paired: TestClient) -> None:
    assert paired.post("/api/processes/999999/stop", headers=ORIGIN).status_code == 404
