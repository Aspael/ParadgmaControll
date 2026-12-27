"""Adaptadores: ligam cada IA ao quadro. Todos recebem o mesmo prompt e as mesmas
ferramentas do quadro (tools.py); só muda como elas chegam ao modelo.

- run_agent: Ollama, Anthropic e OpenAI, com create_agent. Tem também ferramentas de
  arquivo presas à pasta de trabalho e, nos níveis com comandos, o terminal (pc.py);
- run_cli: Claude Code, Codex e OpenCode, com as ferramentas do quadro por MCP e as de
  arquivo do próprio programa, nos mesmos níveis de permissão do chat.

Uma tarefa tem UM laço só. A sessão nativa dos programas é cache: retomar economiza
tokens, mas o prompt leva o quadro e perder a sessão não perde nada.
"""

from __future__ import annotations

import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from app.ant import mcp, pc, tools
from app.core.config import AI_KEY_VARS, get_settings
from app.services import agents_service, chat_service, session_adapters

AGENTS = {"ollama": "Ollama", "anthropic": "Anthropic (API)", "openai": "OpenAI (API)"}
CLIS = {"claude_code": "Claude Code", "codex": "Codex", "opencode": "OpenCode"}
NAMES = {**AGENTS, **CLIS}
MAX_FILE = 60_000


class RunError(Exception):
    """A tarefa não terminou: a mensagem vai para o resultado."""


class Stopped(RunError):
    pass


class OverBudget(RunError):
    pass


@dataclass
class Job:
    """Uma tarefa em execução e o que ela gastou."""

    executor: str
    model: str
    level: str
    folder: Path
    area: str = ""
    price: tuple[float, float] | None = None   # US$ por 1M de tokens: entrada, saída
    budget: float | None = None                # quanto ainda pode gastar
    stop: threading.Event = field(default_factory=threading.Event)
    notify: Any = lambda text: None
    report: Any = lambda job: None             # o gasto mudou
    input_tokens: int = 0
    output_tokens: int = 0
    cost: float | None = None
    chat: _Chat | None = None
    desk: tools.Desk | None = None             # None = sem quadro (o orquestrador)
    cache: dict[str, tuple[str, float]] = field(default_factory=dict)  # worker → sessão nativa e o custo já informado por ela

    def spend(self, input_tokens: int, output_tokens: int) -> None:
        self.input_tokens += input_tokens
        self.output_tokens += output_tokens
        if self.executor == "ollama":
            self.cost = 0.0
        elif self.price:
            self.cost = (self.input_tokens * self.price[0] + self.output_tokens * self.price[1]) / 1_000_000
        self.report(self)

    def cancel(self) -> None:
        self.stop.set()
        if self.chat:
            self.chat.stopping = True
            if self.chat.proc:
                agents_service._kill_tree(self.chat.proc)


def run(job: Job, prompt: str) -> str:
    text = ADAPTERS[job.executor](job, prompt)
    if job.stop.is_set():
        raise Stopped("Interrompida.")
    if not text.strip():
        raise RunError("A IA terminou sem responder.")
    return text.strip()


# --- create_agent --------------------------------------------------------------

def file_tools(folder: Path, area: str, write: bool, anywhere: bool = False) -> list[Any]:
    """Ferramentas de arquivo. Um erro volta como texto: exceção derrubaria o agente."""
    from langchain_core.tools import tool

    base = folder.resolve()
    lane = (base / area).resolve() if area else base

    def inside(path: str) -> Path:
        target = (base / path).resolve()
        name = target.name.lower()
        if ":" in path.replace("\\", "/").split("/")[-1] or not (anywhere or target.is_relative_to(base)):
            raise ValueError("fora da pasta de trabalho")
        if name == ".env" or name.startswith(".env."):
            raise ValueError("arquivos .env são bloqueados")
        return target

    @tool
    def listar_arquivos(pasta: str = ".") -> str:
        """Lista os arquivos e as pastas dentro de uma pasta de trabalho."""
        try:
            items = sorted(inside(pasta).iterdir())
            return "\n".join(f"{(i.relative_to(base) if i.is_relative_to(base) else i).as_posix()}{'/' if i.is_dir() else ''}"
                             for i in items[:200]) or "(vazia)"
        except (OSError, ValueError) as err:
            return f"Erro: {err}"

    @tool
    def ler_arquivo(caminho: str) -> str:
        """Lê um arquivo de texto da pasta de trabalho."""
        try:
            with inside(caminho).open(encoding="utf-8", errors="replace") as f:
                return f.read(MAX_FILE)
        except (OSError, ValueError) as err:
            return f"Erro: {err}"

    @tool
    def escrever_arquivo(caminho: str, conteudo: str) -> str:
        """Cria um arquivo de texto ou troca o conteúdo inteiro dele."""
        try:
            target = inside(caminho)
            if not target.is_relative_to(lane):
                return f"Erro: a sua área é {area}"
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(conteudo, encoding="utf-8", newline="\n")
            return "Arquivo salvo."
        except (OSError, ValueError) as err:
            return f"Erro: {err}"

    return [listar_arquivos, ler_arquivo, *([escrever_arquivo] if write else [])]


def chat_model(executor: str, model: str) -> Any:
    import os

    if executor == "ollama":
        from langchain_ollama import ChatOllama

        return ChatOllama(model=model, base_url=session_adapters._address("ollama"), num_ctx=8192)
    key = os.environ.get(AI_KEY_VARS[executor])
    if not key:
        raise RunError(f"Falta a chave {AI_KEY_VARS[executor]} no Windows.")
    if executor == "anthropic":
        from langchain_anthropic import ChatAnthropic

        return ChatAnthropic(model=model, api_key=key, timeout=300, max_retries=2)
    from langchain_openai import ChatOpenAI

    return ChatOpenAI(model=model, api_key=key, timeout=300, max_retries=2)


def _tools(job: Job) -> list[Any]:
    if job.executor == "ollama" and not chat_service._ollama_tools(session_adapters._address("ollama"), job.model):
        job.notify("Este modelo do Ollama não usa ferramentas: a resposta será só texto")
        return []
    shared = tools.langchain(job.desk) if job.desk else []
    terminal = [pc.command_tool(job.folder, job.stop)] if job.level in pc.LEVELS else []
    return [*shared, *file_tools(job.folder, job.area, job.level != "read", job.level == "full"), *terminal]


def run_agent(job: Job, prompt: str) -> str:
    from langchain.agents import create_agent
    from langchain.agents.middleware import ModelCallLimitMiddleware
    from langsmith import tracing_context

    calls = get_settings().limits.max_tool_calls
    final = ""
    try:
        agent = create_agent(
            chat_model(job.executor, job.model), _tools(job),
            system_prompt="Você executa uma tarefa de um plano, sozinho, no computador do usuário. Responda em português.",
            middleware=[ModelCallLimitMiddleware(run_limit=calls, exit_behavior="error")],
            checkpointer=False,
        )
        # Sem LangSmith: o conteúdo do plano não sai para um serviço de rastreio.
        with tracing_context(enabled=False):
            stream = agent.stream({"messages": [{"role": "user", "content": prompt}]},
                                  {"recursion_limit": calls * 5 + 10}, stream_mode="updates")
            for update in stream:
                for values in update.values():
                    for message in (values or {}).get("messages", []):
                        if message.type != "ai":
                            continue
                        usage = message.usage_metadata or {}
                        job.spend(usage.get("input_tokens", 0), usage.get("output_tokens", 0))
                        final = str(message.text)
                        for call in message.tool_calls:
                            if call["name"] == "publicar_no_quadro":
                                continue  # a própria ferramenta avisa, com o número
                            job.notify(f"{call['name']} {next((call['args'][k] for k in ('comando', 'caminho', 'pasta', 'nome', 'endereco') if call['args'].get(k)), '')}".strip())
                if job.stop.is_set():
                    raise Stopped("Interrompida.")
                if job.budget is not None and (job.cost or 0) > job.budget:
                    raise OverBudget("O orçamento da sessão acabou no meio da tarefa.")
    except RunError:
        raise
    except Exception as err:  # noqa: BLE001 - cada provedor tem os seus erros
        raise RunError(f"O agente falhou: {str(err)[:300] or type(err).__name__}") from None
    return final


# --- Programas de IA (CLI) -------------------------------------------------------

class _Chat(chat_service.Chat):
    """Conversa de uma tarefa: guarda só a última mensagem e avisa as ferramentas."""

    def __init__(self, job: Job) -> None:
        super().__init__("ant", job.executor, job.folder)
        self.job, self.text, self.ended = job, "", False

    def emit(self, kind: str, **values: Any) -> None:
        if kind == "message.delta":
            if self.ended:
                self.text, self.ended = "", False
            self.text += values["text"]
        elif kind == "message.end":
            self.ended = True
        elif kind == "tool.call" and values["name"].endswith("publicar_no_quadro"):
            pass  # a própria ferramenta avisa, com o número
        elif kind == "tool.call":
            self.job.notify(f"{values['name']} {values['input']}")
        elif kind == "tool.denied":
            self.job.notify(f"{values['name']} foi negado pelo nível de permissão")
        elif kind == "usage":
            self.job.input_tokens = values["used"] or 0  # os programas informam só o total
            if values["cost"] is not None:
                self.job.cost = values["cost"]
            self.job.report(self.job)


def run_cli(job: Job, prompt: str) -> str:
    if job.desk is None:
        return _turn(job, prompt, None, None)
    with mcp.serve(job.desk) as server:
        cached = job.cache.pop(job.desk.worker, None)
        if cached:
            try:
                return _turn(job, prompt, server, cached)
            except RunError:
                # A sessão nativa sumiu ou não abre. Se nada chegou a rodar, recomeça sem ela.
                chat = job.chat
                if job.stop.is_set() or chat is None or chat.calls or chat.text or job.input_tokens:
                    raise
                job.notify("Cache do programa descartado: recomeçando só com o quadro")
        return _turn(job, prompt, server, None)


def _turn(job: Job, prompt: str, server: chat_service.McpServer | None, cached: tuple[str, float] | None) -> str:
    chat = job.chat = _Chat(job)
    chat.mcp, chat.web = server, job.level in pc.LEVELS
    if cached:
        chat.session_id, chat.reported = cached
    chat.messages.append({})  # o Codex usa isto para numerar as chamadas
    if job.stop.is_set():
        raise Stopped("Interrompida.")
    try:
        chat_service._run_cli(chat, prompt, job.model or None, job.level)
    except chat_service.ChatError as err:
        raise (Stopped if job.stop.is_set() else RunError)(str(err)) from None
    if job.desk and chat.session_id:
        job.cache[job.desk.worker] = (chat.session_id, chat.reported)
    return chat.text


# Um por executor: (tarefa, prompt) → resposta final. Uma IA nova entra aqui.
ADAPTERS: dict[str, Callable[[Job, str], str]] = {**dict.fromkeys(AGENTS, run_agent), **dict.fromkeys(CLIS, run_cli)}
