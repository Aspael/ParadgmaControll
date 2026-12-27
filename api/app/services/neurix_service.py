"""Neurix (npm aspael-neurix): tokens, custo e modelos locais, na aba "Neurix".

O pacote só traz comandos, então a API roda o servidor MCP dele (`dist/mcp.js`)
no PC, conversa por entrada/saída padrão e encerra. Regras:
- só as ferramentas da lista TOOLS; nenhuma recebe caminho de arquivo;
- o texto vai pela entrada padrão, nunca na linha de comando;
- um processo por vez, com tempo limite e sem as variáveis PARADGMA_*;
- caminhos de pastas do PC não saem daqui.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import threading
from pathlib import Path
from typing import Any

import psutil

from app.core.config import data_dir, is_frozen

PACKAGE = "aspael-neurix"
CALL_TIMEOUT = 60
QUEUE_TIMEOUT = 20
TOOLS = frozenset({
    "neurix_compare_models", "neurix_optimize_prompt", "neurix_detect_hardware", "neurix_installed_models",
    "neurix_list_models", "neurix_estimate_cost",  # orçamento do modo Ant
})
_lock = threading.Lock()


class NeurixError(Exception):
    def __init__(self, message: str, status: int = 502) -> None:
        super().__init__(message)
        self.status = status


def package_dir() -> Path | None:
    """app/node_modules (projeto) ou a instalação global do npm (Paradgma.exe)."""
    found: list[Path] = []
    if not is_frozen():
        found.append(Path(__file__).resolve().parents[3] / "app" / "node_modules" / PACKAGE)
    shim = shutil.which("neurix-mcp")
    if shim:
        found.append(Path(shim).parent / "node_modules" / PACKAGE)
    return next((p for p in found if (p / "dist" / "mcp.js").is_file()), None)


def status() -> dict[str, Any]:
    folder = package_dir()
    version = None
    if folder:
        try:
            version = json.loads((folder / "package.json").read_text(encoding="utf-8")).get("version")
        except (OSError, ValueError):
            pass
    reason = None
    if not folder:
        reason = "O Neurix não está instalado no PC. Rode: npm install -g aspael-neurix"
    elif not shutil.which("node"):
        reason = "O Neurix precisa do Node.js 22.12 ou mais novo no PC."
    return {"available": reason is None, "version": version, "reason": reason}


def _spawn(folder: Path) -> subprocess.Popen:
    from app.services.terminal_service import clean_env

    home = data_dir() / "neurix"  # cache de preços e do dólar
    home.mkdir(parents=True, exist_ok=True)
    return subprocess.Popen(
        [shutil.which("node") or "node", str(folder / "dist" / "mcp.js")],
        env={**clean_env(), "NEURIX_LANG": "pt", "NEURIX_HOME": str(home)}, cwd=str(home),
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        encoding="utf-8", errors="replace", creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


def _kill(proc: subprocess.Popen) -> None:
    try:
        parent = psutil.Process(proc.pid)
        procs = [*parent.children(recursive=True), parent]
    except psutil.Error:
        return
    for p in procs:
        try:
            p.kill()
        except psutil.Error:
            pass


def call(*calls: tuple[str, dict[str, Any]]) -> list[dict[str, Any]]:
    """Chama ferramentas do Neurix num processo só. Devolve os resultados na ordem."""
    if any(name not in TOOLS for name, _ in calls):
        raise ValueError("ferramenta fora da lista")
    state = status()
    folder = package_dir()
    if not state["available"] or folder is None:
        raise NeurixError(state["reason"] or "O Neurix não está disponível.", 503)
    if not _lock.acquire(timeout=QUEUE_TIMEOUT):
        raise NeurixError("O Neurix está ocupado com outra consulta. Tente de novo.", 503)
    try:
        return _talk(folder, calls)
    finally:
        _lock.release()


def _talk(folder: Path, calls: tuple[tuple[str, dict[str, Any]], ...]) -> list[dict[str, Any]]:
    messages: list[dict[str, Any]] = [
        {"id": 0, "method": "initialize", "params": {
            "protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "paradgma", "version": "1"},
        }},
        {"method": "notifications/initialized"},
        *({"id": i, "method": "tools/call", "params": {"name": name, "arguments": args}}
          for i, (name, args) in enumerate(calls, 1)),
    ]
    try:
        proc = _spawn(folder)
    except OSError:
        raise NeurixError("Não foi possível abrir o Neurix no PC.") from None
    timer = threading.Timer(CALL_TIMEOUT, _kill, (proc,))
    timer.start()
    results: dict[int, dict[str, Any]] = {}
    try:
        assert proc.stdin and proc.stdout
        for m in messages:
            proc.stdin.write(json.dumps({"jsonrpc": "2.0", **m}) + "\n")
        proc.stdin.flush()
        for line in proc.stdout:
            try:
                reply = json.loads(line)
            except ValueError:
                continue
            if isinstance(reply, dict) and reply.get("id") in range(1, len(calls) + 1):
                results[reply["id"]] = reply
                if len(results) == len(calls):
                    break
    except OSError:
        pass  # o processo fechou: tratado abaixo, pela falta de respostas
    finally:
        timer.cancel()
        _kill(proc)
        for pipe in (proc.stdin, proc.stdout):
            try:
                pipe.close()  # type: ignore[union-attr]
            except OSError:
                pass
        proc.wait(5)
    if len(results) < len(calls):
        raise NeurixError("O Neurix não respondeu. Confira se o Node.js do PC é 22.12 ou mais novo.")
    return [_content(results[i]) for i in range(1, len(calls) + 1)]


def _content(reply: dict[str, Any]) -> dict[str, Any]:
    result = reply.get("result")
    data = result.get("structuredContent") if isinstance(result, dict) and not result.get("isError") else None
    if not isinstance(data, dict):
        raise NeurixError("O Neurix não conseguiu fazer esse cálculo.")
    return data


# --- Consultas da aba --------------------------------------------------------

def _money(value: Any) -> dict[str, Any]:
    value = value if isinstance(value, dict) else {}
    return {"usd": value.get("usd"), "brl": value.get("brl")}  # brl = None sem cotação


def cost(text: str, output_tokens: int, calls: int) -> list[dict[str, Any]]:
    """Custo da mesma chamada em cada modelo, do mais barato ao mais caro."""
    (data,) = call(("neurix_compare_models", {"text": text, "output_tokens": output_tokens, "calls": calls}))
    return [
        {
            "id": m["id"], "name": m["name"], "inputTokens": m["input_tokens"], "exact": bool(m.get("tokens_exact")),
            "fits": m.get("fits_context") is not False, "total": _money(m.get("total")),
        }
        for m in data.get("ranking", [])
    ]


def optimize(text: str) -> dict[str, Any]:
    (data,) = call(("neurix_optimize_prompt", {"text": text}))
    return {
        "originalTokens": data["original_tokens"], "optimizedTokens": data["optimized_tokens"],
        "savedPct": data.get("saved_pct", 0), "text": data.get("optimized_text", text),
        "issues": [
            {"kind": i["kind"], "tokensSaved": i.get("tokens_saved", 0), "applied": bool(i.get("applied"))}
            for i in data.get("issues", [])
        ],
    }


def hardware() -> dict[str, Any]:
    hw, local = call(("neurix_detect_hardware", {}), ("neurix_installed_models", {}))
    best = hw.get("biggest_model_that_runs_well")
    return {
        "cpu": (hw.get("cpu") or {}).get("model"), "ramGb": hw.get("ram_gb"),
        "gpus": [
            {"name": g.get("name"), "vramGb": g.get("vram_gb"), "integrated": bool(g.get("integrated"))}
            for g in hw.get("gpus", [])
        ],
        "bestModel": f'{best.get("model")} ({best.get("quant")})' if isinstance(best, dict) else None,
        # Só o nome: as pastas do PC (campo "searched") não saem daqui.
        "installedModels": [str(m.get("name") or m.get("id") or "?") for m in local.get("models", [])],
    }
