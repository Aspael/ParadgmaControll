"""MCPs: lista, ligar, acrescentar, e o uso pelos agentes do modo Ant."""

import json
import socket
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.ant import board
from app.mcps import builtin, client, service
from app.services import tailscale_service
from tests.conftest import ORIGIN
from tests.test_ant import ai, new, plan, rpc, run, say, wait  # noqa: F401 - ai é fixture

FAKE = '''
import json, os, sys
print("aviso que não é JSON", flush=True)
for line in sys.stdin:
    m = json.loads(line)
    if "id" not in m: continue
    if m["method"] == "initialize": r = {"protocolVersion": "2025-06-18", "capabilities": {}, "serverInfo": {"name": "f", "version": "1"}}
    elif m["method"] == "tools/list":
        print(json.dumps({"jsonrpc": "2.0", "id": 99, "method": "ping"}), flush=True)
        r = {"tools": [{"name": "somar", "description": "Soma", "inputSchema": {"type": "object", "properties": {"a": {"type": "integer"}, "b": {"type": "integer"}}, "required": ["a", "b"]}},
                       {"name": "ambiente", "inputSchema": {"type": "object", "properties": {}}}, {"name": "cair", "inputSchema": {"type": "object"}}]}
    elif m["method"] == "tools/call":
        name, a = m["params"]["name"], m["params"]["arguments"]
        if name == "cair": print("morri", file=sys.stderr); sys.exit(3)
        r = {"content": [{"type": "text", "text": str(a["a"] + a["b"]) if name == "somar" else ",".join(sorted(os.environ))}]}
    else: continue
    print(json.dumps({"jsonrpc": "2.0", "id": m["id"], "result": r}), flush=True)
'''


@pytest.fixture
def fake(tmp_path: Path) -> str:
    path = tmp_path / "fake mcp.py"
    path.write_text(FAKE, encoding="utf-8")
    return f'"{sys.executable}" "{path}"'


def get(c: TestClient, mcp_id: str) -> dict[str, Any]:
    return next(s for s in c.get("/api/mcps").json()["servers"] if s["id"] == mcp_id)


def add(c: TestClient, **values: Any) -> Any:
    return c.post("/api/mcps", json={"name": "Soma", **values}, headers=ORIGIN)


def switch(c: TestClient, mcp_id: str, on: bool) -> Any:
    return c.patch(f"/api/mcps/{mcp_id}", json={"on": on}, headers=ORIGIN)


def checked(c: TestClient, mcp_id: str) -> dict[str, Any]:
    wait(lambda: get(c, mcp_id)["state"] != "checking")
    return get(c, mcp_id)


def test_list_says_what_each_one_is_for(granted: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(tailscale_service, "find_tailscale", lambda: None)
    found = granted.get("/api/mcps").json()
    assert {s["id"]: s["state"] for s in found["servers"]} == {"memoria": "on", "web": "on", "tailscale": "off", "playwright": "off"}
    assert all(s["about"] for s in found["servers"]) and found["canAdd"]
    assert [t["name"] for t in get(granted, "memoria")["tools"]] == ["ler_licoes", "registrar_licao"]
    assert switch(granted, "tailscale", True).status_code == 409 and "instalado" in get(granted, "tailscale")["missing"]
    assert switch(granted, "web", False).json()["state"] == "off" == get(granted, "web")["state"]
    assert [m["id"] for m in granted.get("/api/ant/options").json()["mcps"]] == ["memoria"]
    assert switch(granted, "nada", True).status_code == 404
    assert granted.delete("/api/mcps/web", headers=ORIGIN).status_code == 409


def test_needs_granted_device(paired: TestClient) -> None:
    assert paired.get("/api/mcps").status_code == 403 and add(paired, command="x").status_code == 403


def test_add_your_own(granted: TestClient, fake: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PARADGMA_SEGREDO", "x")
    monkeypatch.setenv("OUTRA_CHAVE", "y")
    monkeypatch.setenv("MINHA_CHAVE", "z")
    r = add(granted, about="Faz contas", command=fake, env=["MINHA_CHAVE"])
    assert r.status_code == 200, r.text
    row = checked(granted, "soma")
    assert (row["state"], row["error"], row["kind"], [t["name"] for t in row["tools"]]) == ("on", None, "custom", ["somar", "ambiente", "cair"])
    assert add(granted, command=fake).status_code == 409  # nome repetido
    hub = service.Hub("commands", None, "eu", client.never)
    try:
        assert not hub._open  # só abre quando usam
        assert hub.call("soma_somar", {"a": 2, "b": 3}) == ("5", True)
        names = hub.call("soma_ambiente", {})[0].upper().split(",")
        assert "MINHA_CHAVE" in names and "PATH" in names and not {"OUTRA_CHAVE", "PARADGMA_SEGREDO"} & set(names)
        text, ok = hub.call("soma_cair", {})
        assert not ok and "morri" in text
        proc = hub._open["soma"]._proc  # type: ignore[attr-defined]
    finally:
        hub.close()
    assert proc.poll() is not None
    assert "soma_somar" not in service.Hub("edit", None, "eu", client.never).tools  # sem comandos, sem programa de fora
    assert "soma_somar" not in service.Hub("full", ["web"], "eu", client.never).tools
    assert granted.delete("/api/mcps/soma", headers=ORIGIN).status_code == 204
    assert switch(granted, "soma", True).status_code == 404


@pytest.mark.parametrize("values", [
    {}, {"command": "npx x", "url": "https://a.test"}, {"command": "npx x & calc"}, {"command": 'npx "x'}, {"command": "npx %PATH%"},
    {"url": "http://exemplo.test/mcp"}, {"url": "https://eu:senha@exemplo.test"}, {"url": "file:///c:/x"},
    {"command": "npx x", "env": ["PARADGMA_OPENAI_API_KEY"]}, {"command": "npx x", "env": ["A=1"]}, {"name": "???", "command": "npx x"},
])
def test_add_is_checked(granted: TestClient, values: dict) -> None:
    assert add(granted, **values).status_code == 422
    assert len(granted.get("/api/mcps").json()["servers"]) == 4


def test_a_broken_one_stays_off_and_says_why(granted: TestClient) -> None:
    add(granted, command="programa-que-nao-existe --x")
    row = checked(granted, "soma")
    assert row["state"] == "off" and "programa-que-nao-existe" in row["error"]
    add(granted, name="Chave", command=f'"{sys.executable}" -V', env=["VARIAVEL_QUE_NAO_EXISTE"])
    assert "VARIAVEL_QUE_NAO_EXISTE" in checked(granted, "chave")["error"]
    add(granted, name="Mudo", command=f'"{sys.executable}" -V')
    assert "fechou sozinho" in checked(granted, "mudo")["error"]


def test_commands_off_on_the_pc(granted: TestClient, fake: str, monkeypatch: pytest.MonkeyPatch) -> None:
    add(granted, command=fake)
    checked(granted, "soma")
    monkeypatch.setattr(service, "commands_allowed", lambda: False)
    assert add(granted, name="outro", command=fake).status_code == 403 and switch(granted, "playwright", True).status_code == 403
    assert "soma_somar" not in service.Hub("full", None, "eu", client.never).tools


def test_stop_interrupts_a_call(tmp_path: Path) -> None:
    script = tmp_path / "surdo.py"
    script.write_text("import sys\nfor _ in sys.stdin: pass\n", encoding="utf-8")
    stop = threading.Event()
    opened = client.StdioClient([sys.executable, str(script)], [], tmp_path / "w", stop.is_set)
    threading.Timer(0.3, stop.set).start()
    start = time.monotonic()
    try:
        with pytest.raises(client.McpError, match="Interrompido"):
            opened.start()
    finally:
        opened.close()
    assert time.monotonic() - start < 5


def test_http_server(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[tuple[str | None, str | None]] = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_: Any) -> None: ...

        def do_POST(self) -> None:
            m = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            seen.append((self.headers.get("Authorization"), self.headers.get("Mcp-Session-Id")))
            sse = m["method"] == "tools/list"
            reply = json.dumps({"jsonrpc": "2.0", "id": m.get("id"), "result": {"tools": [{"name": "a"}]} if sse else {}})
            data = (f'event: message\ndata: {{"jsonrpc":"2.0","method":"notifications/x"}}\n\ndata: {reply}\n\n' if sse else reply).encode()
            self.send_response(302 if self.path == "/fora" else 200)
            self.send_header("Location", "http://127.0.0.1:1/")
            self.send_header("Mcp-Session-Id", "s1")
            self.send_header("Content-Type", "text/event-stream" if sse else "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}"
    monkeypatch.setenv("MEU_TOKEN", "abc")
    try:
        opened = client.HttpClient(f"{base}/mcp", "MEU_TOKEN")
        opened.start()
        assert opened.tools() == [{"name": "a"}]
        assert seen[0] == ("Bearer abc", None) and seen[-1] == ("Bearer abc", "s1")
        with pytest.raises(client.McpError, match="302"):  # a senha não segue para outro endereço
            client.HttpClient(f"{base}/fora", "MEU_TOKEN").start()
    finally:
        server.shutdown()
        server.server_close()


def test_lessons(granted: TestClient) -> None:
    assert "Nenhuma" in builtin.read_lessons("eu")
    builtin.add_lesson("Loja · api", "decisao", "Usar SQLite", "Porque é simples.\n## isca")
    builtin.add_lesson("Loja · api", "licao", "Testar antes", "Sempre.")
    assert "Já existe" in builtin.add_lesson("x", "licao", "usar sqlite", "de novo")
    text = builtin.read_lessons("eu")
    assert text.index("Testar antes") < text.index("Usar SQLite") and "Loja · api" in text
    assert "Testar" not in builtin.read_lessons("eu", "sqlite") and len(builtin._items(builtin.lessons())) == 2
    shown = granted.get("/api/mcps/lessons").json()
    assert shown["file"] == "planos/lessons.md" and shown["text"].startswith("# Lições e decisões")
    for bad in (("outro", "a", "b"), ("licao", "", "b"), ("licao", "a", "x" * 2000)):
        with pytest.raises(builtin.ToolFail):
            builtin.add_lesson("x", *bad)


@pytest.mark.parametrize("ip", ["127.0.0.1", "10.0.0.5", "192.168.0.1", "100.100.1.1", "169.254.169.254", "0.0.0.0", "::1", "::ffff:127.0.0.1", "fd7a:115c:a1e0::1", "64:ff9b::7f00:1"])
def test_fetch_stays_out_of_the_private_network(monkeypatch: pytest.MonkeyPatch, ip: str) -> None:
    monkeypatch.setattr(socket, "getaddrinfo", lambda *_, **__: [(0, 0, 0, "", ("93.184.216.34", 80)), (0, 0, 0, "", (ip, 80))])
    monkeypatch.setattr(socket, "create_connection", lambda *_: pytest.fail("conectou"))
    with pytest.raises(builtin.ToolFail, match="públicos"):
        builtin.fetch_page("eu", "http://exemplo.test")


def test_fetch_turns_html_into_text(monkeypatch: pytest.MonkeyPatch) -> None:
    html = "<html><head><title>Oi</title><style>x{}</style><body><h1>Título</h1><script>ruim()</script><p>Um <a href='/b'>link</a></p>" + "z" * 12_000
    answers = {"http://exemplo.test/": (302, "", "/a", b""), "http://exemplo.test/a": (200, "text/html; charset=utf-8", "", html.encode()),
               "http://exemplo.test/foto": (200, "image/png", "", b"x")}
    monkeypatch.setattr(builtin, "_get", lambda url: answers[url])
    text = builtin.fetch_page("eu", "http://exemplo.test/")
    assert "resposta 200 · Oi" in text and "Título" in text and "link (http://exemplo.test/b)" in text and "ruim" not in text and "inicio=10000" in text
    assert "continua" not in builtin.fetch_page("eu", "http://exemplo.test/a", 10_000)
    with pytest.raises(builtin.ToolFail, match="não é texto"):
        builtin.fetch_page("eu", "http://exemplo.test/foto")
    for bad in ("file:///c:/x", "http://a:b@exemplo.test", "ftp://x"):
        monkeypatch.undo()
        with pytest.raises(builtin.ToolFail):
            builtin.fetch_page("eu", bad)


def test_tailscale_only_reads(monkeypatch: pytest.MonkeyPatch) -> None:
    asked: list[list[str]] = []
    data = {"BackendState": "Running", "Self": {"HostName": "pc", "OS": "windows", "TailscaleIPs": ["100.64.0.1"]},
            "Peer": {"k": {"HostName": "celular", "DNSName": "celular.x.", "OS": "android", "Online": False, "TailscaleIPs": ["100.64.0.2"], "LastSeen": "2026-01-02T00:00:00Z"}}}
    monkeypatch.setattr(tailscale_service, "_run", lambda args: asked.append(args) or (json.dumps(data) if args[0] == "status" else "pong"))
    text = builtin.tailnet_devices("eu")
    assert "- pc (windows, este PC) · online · 100.64.0.1" in text and "- celular (android) · offline · 100.64.0.2 · visto em 2026-01-02" in text
    assert builtin.tailnet_ping("eu", "Celular") == "pong" and asked[-1][-1] == "100.64.0.2"
    with pytest.raises(builtin.ToolFail):
        builtin.tailnet_ping("eu", "--verbose")


def test_agents_use_the_mcps(granted: TestClient, ai: dict, fake: str, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    add(granted, command=fake)
    checked(granted, "soma")
    ai["replies"] = [say(tool="soma_somar", a=20, b=22), say(tool="registrar_licao", tipo="decisao", titulo="Rota /v1", texto="Combinado."), say("pronto")]
    seen: list[Any] = []

    def cli(chat: Any, prompt: str, *_: Any) -> None:
        listed = rpc(chat.mcp, "tools/list")[1]["result"]["tools"]
        seen.append([t["name"] for t in listed])
        seen.append(rpc(chat.mcp, "tools/call", name="ler_licoes", arguments={"busca": "v1"})[1]["result"])
        seen.append(rpc(chat.mcp, "tools/call", name="soma_somar", arguments={"a": 1})[1]["result"])
        chat.emit("message.delta", text="ok")

    from app.services import chat_service
    monkeypatch.setattr(chat_service, "_run_cli", cli)
    team = plan()["workers"]
    p = new(granted, level="commands", workers=[team[0], {**team[1], "mcps": ["memoria", "nao-existe"]}])
    assert [w["mcps"] for w in p["workers"]] == [None, ["memoria"]]
    done = run(granted, p["id"])
    assert done["status"] == "done", done["runs"]
    assert "Combinado." in builtin.lessons() and "Loja de Açaí · api" in builtin.lessons()
    names, lesson, denied = seen
    assert "ler_licoes" in names and "soma_somar" not in names and "buscar_pagina" not in names
    assert "Combinado." in lesson["content"][0]["text"] and denied["isError"]


def test_prompt_and_form_name_the_mcps(granted: TestClient, ai: dict) -> None:  # noqa: F811
    p = new(granted)
    text = board.dispatch(p, p["tasks"][0], service.Hub(p["level"], None, "x", client.never).names())
    assert "Memória: Guarda decisões" in text and "Páginas da web" not in text  # nível sem comandos
