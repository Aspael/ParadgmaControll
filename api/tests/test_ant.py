import json
import sys
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage

from app.ant import adapters, board, graph, mcp, pc, service, store, tools
from app.core import db
from app.services import agents_service, apps_service, chat_service, neurix_service
from tests.conftest import ORIGIN

TABLE = [{"id": "claude-haiku-5-5", "provider": "anthropic", "legacy": False, "price_per_1m_usd": {"input": 1, "output": 10}}]


class FakeModel(GenericFakeChatModel):
    def bind_tools(self, tools: Any, **_: Any) -> "FakeModel":
        return self


def say(text: str = "", tokens: tuple[int, int] = (100, 10), **call: Any) -> AIMessage:
    calls = [{"name": call.pop("tool"), "args": call, "id": "c1"}] if call else []
    return AIMessage(text, tool_calls=calls, usage_metadata={
        "input_tokens": tokens[0], "output_tokens": tokens[1], "total_tokens": sum(tokens)})


@pytest.fixture
def ai(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    """IA de mentira: `replies` responde ao create_agent, `cli` ao programa."""
    state: dict[str, Any] = {"replies": [], "prompts": [], "cli": [], "asked": []}

    def neurix(*calls: tuple[str, dict]) -> list[dict]:
        state["asked"] += calls
        return [{"api_models": TABLE} if name == "neurix_list_models" else {"total_for_all_calls": {"usd": 0.02, "brl": 0.1}} for name, _ in calls]

    def cli(chat: Any, prompt: str, model: str | None, level: str) -> None:
        state["cli"].append((chat.integration_id, prompt, model, level, chat.folder))
        chat.emit("message.delta", text="rascunho")
        chat.emit("message.end")
        chat.tool_call("1", "Read", str(chat.folder / "a.txt"))
        chat.emit("message.delta", text="feito ")
        chat.emit("message.delta", text="pelo programa")
        chat.usage(500, None, 0.03, "estimated")

    monkeypatch.setattr(service, "_prices", None)
    monkeypatch.setattr(neurix_service, "call", neurix)
    monkeypatch.setattr(adapters, "chat_model", lambda executor, model: FakeModel(messages=iter(state["replies"])))
    monkeypatch.setattr(chat_service, "_run_cli", cli)
    monkeypatch.setattr(agents_service, "which", lambda name: name)
    monkeypatch.setenv("PARADGMA_ANTHROPIC_API_KEY", "teste")
    return state


def plan(**values: Any) -> dict[str, Any]:
    return {
        "name": "Loja de Açaí", "objective": "Criar o site", "libraries": ["fastapi"],
        "orchestrator": {"executor": "claude_code", "model": "haiku"},
        "workers": [{"name": "api", "executor": "anthropic", "model": "claude-haiku-5-5", "role": "back-end", "area": "api"},
                    {"name": "revisor", "executor": "claude_code"}],
        "tasks": [{"title": "Criar a rota", "worker": "api"}, {"title": "Revisar", "worker": "revisor", "depends": [1]}],
        **values}


def new(client: TestClient, **values: Any) -> dict[str, Any]:
    r = client.post("/api/ant/plans", json=plan(**values), headers=ORIGIN)
    assert r.status_code == 200, r.text
    return r.json()


def wait(condition: Callable[[], Any]) -> None:
    end = time.monotonic() + 15
    while not condition():
        assert time.monotonic() < end, "demorou demais"
        time.sleep(0.02)


def run(client: TestClient, plan_id: str) -> dict[str, Any]:
    r = client.post(f"/api/ant/plans/{plan_id}/start", headers=ORIGIN)
    assert r.status_code == 200, r.text
    wait(lambda: service._session is None)
    return client.get(f"/api/ant/plans/{plan_id}").json()


def folder(plan_id: str) -> Path:
    loaded = store.load(plan_id)
    assert loaded
    return board.folder(loaded)


def test_plan_runs_agent_then_cli(granted: TestClient, ai: dict) -> None:
    ai["replies"] = [say(tool="escrever_arquivo", caminho="api/rota.py", conteudo="ok"), say("Rota criada.\nDECISÃO: usar /v1")]
    p = new(granted)
    base = folder(p["id"])
    assert f"planos/{base.name}" == p["boardFolder"] == f"planos/loja-de-acai-{p['id']}"
    done = run(granted, p["id"])

    assert done["status"] == "done" and [t["status"] for t in done["tasks"]] == ["done", "done"]
    assert (base / "trabalho/api/rota.py").read_text(encoding="utf-8") == "ok"
    # Um executor por tarefa, e a segunda recebe o resultado e a decisão da primeira.
    assert [(c["number"], c["executor"], c["status"]) for c in done["runs"]] == [(1, "anthropic", "done"), (2, "claude_code", "done")]
    ((program, prompt, _, level, cwd),) = ai["cli"]
    assert (program, level, cwd) == ("claude_code", "edit", base / "trabalho")
    assert "Rota criada." in prompt and "decisao · usar /v1" in prompt and "fastapi" in prompt
    assert done["runs"][1]["text"] == "feito pelo programa"  # só a última mensagem
    # 200 tokens de entrada a US$ 1 e 20 de saída a US$ 10 por milhão, mais o que o programa informou.
    assert done["runs"][0]["costUsd"] == pytest.approx(0.0004)
    assert done["spentUsd"] == pytest.approx(0.0304)
    assert "T2 · Read a.txt" in [e["text"] for e in done["events"]]  # sem o caminho do PC
    # A pasta é a cópia legível.
    assert "- [x] T2 @revisor: Revisar (depende: T1)" in (base / "plan.md").read_text(encoding="utf-8")
    assert "usar /v1" in (base / "board.md").read_text(encoding="utf-8")
    assert "Rota criada." in (base / "results/T1.md").read_text(encoding="utf-8")
    assert "T1 | 1 | 1 | api | anthropic" in (base / "claims.md").read_text(encoding="utf-8")
    assert "Área: api" in (base / "lanes.md").read_text(encoding="utf-8")
    assert granted.post(f"/api/ant/plans/{p['id']}/start", headers=ORIGIN).status_code == 409


def test_graph_state_is_only_a_mirror(granted: TestClient, ai: dict, monkeypatch: pytest.MonkeyPatch) -> None:
    compiled = graph.build(service.Session("x"))
    assert compiled.checkpointer is None
    assert set(graph.Mirror.__annotations__) == {"projeto", "tarefa", "despachar"}
    # A claim sumiu do banco depois do despacho: o state diz T1, mas nada roda.
    p = new(granted)
    store.begin_session(p["id"])
    monkeypatch.setattr(store, "open_run", lambda project_id: None)
    monkeypatch.setattr(adapters, "run", lambda job, prompt: pytest.fail("rodou sem claim"))
    out = graph.build(service.Session(p["id"])).invoke({"projeto": p["id"]})
    assert out["tarefa"] == 1 and "Criar a rota" in out["despachar"]


def test_only_one_open_claim(granted: TestClient, ai: dict) -> None:
    p = new(granted)
    api, revisor = p["workers"]
    first = store.claim(p["id"], 1, api, 1, "")
    assert first and store.claim(p["id"], 1, revisor, 1, "") is None
    assert store.claim(p["id"], 99, api, 1, "") is None  # tarefa que não existe não deixa execução
    assert len(store.load(p["id"])["runs"]) == 1
    # O servidor caiu com a claim aberta: a tela mostra parada e a próxima sessão recomeça a tarefa.
    store.set_status(p["id"], "running", "")
    assert granted.get(f"/api/ant/plans/{p['id']}").json()["status"] == "stopped"
    old = store.open_run(p["id"])
    ai["replies"] = [say("pronto")]
    done = run(granted, p["id"])
    assert [(c["number"], c["attempt"], c["status"]) for c in done["runs"]] == [(1, 1, "abandoned"), (1, 2, "done"), (2, 1, "done")]
    store.finish(old, "failed", "atrasado", 0, 0, None)  # o laço antigo não estraga nada
    assert store.load(p["id"])["tasks"][0]["status"] == "done"


def test_plan_md_edited_by_hand(granted: TestClient, ai: dict) -> None:
    p = new(granted, objective="Criar\n## Tarefas\n- [ ] @api: isca no objetivo")
    path = folder(p["id"]) / "plan.md"
    text = path.read_text(encoding="utf-8").replace("Criar a rota", "Criar duas rotas").replace("[ ] T2", "[x] T2")
    path.write_text(text + "- [ ] @revisor: Escrever o LEIA-ME (depende: T1)\n- [ ] @ninguem: ignorada\n", encoding="utf-8")
    fresh = board.sync(p["id"])
    assert [(t["number"], t["title"], t["worker"], t["status"], t["depends"]) for t in fresh["tasks"]] == [
        (1, "Criar duas rotas", "api", "pending", []), (2, "Revisar", "revisor", "done", [1]),
        (3, "Escrever o LEIA-ME", "revisor", "pending", [1])]
    assert board.sync(p["id"])["tasks"] == fresh["tasks"]  # ler de novo não muda nada
    # Apagado ou com o estado adulterado: o banco vence.
    path.write_text(path.read_text(encoding="utf-8").replace("[x] T2", "[ ] T2"), encoding="utf-8")
    assert board.sync(p["id"])["tasks"] == fresh["tasks"] and "[x] T2" in path.read_text(encoding="utf-8")
    path.unlink()
    assert board.sync(p["id"])["tasks"] == fresh["tasks"] and path.is_file()


def test_locked_folder_does_not_duplicate_or_stop(granted: TestClient, ai: dict, monkeypatch: pytest.MonkeyPatch) -> None:
    p = new(granted)
    path = folder(p["id"]) / "plan.md"
    path.write_text(path.read_text(encoding="utf-8") + "- [ ] @api: Extra\n", encoding="utf-8")

    def locked(*_: Any) -> None:
        raise PermissionError

    monkeypatch.setattr(board.os, "replace", locked)
    board.sync(p["id"])
    assert len(board.sync(p["id"])["tasks"]) == 3


def test_failure_blocks_dependents_and_retry(granted: TestClient, ai: dict) -> None:
    ai["replies"] = []  # o modelo falha
    p = new(granted)
    failed = run(granted, p["id"])
    assert failed["status"] == "failed" and [t["status"] for t in failed["tasks"]] == ["failed", "pending"]
    assert ai["cli"] == []
    ai["replies"] = [say("agora foi")]
    assert run(granted, p["id"])["status"] == "done"


def test_budget_stops_the_session(granted: TestClient, ai: dict) -> None:
    # Gasta US$ 0,10 na primeira chamada: para no meio e não despacha a T2.
    ai["replies"] = [say(tool="listar_arquivos", tokens=(100_000, 0), pasta="."), say("nunca chega")]
    p = new(granted, budgetUsd=0.05, tasks=[{"title": "a", "worker": "api"}, {"title": "b", "worker": "revisor"}])
    out = run(granted, p["id"])
    assert out["status"] == "budget" and out["spentUsd"] == pytest.approx(0.1) and ai["cli"] == []


def test_stop(granted: TestClient, ai: dict, monkeypatch: pytest.MonkeyPatch) -> None:
    def slow(chat: Any, *_: Any) -> None:
        wait(lambda: chat.stopping)

    monkeypatch.setattr(chat_service, "_run_cli", slow)
    p = new(granted, tasks=[{"title": "a", "worker": "revisor"}])
    url = f"/api/ant/plans/{p['id']}"
    assert granted.post(f"{url}/start", headers=ORIGIN).json()["status"] == "running"
    wait(lambda: service._session and service._session.job and service._session.job.chat)
    assert granted.post(f"{url}/start", headers=ORIGIN).status_code == 409
    assert granted.delete(url, headers=ORIGIN).status_code == 409
    assert granted.post(f"{url}/stop", headers=ORIGIN).status_code == 204
    wait(lambda: service._session is None)
    out = granted.get(url).json()
    assert out["status"] == "stopped" and out["tasks"][0]["status"] == "pending"
    base = folder(p["id"])
    assert granted.delete(url, headers=ORIGIN).status_code == 204
    assert granted.get(url).status_code == 404 and (base / "plan.md").is_file()  # a cópia fica


def test_estimate_uses_neurix_then_real_sessions(granted: TestClient, ai: dict) -> None:
    r = granted.post("/api/ant/estimate", json=plan(), headers=ORIGIN).json()
    assert [(t["basis"], t["usd"]) for t in r["tasks"]] == [("neurix", 0.02), ("unknown", None)]
    assert (r["usd"], r["brl"], r["unknown"]) == (0.02, 0.1, 1)
    asked = next(args for name, args in ai["asked"] if name == "neurix_estimate_cost")
    assert asked["model"] == "claude-haiku-5-5" and "Criar a rota" in asked["text"]
    assert service.priced_model("claude_code", "haiku") == "claude-haiku-5-5"
    ai["replies"] = []
    p = new(granted, tasks=[{"title": "a", "worker": "revisor"}, {"title": "falha", "worker": "api"}, {"title": "c", "worker": "revisor", "depends": [2]}])
    run(granted, p["id"])
    rows = granted.get(f"/api/ant/plans/{p['id']}/estimate").json()["tasks"]
    assert [(t["number"], t["basis"], t["usd"]) for t in rows] == [(2, "neurix", 0.02), (3, "session", 0.03)]


def test_options(granted: TestClient, ai: dict, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(chat_service, "models", lambda executor: [] if executor == "ollama" else ["m"])
    r = granted.get("/api/ant/options").json()
    found = {e["id"]: (e["kind"], e["ready"], e["models"]) for e in r["executors"]}
    assert found["anthropic"] == ("agent", True, ["claude-haiku-5-5"]) and found["codex"] == ("cli", True, ["m"])
    assert found["ollama"] == ("agent", False, []) and found["openai"] == ("agent", False, [])
    assert r["levels"] == ["read", "edit", "commands"] and "vazia" not in r["folders"]


def test_suggest(granted: TestClient, ai: dict, monkeypatch: pytest.MonkeyPatch) -> None:
    items = [{"title": "Um", "worker": "api", "depends": []}, {"title": "Dois", "worker": "x", "depends": [1, 2, 9]}]
    monkeypatch.setattr(adapters, "run", lambda job, prompt: f"Claro:\n```json\n{json.dumps(items)}\n```" if job.level == "read" else "")
    r = granted.post("/api/ant/suggest", json=plan(tasks=[]), headers=ORIGIN)
    assert r.json() == [{"title": "Um", "worker": "api", "depends": []}, {"title": "Dois", "worker": "api", "depends": [1]}]
    monkeypatch.setattr(adapters, "run", lambda job, prompt: "não sei")
    assert granted.post("/api/ant/suggest", json=plan(tasks=[]), headers=ORIGIN).status_code == 502
    assert service._session is None


@pytest.mark.parametrize("values", [
    {"tasks": []}, {"tasks": [{"title": "a", "worker": "outro"}]}, {"tasks": [{"title": "a", "worker": "api", "depends": [1]}]},
    {"folder": "C:/Windows"}, {"level": "tudo"}, {"workers": [{"name": "a", "executor": "openai"}]},
    {"workers": [{"name": "a b", "executor": "codex"}]}, {"workers": [{"name": "api", "executor": "codex", "model": "--x"}]},
    {"workers": [{"name": "api", "executor": "codex", "area": "../fora"}, {"name": "revisor", "executor": "codex"}]},
    {"workers": [{"name": "api", "executor": "codex"}] * 2}, {"libraries": ["a\nb"]}, {"budgetUsd": 0},
])
def test_form_is_checked(granted: TestClient, ai: dict, values: dict) -> None:
    assert granted.post("/api/ant/plans", json=plan(**values), headers=ORIGIN).status_code == 422
    assert granted.get("/api/ant/plans").json() == []


def levels(monkeypatch: pytest.MonkeyPatch, commands: bool, full: bool) -> None:
    monkeypatch.setenv("PARADGMA_ANT__ALLOW_COMMANDS", str(commands).lower())
    monkeypatch.setenv("PARADGMA_AGENTS__ALLOW_FULL", str(full).lower())


def test_levels_follow_the_pc(granted: TestClient, ai: dict, monkeypatch: pytest.MonkeyPatch) -> None:
    p = new(granted, level="full", tasks=[{"title": "a", "worker": "revisor"}])
    url = f"/api/ant/plans/{p['id']}"
    assert p["levels"] == ["read", "edit", "commands"]
    assert granted.post(f"{url}/start", headers=ORIGIN).status_code == 403  # só o PC liga o acesso completo
    assert granted.patch(url, json={"level": "commands"}, headers=ORIGIN).json()["level"] == "commands"
    assert granted.patch(url, json={"level": "full"}, headers=ORIGIN).status_code == 403
    levels(monkeypatch, commands=False, full=True)
    assert granted.post(f"{url}/start", headers=ORIGIN).status_code == 403
    assert granted.patch(url, json={"level": "full"}, headers=ORIGIN).json()["levels"] == ["read", "edit", "full"]
    assert run(granted, p["id"])["status"] == "done"
    assert ai["cli"][0][3] == "full" and "de qualquer pasta" in ai["cli"][0][1]


def test_plan_is_locked_while_running(granted: TestClient, ai: dict, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(chat_service, "_run_cli", lambda chat, *_: wait(lambda: chat.stopping))
    p = new(granted, tasks=[{"title": "a", "worker": "revisor"}])
    url = f"/api/ant/plans/{p['id']}"
    granted.post(f"{url}/start", headers=ORIGIN)
    assert granted.patch(url, json={"level": "commands"}, headers=ORIGIN).status_code == 409
    assert granted.post(f"{url}/tasks", json={"tasks": [{"title": "b", "worker": "api"}]}, headers=ORIGIN).status_code == 409
    granted.post(f"{url}/stop", headers=ORIGIN)
    wait(lambda: service._session is None)


def test_pc_tools_only_with_commands(monkeypatch: pytest.MonkeyPatch) -> None:
    opened: list[str] = []
    monkeypatch.setattr(pc.os, "startfile", opened.append, raising=False)
    for level, allowed in (("read", False), ("edit", False), ("commands", True), ("full", True)):
        d = tools.Desk("x", "api", 1, level=level)
        assert ("abrir_site" in {t.name for t in tools.langchain(d)}) is allowed
        listed = mcp.answer(d, {"id": 1, "method": "tools/list"})
        assert listed and ("abrir_programa" in {t["name"] for t in listed["result"]["tools"]}) is allowed
        assert tools.call(d, "abrir_site", {"endereco": "youtube.com/results?search_query=a&b=1"})[1] is allowed
    assert opened == ["https://youtube.com/results?search_query=a&b=1"] * 2
    for bad in ("file:///C:/Windows/System32/calc.exe", "javascript:alert(1)", "https://a@b.com", "https://", "ms-settings://x", 'https://a.com/"x', ""):
        assert not tools.call(d, "abrir_site", {"endereco": bad})[1], bad
    assert len(opened) == 2


def test_open_program_by_name(monkeypatch: pytest.MonkeyPatch) -> None:
    def entry(name: str) -> apps_service.CatalogEntry:
        return apps_service.CatalogEntry(id=name, name=name, shortcut="", target="", publisher=None, category="x")

    opened: list[str] = []
    monkeypatch.setattr(apps_service.catalog, "entries", lambda: [entry(n) for n in ("Google Chrome", "Word", "WordPad", "Bloqueado")])
    monkeypatch.setattr(apps_service, "open_app", lambda i: None if i == "Bloqueado" else (opened.append(i) or entry(i)))
    d = tools.Desk("x", "api", 1, level="commands")
    assert tools.call(d, "abrir_programa", {"nome": "chrome"})[1] and tools.call(d, "abrir_programa", {"nome": "word"})[1]
    assert opened == ["Google Chrome", "Word"]
    for name, why in (("wor", "mais de um"), ("nada", "Google Chrome, Word"), ("Bloqueado", "não pode"), ("", "nome")):
        text, ok = tools.call(d, "abrir_programa", {"nome": name})
        assert not ok and why in text


@pytest.mark.skipif(sys.platform != "win32", reason="terminal do Windows")
def test_terminal_output_in_the_old_code_page() -> None:
    assert pc._decode("olá\r\n".encode() + b"ol\xa0") == "olá\r\nol" + b"\xa0".decode("oem", "replace")


@pytest.mark.skipif(sys.platform != "win32", reason="terminal do Windows")
def test_terminal(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PARADGMA_ANTHROPIC_API_KEY", "segredo")
    stop = threading.Event()
    assert pc.run_command('echo olá "mundo novo"', tmp_path, "cmd", 20, stop) == 'código de saída 0\nolá "mundo novo"'
    assert pc.run_command("Write-Output 'olá'; exit 3", tmp_path, "powershell", 60, stop) == "código de saída 3\nolá"
    assert pc.run_command("cd", tmp_path, "cmd", 20, stop).endswith(str(tmp_path))
    assert "segredo" not in pc.run_command("set", tmp_path, "cmd", 20, stop)
    began = time.monotonic()
    assert pc.run_command("ping -n 30 127.0.0.1", tmp_path, "cmd", 1, stop).startswith("passou de 1 segundos")
    # Um programa que fica aberto não segura a resposta.
    assert pc.run_command('start "" /b ping -n 4 127.0.0.1 >nul', tmp_path, "cmd", 20, stop).startswith("código de saída 0")
    assert time.monotonic() - began < 10
    stop.set()
    assert pc.run_command("ping -n 30 127.0.0.1", tmp_path, "cmd", 20, stop).startswith("interrompido")
    names = {t.name for t in adapters._tools(adapters.Job("anthropic", "m", "commands", tmp_path))}
    assert "executar_comando" in names
    assert "executar_comando" not in {t.name for t in adapters._tools(adapters.Job("anthropic", "m", "edit", tmp_path))}


def test_web_search_comes_with_commands(tmp_path: Path) -> None:
    for web in (False, True):
        chat = chat_service.Chat("ant", "claude_code", tmp_path)
        chat.web = web
        args, _ = chat_service.claude_command(chat, None, "commands")
        assert ("WebSearch" in args[args.index("--tools") + 1]) is web and ("WebFetch" in args[args.index("--allowedTools") + 1]) is web
        assert ("sandbox_workspace_write.network_access=true" in chat_service.codex_command(chat, None, "commands")[0]) is web
        _, env = chat_service.opencode_command(chat, None, "commands")
        assert ("webfetch" in env["OPENCODE_CONFIG_CONTENT"]) is web


def test_orchestrator_reviews_a_saved_plan(granted: TestClient, ai: dict, monkeypatch: pytest.MonkeyPatch) -> None:
    p = new(granted, tasks=[{"title": "a", "worker": "revisor"}])
    url = f"/api/ant/plans/{p['id']}"
    assert run(granted, p["id"])["status"] == "done"
    asked: list[str] = []
    items = [{"title": "Testar", "worker": "revisor", "depends": [1]}, {"title": "Publicar", "worker": "?", "depends": [2, 3, 9]}]
    monkeypatch.setattr(adapters, "run", lambda job, prompt: asked.append(prompt) or json.dumps(items))
    found = granted.post(f"{url}/suggest", json={"request": "quero testes"}, headers=ORIGIN).json()
    assert found == [{"title": "Testar", "worker": "revisor", "depends": [1]}, {"title": "Publicar", "worker": "api", "depends": [2]}]
    assert "quero testes" in asked[0] and "feito pelo programa" in asked[0] and "é a T2" in asked[0]
    assert len(granted.get(url).json()["tasks"]) == 1  # só sugeriu
    after = granted.post(f"{url}/tasks", json={"tasks": found}, headers=ORIGIN).json()
    assert [(t["number"], t["status"]) for t in after["tasks"]] == [(1, "done"), (2, "pending"), (3, "pending")] and after["status"] == "stopped"
    assert "T3 @api: Publicar (depende: T2)" in (folder(p["id"]) / "plan.md").read_text(encoding="utf-8")
    for bad in ([{"title": "x", "worker": "?"}], [{"title": "x", "worker": "api", "depends": [4]}], [{"title": "x", "worker": "api"}] * 18):
        assert granted.post(f"{url}/tasks", json={"tasks": bad}, headers=ORIGIN).status_code == 422
    alone = new(granted, orchestrator=None)
    assert granted.post(f"/api/ant/plans/{alone['id']}/suggest", json={}, headers=ORIGIN).status_code == 422


def test_estimate_can_be_customized(granted: TestClient, ai: dict) -> None:
    def cost() -> dict[str, Any]:
        return [args for name, args in ai["asked"] if name == "neurix_estimate_cost"][-1]

    r = granted.post("/api/ant/estimate", json=plan(), headers=ORIGIN).json()
    assert (r["tasks"][0]["agent"], r["tasks"][0]["model"], r["calls"], r["outputTokens"]) == ("Anthropic (API)", "claude-haiku-5-5", 5, 800)
    assert r["models"] == [{"id": "claude-haiku-5-5", "name": "claude-haiku-5-5", "inputPrice": 1, "outputPrice": 10}] and r["simulated"] is None
    assert r["usdBrl"] == pytest.approx(5)
    p = new(granted, tasks=[{"title": "a", "worker": "revisor"}, {"title": "falha", "worker": "api"}, {"title": "c", "worker": "revisor", "depends": [2]}])
    run(granted, p["id"])
    url = f"/api/ant/plans/{p['id']}/estimate"
    saved = store.load(p["id"])["estimateUsd"]
    r = granted.get(f"{url}?calls=9&outputTokens=50&model=claude-haiku-5-5").json()
    assert [t["basis"] for t in r["tasks"]] == ["neurix", "neurix"] and r["simulated"] == "claude-haiku-5-5"  # a média das sessões não entra
    assert (cost()["calls"], cost()["output_tokens"]) == (9, 50)
    assert store.load(p["id"])["estimateUsd"] == saved  # simulação não vira a estimativa do plano
    assert granted.get(f"{url}?model=outro").status_code == 422 and granted.get(f"{url}?calls=0").status_code == 422


def test_plans_from_before_the_new_name(granted: TestClient, ai: dict, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Quem tinha planos do modo Aspael abre a versão nova e encontra tudo no lugar."""
    p = new(granted, tasks=[{"title": "a", "worker": "revisor"}])
    before = run(granted, p["id"])
    tables = ("projects", "workers", "tasks", "runs", "entries", "events")
    with db.connect() as conn:
        for table in tables:
            conn.execute(f"ALTER TABLE ant_{table} RENAME TO aspael_{table}")
        conn.execute("DROP INDEX ant_run_open")
        conn.execute("CREATE UNIQUE INDEX aspael_run_open ON aspael_runs (project_id, number) WHERE finished_at IS NULL")
    db.database().close()
    db._open.cache_clear()
    assert granted.get(f"/api/ant/plans/{p['id']}").json() == before
    db._open.cache_clear()  # abrir de novo não mexe em nada
    assert granted.get(f"/api/ant/plans/{p['id']}").json() == before
    api = p["workers"][0]
    granted.post(f"/api/ant/plans/{p['id']}/tasks", json={"tasks": [{"title": "b", "worker": "api"}]}, headers=ORIGIN)
    assert store.claim(p["id"], 2, api, 2, "") and store.claim(p["id"], 2, api, 2, "") is None
    # A pasta antiga continua valendo; plano novo vai para a pasta nova.
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    monkeypatch.setattr(board.get_settings().ant, "folder", "")
    plain = {"id": "abc", "name": "x"}
    assert board.folder(plain) == tmp_path / "Documents/Paradgma Ant/x-abc"
    (tmp_path / "Documents/Paradgma Aspael/x-abc").mkdir(parents=True)
    assert board.folder(plain) == tmp_path / "Documents/Paradgma Aspael/x-abc"


def test_needs_granted_device(paired: TestClient) -> None:
    for path in ("options", "plans", "plans/x"):
        assert paired.get(f"/api/ant/{path}").status_code == 403
    assert paired.post("/api/ant/plans", json=plan(), headers=ORIGIN).status_code == 403


def test_file_tools_stay_in_the_folder(tmp_path: Path) -> None:
    base = tmp_path / "trabalho"
    base.mkdir()
    (tmp_path / "segredo.txt").write_text("segredo", encoding="utf-8")
    (base / ".env").write_text("segredo", encoding="utf-8")
    listar, ler, escrever = adapters.file_tools(base, "src", True)
    for path in ("../segredo.txt", str(tmp_path / "segredo.txt"), ".env", "sub/../.env", ".env:x", ".ENV", "./.env"):
        assert ler.invoke({"caminho": path}).startswith("Erro"), path
        assert escrever.invoke({"caminho": path, "conteudo": "x"}).startswith("Erro"), path
    assert escrever.invoke({"caminho": "fora.txt", "conteudo": "x"}) == "Erro: a sua área é src"
    assert escrever.invoke({"caminho": "src/a.txt", "conteudo": "olá"}) == "Arquivo salvo."
    assert ler.invoke({"caminho": "src/a.txt"}) == "olá" and "src/" in listar.invoke({})
    assert len(adapters.file_tools(base, "", False)) == 2  # só leitura não escreve
    _, ler, _ = adapters.file_tools(base, "", True, anywhere=True)  # acesso completo
    assert ler.invoke({"caminho": str(tmp_path / "segredo.txt")}) == "segredo" and ler.invoke({"caminho": ".env"}).startswith("Erro")


def desk(client: TestClient, worker: str = "api", task: int = 1) -> tools.Desk:
    return tools.Desk(new(client)["id"], worker, task)


def rpc(server: Any, method: str, token: str | None = None, headers: dict[str, str] | None = None, **params: Any) -> tuple[int, Any]:
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    request = urllib.request.Request(server.url, body, {"Authorization": f"Bearer {token or server.token}", **(headers or {})})
    try:
        with urllib.request.urlopen(request, timeout=5) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as err:
        with err:
            return err.code, None


def test_blackboard_data_pattern_conclusion(granted: TestClient, ai: dict, monkeypatch: pytest.MonkeyPatch) -> None:
    """Coletor (LangChain) → analista (programa, por MCP) → relator (LangChain): só o quadro liga os três."""
    prompts: list[str] = []

    def analyst(chat: Any, prompt: str, *_: Any) -> None:
        prompts.append(prompt)
        _, seen = rpc(chat.mcp, "tools/call", name="consultar_quadro", arguments={"tipo": "dado"})
        assert "120 vendas" in seen["result"]["content"][0]["text"]
        rpc(chat.mcp, "tools/call", name="publicar_no_quadro", arguments={
            "tipo": "padrao", "titulo": "Sobe no calor", "conteudo": "Vende mais no verão", "baseado_em": [2]})
        chat.emit("message.delta", text="padrão achado")

    monkeypatch.setattr(chat_service, "_run_cli", analyst)
    ai["replies"] = iter([  # uma fila só para as duas tarefas do LangChain
        say(tool="publicar_no_quadro", tipo="dado", titulo="Vendas", conteudo="120 vendas em janeiro"), say("coletado"),
        say(tool="publicar_no_quadro", tipo="conclusao", titulo="Estocar", conteudo="Estocar antes do verão", baseado_em=[4]), say("fim")])
    p = new(granted, references=["https://exemplo.test/vendas"], tasks=[
        {"title": "Coletar", "worker": "api"}, {"title": "Achar padrões", "worker": "revisor", "depends": [1]},
        {"title": "Concluir", "worker": "api", "depends": [2]}])
    done = run(granted, p["id"])
    assert done["status"] == "done", done["events"]
    assert [(e["number"], e["kind"], e["author"], e["task"], e["basedOn"]) for e in done["entries"]] == [
        (1, "referencia", "você", None, []), (2, "dado", "api", 1, []), (3, "resultado", "api", 1, []),
        (4, "padrao", "revisor", 2, [2]), (5, "resultado", "revisor", 2, []),
        (6, "conclusao", "api", 3, [4]), (7, "resultado", "api", 3, [])]
    for text in ("<rule.md>", "<plan.md>", "<board.md>", "120 vendas em janeiro", "exemplo.test", "só cache"):
        assert text in prompts[0], text
    saved = (folder(p["id"]) / "board.md").read_text(encoding="utf-8")
    assert "#6 · conclusao · Estocar" in saved and "baseado em #4" in saved
    assert "T2 · revisor publicou #4 (padrao): Sobe no calor" in [e["text"] for e in done["events"]]


def test_every_adapter_gets_the_same_tools(granted: TestClient, ai: dict, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    from langchain_core.utils.function_calling import convert_to_openai_tool

    assert set(adapters.ADAPTERS) == set(adapters.NAMES)
    d = desk(granted)
    with mcp.serve(d) as server:
        assert rpc(server, "initialize", protocolVersion="2025-03-26")[1]["result"]["protocolVersion"] == "2025-03-26"
        by_mcp = {t["name"]: t["inputSchema"]["properties"] for t in rpc(server, "tools/list")[1]["result"]["tools"]}
    monkeypatch.setattr(chat_service, "_ollama_tools", lambda base, model: [{}])
    for executor in adapters.AGENTS:
        job = adapters.Job(executor, "m", "read", tmp_path, desk=d)
        found = {f["name"]: f["parameters"]["properties"] for f in (convert_to_openai_tool(t)["function"] for t in adapters._tools(job))}
        assert {n: found[n] for n in by_mcp} == by_mcp and set(found) - set(by_mcp) == {"listar_arquivos", "ler_arquivo"}
    for program in adapters.CLIS:
        chat = chat_service.Chat("x", program, tmp_path)
        chat.mcp = server
        args, env = chat_service.CLI[program][0](chat, None, "read")
        text = " ".join(args) + json.dumps(env) + (chat_service._work_dir() / "claude-mcp.json").read_text(encoding="utf-8")
        assert server.url in text and server.token not in text, program  # a senha só vai por variável


def test_mcp_server_is_locked_and_ends_with_the_task(granted: TestClient, ai: dict) -> None:
    with mcp.serve(desk(granted)) as server:
        assert server.url.startswith("http://127.0.0.1:")
        assert rpc(server, "ping") == (200, {"jsonrpc": "2.0", "id": 1, "result": {}})
        assert rpc(server, "ping", token="errada")[0] == 403
        assert rpc(server, "ping", headers={"Origin": "http://site.test"})[0] == 403
        assert "error" in rpc(server, "resources/list")[1]
    with pytest.raises(urllib.error.URLError):
        rpc(server, "ping")


def test_native_session_is_only_cache(granted: TestClient, ai: dict, monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[tuple[str | None, bool]] = []

    def cli(chat: Any, prompt: str, *_: Any) -> None:
        seen.append((chat.session_id, "<board.md>" in prompt and "Resultado da T1" in prompt))
        if chat.session_id == "nativa-2":
            raise chat_service.ChatError(502, "No conversation found")
        chat.session_id = f"nativa-{len(seen)}"
        chat.emit("message.delta", text="ok")

    monkeypatch.setattr(chat_service, "_run_cli", cli)
    p = new(granted, tasks=[{"title": t, "worker": "revisor"} for t in "abc"])
    assert run(granted, p["id"])["status"] == "done"
    # Retoma a sessão, sempre com o quadro no prompt; quando ela some, recomeça sem ela e nada se perde.
    assert seen == [(None, False), ("nativa-1", True), ("nativa-2", True), (None, True)]


def test_resumed_task_pays_only_its_part(granted: TestClient, ai: dict, monkeypatch: pytest.MonkeyPatch) -> None:
    totals = iter([0.02, 0.05])

    def cli(chat: Any, *_: Any) -> None:
        chat.session_id = "s"
        chat.emit("message.delta", text="ok")
        chat_service.claude_line(chat, {"type": "result", "total_cost_usd": next(totals)})

    monkeypatch.setattr(chat_service, "_run_cli", cli)
    p = new(granted, tasks=[{"title": t, "worker": "revisor"} for t in "ab"])
    assert [r["costUsd"] for r in run(granted, p["id"])["runs"]] == pytest.approx([0.02, 0.03])


def test_board_tools_check_what_the_model_sends(granted: TestClient, ai: dict) -> None:
    d = desk(granted)
    base = folder(d.project_id)
    good = {"tipo": "dado", "titulo": "a", "conteudo": "b"}
    assert tools.call(d, "consultar_quadro", {}) == ("Nada publicado sobre isso ainda.", True)
    for change in ({"tipo": "resultado"}, {"titulo": " "}, {"conteudo": ""}, {"conteudo": "x" * 6001}, {"baseado_em": [9]},
                   {"baseado_em": ["1"]}, {"baseado_em": "1"}, {"outro": 1}):
        assert not tools.call(d, "publicar_no_quadro", {**good, **change})[1], change
    assert tools.call(d, "publicar_no_quadro", {**good, "conteudo": "y" * 5000}) == ("Publicado como #1.", True)
    assert "continua" in tools.call(d, "consultar_quadro", {"busca": "YYY"})[0]
    assert "y" * 5000 in tools.call(d, "consultar_quadro", {"numero": 1})[0]
    d.published = tools.MAX_PUBLISH
    assert not tools.call(d, "publicar_no_quadro", good)[1]
    # Documentos: só os do plano e os de references/.
    (base / "references" / "notas.md").write_text("nota", encoding="utf-8")
    (base / "references" / ".env").write_text("segredo", encoding="utf-8")
    assert tools.call(d, "ler_documento", {})[0].splitlines() == ["rule.md", "plan.md", "board.md", "references/notas.md"]
    assert tools.call(d, "ler_documento", {"nome": "references/notas.md"}) == ("nota", True)
    for name in ("references/.env", "../x", "references/../claims.md", str(base / "claims.md")):
        assert not tools.call(d, "ler_documento", {"nome": name})[1], name


def test_rules_belong_to_the_person(granted: TestClient, ai: dict) -> None:
    p = new(granted)
    path = folder(p["id"]) / "rule.md"
    assert path.read_text(encoding="utf-8") == board.RULES
    path.write_text("Responda em inglês", encoding="utf-8")
    fresh = board.sync(p["id"])
    assert path.read_text(encoding="utf-8") == "Responda em inglês" in board.dispatch(fresh, fresh["tasks"][0])


def test_shelf_fits_and_says_what_is_missing() -> None:
    entries = [{"number": n, "kind": "dado", "author": "a", "task": n, "title": f"t{n}", "content": "z" * 500, "basedOn": []} for n in range(1, 101)]
    text = board.shelf(entries, 5000, lambda e: e["task"] == 1)
    assert text.startswith("### #1 ") and "#100" in text and "ficaram de fora" in text and len(text) < 5600
