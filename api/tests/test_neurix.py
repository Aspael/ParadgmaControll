import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.services import neurix_service as n
from tests.conftest import ORIGIN

# Servidor MCP de mentira: responde como o Neurix 0.2.1 (formato real, resumido).
FAKE = r'''
import json, os, sys
DATA = {
 "neurix_compare_models": {"ranking": [{"id": "a", "name": "Modelo A", "input_tokens": 11, "tokens_exact": True,
   "total": {"usd": 0.01, "brl": 0.05}, "fits_context": True}]},
 "neurix_optimize_prompt": {"original_tokens": 15, "optimized_tokens": 8, "saved_pct": 46.7, "optimized_text": "x",
   "issues": [{"kind": "multiSpaces", "tokens_saved": 1, "applied": True}]},
 "neurix_detect_hardware": {"cpu": {"model": "CPU"}, "ram_gb": 4, "biggest_model_that_runs_well": {"model": "llama-3.1-8b", "quant": "Q4_K_M"},
   "gpus": [{"name": "GPU", "vram_gb": 2, "integrated": True}]},
 "neurix_installed_models": {"searched": [{"dir": "C:\\Users\\segredo"}], "models": [{"name": "llama"}]},
}
for line in sys.stdin:
    m = json.loads(line)
    if m["method"] == "initialize":
        print("linha que nao e json", flush=True)
        print(json.dumps({"id": 0, "result": {}}), flush=True)
    elif m["method"] == "tools/call":
        text = m["params"]["arguments"].get("text")
        if text == "trava":
            continue
        if text == "sai":
            sys.exit(1)
        result = {"isError": True} if text == "erro" else {"structuredContent": DATA[m["params"]["name"]]}
        print(json.dumps({"id": m["id"], "result": result}), flush=True)
'''


@pytest.fixture
def neurix(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    pkg = tmp_path / "aspael-neurix"
    (pkg / "dist").mkdir(parents=True)
    (pkg / "dist" / "mcp.js").write_text(FAKE, encoding="utf-8")
    (pkg / "package.json").write_text('{"version": "0.2.1"}', encoding="utf-8")
    monkeypatch.setattr(n, "package_dir", lambda: pkg)
    monkeypatch.setattr(n.shutil, "which", lambda name: sys.executable)  # no lugar do node


def test_status_and_queries(paired: TestClient, neurix: None) -> None:
    assert paired.get("/api/neurix").json() == {"available": True, "version": "0.2.1", "reason": None}
    r = paired.post("/api/neurix/cost", json={"text": "olá", "calls": 10}, headers=ORIGIN)
    assert r.json() == [{"id": "a", "name": "Modelo A", "inputTokens": 11, "exact": True, "fits": True,
                         "total": {"usd": 0.01, "brl": 0.05}}]
    r = paired.post("/api/neurix/optimize", json={"text": "olá"}, headers=ORIGIN).json()
    assert (r["originalTokens"], r["optimizedTokens"], r["issues"][0]["kind"]) == (15, 8, "multiSpaces")
    r = paired.get("/api/neurix/hardware")
    assert r.json()["installedModels"] == ["llama"] and r.json()["gpus"][0]["integrated"]
    assert r.json()["bestModel"] == "llama-3.1-8b (Q4_K_M)"
    assert "segredo" not in r.text  # pastas do PC não saem


@pytest.mark.parametrize("text", ["erro", "sai", "trava"])
def test_failures_become_messages(paired: TestClient, neurix: None, monkeypatch: pytest.MonkeyPatch, text: str) -> None:
    if text == "trava":
        monkeypatch.setattr(n, "CALL_TIMEOUT", 1.5)
    r = paired.post("/api/neurix/cost", json={"text": text}, headers=ORIGIN)
    assert r.status_code == 502 and "Neurix" in r.json()["detail"]
    assert not n._lock.locked()


def test_not_installed(paired: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(n, "package_dir", lambda: None)
    assert paired.get("/api/neurix").json()["available"] is False
    assert paired.get("/api/neurix/hardware").status_code == 503


def test_limits_and_pairing(client: TestClient, paired: TestClient, neurix: None) -> None:
    for body in ({"text": ""}, {"text": "x" * 20_001}, {"text": "x", "calls": 0}):
        assert paired.post("/api/neurix/cost", json=body, headers=ORIGIN).status_code == 422
    assert paired.post("/api/neurix/cost", json={"text": "x"}).status_code == 403  # CSRF
    client.cookies.clear()
    assert client.get("/api/neurix/hardware").status_code == 401


def test_only_listed_tools() -> None:
    with pytest.raises(ValueError):
        n.call(("neurix_count_file", {"path": "C:/x"}))
