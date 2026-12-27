"""Servidor MCP (HTTP) que leva as ferramentas do quadro aos programas de IA.

Existe só durante uma tarefa: escuta em 127.0.0.1, numa porta aleatória, e exige uma
senha nova a cada vez. A senha vai por variável de ambiente, nunca na linha de comando.
Não passa pela API do app: o celular não alcança isto.
"""

from __future__ import annotations

import json
import secrets
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from app import __version__
from app.ant import tools
from app.services.chat_service import McpServer

MAX_BODY = 1_000_000
PROTOCOL = "2025-06-18"


def answer(desk: tools.Desk, message: Any) -> dict[str, Any] | None:
    """Uma mensagem JSON-RPC. None = notificação, sem resposta."""
    if not isinstance(message, dict) or "id" not in message:
        return None
    method, params = message.get("method"), message.get("params")
    params = params if isinstance(params, dict) else {}
    result: dict[str, Any]
    if method == "initialize":
        result = {"protocolVersion": params.get("protocolVersion") or PROTOCOL, "capabilities": {"tools": {}},
                  "serverInfo": {"name": tools.SERVER, "version": __version__}}
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": [{"name": t.name, "description": t.description, "inputSchema": t.schema,
                             "annotations": {"readOnlyHint": t.name in ("consultar_quadro", "ler_documento"), "destructiveHint": False,
                                             "openWorldHint": t.pc}} for t in tools.catalog(desk)]}
    elif method == "tools/call":
        text, ok = tools.call(desk, str(params.get("name")), params.get("arguments") or {})
        result = {"content": [{"type": "text", "text": text}], "isError": not ok}
    else:
        return {"jsonrpc": "2.0", "id": message["id"], "error": {"code": -32601, "message": "Método desconhecido"}}
    return {"jsonrpc": "2.0", "id": message["id"], "result": result}


class _Server(ThreadingHTTPServer):
    daemon_threads = True
    block_on_close = False

    def handle_error(self, request: Any, client_address: Any) -> None:
        pass  # o programa fecha a conexão ao terminar: não é erro


@contextmanager
def serve(desk: tools.Desk) -> Iterator[McpServer]:
    token = secrets.token_urlsafe(32)
    expected = f"Bearer {token}".encode()

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        timeout = 60

        def log_message(self, *_: Any) -> None:
            pass

        def _reply(self, status: int, body: Any = None) -> None:
            data = b"" if body is None else json.dumps(body, ensure_ascii=False).encode()
            self.send_response(status)
            if data:
                self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            if status >= 400:  # o corpo pode não ter sido lido
                self.send_header("Connection", "close")
                self.close_connection = True
            self.end_headers()
            self.wfile.write(data)

        def do_POST(self) -> None:
            given = (self.headers.get("Authorization") or "").encode()
            if self.path != "/mcp" or self.headers.get("Origin") or not secrets.compare_digest(given, expected):
                return self._reply(403)
            try:
                size = int(self.headers.get("Content-Length") or "")
                if not 0 < size <= MAX_BODY:
                    return self._reply(413)
                message = json.loads(self.rfile.read(size))
            except ValueError:
                return self._reply(400)
            reply = answer(desk, message)
            self._reply(202 if reply is None else 200, reply)

        def do_GET(self) -> None:
            self._reply(405)  # sem canal de eventos: cada chamada responde na hora

        do_DELETE = do_GET

    server = _Server(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, args=(0.05,), name="ant-mcp", daemon=True).start()
    try:
        yield McpServer(tools.SERVER, f"http://127.0.0.1:{server.server_port}/mcp", token)
    finally:
        server.shutdown()
        server.server_close()
