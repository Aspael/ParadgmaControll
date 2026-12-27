"""Cliente MCP: um programa do PC por entrada/saída, ou um servidor por HTTP."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from pathlib import Path
from typing import Any

from app import __version__
from app.services import agents_service

PROTOCOL = "2025-06-18"
MAX_MESSAGE = 5_000_000
MAX_TOOLS = 100
# O que um programa precisa para abrir no Windows. O resto (chaves, senhas) só vai se a pessoa listar.
BASE_ENV = {
    "PATH", "PATHEXT", "SYSTEMROOT", "SYSTEMDRIVE", "WINDIR", "COMSPEC", "TEMP", "TMP", "HOME", "HOMEDRIVE", "HOMEPATH", "USERPROFILE",
    "USERNAME", "APPDATA", "LOCALAPPDATA", "PROGRAMDATA", "PROGRAMFILES", "PROGRAMFILES(X86)", "PROGRAMW6432", "COMMONPROGRAMFILES",
    "COMMONPROGRAMFILES(X86)", "NUMBER_OF_PROCESSORS", "PROCESSOR_ARCHITECTURE", "OS", "LANG",
}


class McpError(Exception):
    """A mensagem já vem pronta para a pessoa ou para o modelo."""


def never() -> bool:
    return False


class _Client:
    def __init__(self, stopped: Callable[[], bool]) -> None:
        self.stopped = stopped
        self._id = 0

    def start(self) -> None:
        self.request("initialize", {
            "protocolVersion": PROTOCOL, "capabilities": {}, "clientInfo": {"name": "paradgma", "version": __version__}}, 100)
        self.notify("notifications/initialized")

    def tools(self) -> list[dict[str, Any]]:
        found: list[dict[str, Any]] = []
        params: dict[str, Any] = {}
        while True:
            page = self.request("tools/list", params, 30)
            found += [t for t in page.get("tools") or [] if isinstance(t, dict) and isinstance(t.get("name"), str)]
            if not page.get("nextCursor") or len(found) >= MAX_TOOLS:
                return found[:MAX_TOOLS]
            params = {"cursor": page["nextCursor"]}

    def call(self, name: str, args: dict[str, Any], timeout: float = 120) -> str:
        result = self.request("tools/call", {"name": name, "arguments": args}, timeout)
        parts = []
        for item in result.get("content") or []:
            if isinstance(item, dict):
                text = item.get("text") or (item.get("resource") or {}).get("text")
                parts.append(str(text) if text else f"({item.get('type') or 'conteúdo'} que não é texto)")
        text = "\n".join(parts) or json.dumps(result.get("structuredContent") or {}, ensure_ascii=False)
        if result.get("isError"):
            raise McpError(text[:2000])
        return text

    def request(self, method: str, params: dict[str, Any], timeout: float) -> dict[str, Any]:
        raise NotImplementedError

    def notify(self, method: str) -> None:
        raise NotImplementedError

    def close(self) -> None:
        raise NotImplementedError


def _result(reply: dict[str, Any]) -> dict[str, Any]:
    if "error" in reply:
        error = reply["error"] if isinstance(reply["error"], dict) else {}
        raise McpError(f"O MCP recusou: {str(error.get('message') or 'erro sem descrição')[:500]}")
    return reply["result"] if isinstance(reply.get("result"), dict) else {}


class StdioClient(_Client):
    def __init__(self, command: list[str], env: list[str], cwd: Path, stopped: Callable[[], bool] = never) -> None:
        super().__init__(stopped)
        exe = shutil.which(command[0])
        if not exe:
            raise McpError(f"Não achei o programa {command[0]} no PC.")
        if missing := [name for name in env if name not in os.environ]:
            raise McpError(f"Falta a variável {', '.join(missing)} no Windows. Depois de criar, reabra o Paradgma.")
        wanted = {name.upper() for name in env}
        cwd.mkdir(parents=True, exist_ok=True)
        self._replies: dict[int, dict[str, Any]] = {}
        self._changed = threading.Condition()
        self._ended = False
        self._errors: list[str] = []
        self._write = threading.Lock()
        try:
            self._proc = subprocess.Popen(  # noqa: S603 - comando cadastrado pela pessoa
                [exe, *command[1:]], cwd=str(cwd), env={k: v for k, v in os.environ.items() if k.upper() in BASE_ENV | wanted},
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8", errors="replace",
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except OSError as err:
            raise McpError(f"O Windows não abriu {command[0]}: {err.strerror or err}") from None
        threading.Thread(target=self._read, name="mcp-saida", daemon=True).start()
        self._drain = threading.Thread(target=self._read_errors, name="mcp-erros", daemon=True)
        self._drain.start()

    def _read_errors(self) -> None:
        assert self._proc.stderr
        for line in self._proc.stderr:
            self._errors = [*self._errors[-9:], line.strip()[:300]]

    def _read(self) -> None:
        assert self._proc.stdout
        try:
            while line := self._proc.stdout.readline(MAX_MESSAGE):
                try:
                    message = json.loads(line)
                except ValueError:
                    continue  # há programas que escrevem avisos aqui
                if not isinstance(message, dict):
                    continue
                if "method" in message and "id" in message:  # pedido do servidor: só o ping é atendido
                    answer = {"result": {}} if message["method"] == "ping" else {"error": {"code": -32601, "message": "não suportado"}}
                    try:
                        self._send({"id": message["id"], **answer})
                    except McpError:
                        break
                elif isinstance(message.get("id"), int):
                    with self._changed:
                        self._replies[message["id"]] = message
                        self._changed.notify_all()
        except (OSError, ValueError):
            pass
        with self._changed:
            self._ended = True
            self._changed.notify_all()

    def _send(self, message: dict[str, Any]) -> None:
        assert self._proc.stdin
        try:
            with self._write:
                self._proc.stdin.write(json.dumps({"jsonrpc": "2.0", **message}, ensure_ascii=False) + "\n")
                self._proc.stdin.flush()
        except (OSError, ValueError):
            raise self._closed() from None

    def _closed(self) -> McpError:
        self._drain.join(1)
        detail = next((e for e in reversed(self._errors) if e), "").replace(str(Path.home()), "~")
        return McpError(f"O MCP fechou sozinho.{' ' + detail if detail else ''}")

    def request(self, method: str, params: dict[str, Any], timeout: float) -> dict[str, Any]:
        with self._changed:
            self._id += 1
            number = self._id
        self._send({"id": number, "method": method, "params": params})
        end = time.monotonic() + timeout
        with self._changed:
            while number not in self._replies:
                if self._ended:
                    break
                if self.stopped():
                    raise McpError("Interrompido.")
                if time.monotonic() > end:
                    raise McpError(f"O MCP não respondeu em {timeout:.0f} segundos.")
                self._changed.wait(0.25)
            reply = self._replies.pop(number, None)
        if reply is None:
            raise self._closed()
        return _result(reply)

    def notify(self, method: str) -> None:
        self._send({"method": method})

    def close(self) -> None:
        try:
            assert self._proc.stdin
            self._proc.stdin.close()  # o jeito combinado de pedir para sair
            self._proc.wait(1)
        except (OSError, ValueError, subprocess.TimeoutExpired):
            pass
        agents_service._kill_tree(self._proc)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_: Any, **__: Any) -> None:
        return None  # um redirecionamento levaria a senha para outro endereço


class HttpClient(_Client):
    def __init__(self, url: str, token_var: str = "", stopped: Callable[[], bool] = never) -> None:
        super().__init__(stopped)
        self.url, self._session = url, ""
        self._headers = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream", "User-Agent": f"paradgma/{__version__}"}
        if token_var:
            if not os.environ.get(token_var):
                raise McpError(f"Falta a variável {token_var} no Windows. Depois de criar, reabra o Paradgma.")
            self._headers["Authorization"] = f"Bearer {os.environ[token_var]}"
        self._opener = urllib.request.build_opener(_NoRedirect)

    def _post(self, message: dict[str, Any], timeout: float) -> dict[str, Any] | None:
        headers = {**self._headers, **({"Mcp-Session-Id": self._session, "MCP-Protocol-Version": PROTOCOL} if self._session else {})}
        request = urllib.request.Request(self.url, json.dumps({"jsonrpc": "2.0", **message}).encode(), headers)  # noqa: S310 - http(s) conferido no cadastro
        end = time.monotonic() + timeout
        try:
            with self._opener.open(request, timeout=min(timeout, 60)) as r:
                self._session = r.headers.get("Mcp-Session-Id") or self._session
                if "id" not in message:
                    return None
                if "event-stream" not in (r.headers.get("Content-Type") or ""):
                    return json.loads(r.read(MAX_MESSAGE))
                data: list[str] = []
                while time.monotonic() < end and not self.stopped() and (raw := r.readline(MAX_MESSAGE)):
                    line = raw.decode("utf-8", "replace").rstrip("\r\n")
                    if line.startswith("data:"):
                        data.append(line[5:].lstrip())
                    elif not line and data:
                        reply = json.loads("\n".join(data))
                        data = []
                        if isinstance(reply, dict) and reply.get("id") == message["id"] and "method" not in reply:
                            return reply
        except urllib.error.HTTPError as err:
            hint = " Confira a senha (token)." if err.code in (401, 403) else ""
            raise McpError(f"O endereço respondeu com erro {err.code}.{hint}") from None
        except (OSError, ValueError):
            raise McpError("Não foi possível conversar com esse endereço.") from None
        raise McpError("Interrompido." if self.stopped() else "O MCP não respondeu a tempo.")

    def request(self, method: str, params: dict[str, Any], timeout: float) -> dict[str, Any]:
        self._id += 1
        reply = self._post({"id": self._id, "method": method, "params": params}, timeout)
        if not isinstance(reply, dict):
            raise McpError("O endereço não respondeu como um MCP.")
        return _result(reply)

    def notify(self, method: str) -> None:
        self._post({"method": method}, 20)

    def close(self) -> None:
        pass
