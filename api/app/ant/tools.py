"""As ferramentas do quadro (blackboard): um catálogo só para todos os adaptadores.

O create_agent (Ollama, Anthropic, OpenAI) recebe por `langchain()`; Claude Code, Codex e
OpenCode recebem as mesmas pelo servidor MCP local (mcp.py). Um erro volta como texto,
para o modelo corrigir e seguir.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from app.ant import board, pc, store
from app.mcps.service import Hub

SERVER = "quadro"
MAX_PUBLISH = 30       # publicações por tarefa
MAX_ANSWER = 12_000    # caracteres por consulta


class ToolError(Exception):
    pass


@dataclass
class Desk:
    """O lugar de um worker diante do quadro, durante UMA tarefa."""

    project_id: str
    worker: str
    task: int
    notify: Callable[[str], None] = lambda text: None
    published: int = 0
    needs: str = ""  # preenchido = o worker declarou que não consegue seguir
    level: str = "edit"
    hub: Hub | None = None  # os MCPs ligados que valem para este worker


def _consultar(desk: Desk, tipo: str = "", busca: str = "", numero: int = 0) -> str:
    entries = store.entries(desk.project_id)
    if numero:
        found = next((e for e in entries if e["number"] == numero), None)
        if found is None:
            raise ToolError(f"não existe a publicação #{numero}")
        return board.entry(found, board.MAX_CONTENT)
    if tipo and tipo not in board.KINDS:
        raise ToolError(f"tipo deve ser um destes: {', '.join(board.KINDS)}")
    needle = busca.casefold()
    found_all = [e for e in entries if (not tipo or e["kind"] == tipo) and needle in f"{e['title']} {e['content']}".casefold()]
    if not found_all:
        return "Nada publicado sobre isso ainda."
    return board.shelf(found_all, MAX_ANSWER)


def _publicar(desk: Desk, tipo: str = "", titulo: str = "", conteudo: str = "", baseado_em: list[int] | None = None) -> str:
    title, content = board.one_line(titulo)[:board.MAX_ENTRY_TITLE], conteudo.strip()
    if tipo not in board.PUBLISH:
        raise ToolError(f"tipo deve ser um destes: {', '.join(board.PUBLISH)}")
    if not title or not content:
        raise ToolError("titulo e conteudo são obrigatórios")
    if len(content) > board.MAX_CONTENT:
        raise ToolError(f"conteudo passa de {board.MAX_CONTENT} caracteres: resuma ou divida")
    if desk.published >= MAX_PUBLISH:
        raise ToolError("limite de publicações desta tarefa")
    known = {e["number"] for e in store.entries(desk.project_id)}
    if missing := [n for n in baseado_em or [] if n not in known]:
        raise ToolError(f"baseado_em cita publicações que não existem: {missing}")
    number = store.publish(desk.project_id, tipo, desk.worker, desk.task, title, content, sorted(set(baseado_em or [])))
    desk.published += 1
    desk.notify(f"{desk.worker} publicou #{number} ({tipo}): {title}")
    return f"Publicado como #{number}."


def _ler(desk: Desk, nome: str = "") -> str:
    plan = store.load(desk.project_id)
    if plan is None:
        raise ToolError("o plano não existe mais")
    if not nome:
        return "\n".join(board.documents(plan))
    text = board.document(plan, nome)
    if text is None:
        raise ToolError(f"documento não encontrado. Existem: {', '.join(board.documents(plan))}")
    return text


def _bloquear(desk: Desk, precisa: str = "") -> str:
    needs = board.one_line(precisa)[:200]
    if not needs:
        raise ToolError("diga em precisa o que está faltando")
    desk.needs = needs
    return "Registrado: a pessoa vai ver o que falta. Termine agora, sem tentar de outro jeito."


def _abrir_programa(desk: Desk, nome: str = "") -> str:
    try:
        return f"{pc.open_program(nome)} aberto na tela do PC."
    except ValueError as err:
        raise ToolError(str(err)) from None


def _abrir_site(desk: Desk, endereco: str = "") -> str:
    try:
        return f"{pc.open_site(endereco)} aberto no navegador do PC."
    except ValueError as err:
        raise ToolError(str(err)) from None


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    properties: dict[str, Any]
    required: tuple[str, ...]
    run: Callable[..., str]
    pc: bool = False  # mexe no PC: só nos níveis com comandos

    @property
    def schema(self) -> dict[str, Any]:
        return {"type": "object", "title": self.name, "description": self.description,
                "properties": self.properties, "required": list(self.required)}


CATALOG = {t.name: t for t in (
    Tool("consultar_quadro",
         "Lê o quadro compartilhado: o que todos os agentes já publicaram. Sem filtros, traz tudo, das mais novas às mais antigas.",
         {"tipo": {"type": "string", "enum": list(board.KINDS), "description": "Só publicações deste tipo"},
          "busca": {"type": "string", "description": "Só publicações com este texto"},
          "numero": {"type": "integer", "description": "Lê uma publicação inteira pelo número"}},
         (), _consultar),
    Tool("publicar_no_quadro",
         "Publica uma descoberta no quadro, para os outros agentes usarem. Uma descoberta por publicação.",
         {"tipo": {"type": "string", "enum": list(board.PUBLISH),
                   "description": "; ".join(f"{k}: {v}" for k, v in board.PUBLISH.items())},
          "titulo": {"type": "string", "description": "A descoberta em uma linha"},
          "conteudo": {"type": "string", "description": "Os detalhes, com números e fontes"},
          "baseado_em": {"type": "array", "items": {"type": "integer"},
                         "description": "Números das publicações usadas para chegar aqui"}},
         ("tipo", "titulo", "conteudo"), _publicar),
    Tool("ler_documento",
         "Lê rule.md (regras), plan.md (plano), board.md (quadro inteiro) ou um arquivo de references/. Sem nome, lista os que existem.",
         {"nome": {"type": "string", "description": "Ex.: rule.md ou references/notas.md"}},
         (), _ler),
    Tool("bloquear_tarefa",
         "Declara que a tarefa não pode seguir sem algo que só a pessoa pode dar. A tarefa vai para Bloqueado, com o motivo.",
         {"precisa": {"type": "string", "description": "O que falta, em uma linha. Ex.: a senha do servidor de teste"}},
         ("precisa",), _bloquear),
    Tool("abrir_programa",
         "Abre um programa instalado no PC, pelo nome do Menu Iniciar, na tela da pessoa.",
         {"nome": {"type": "string", "description": "Ex.: Google Chrome"}},
         ("nome",), _abrir_programa, pc=True),
    Tool("abrir_site",
         "Abre um site no navegador padrão do PC, na tela da pessoa.",
         {"endereco": {"type": "string", "description": "Ex.: https://www.youtube.com/results?search_query=musica"}},
         ("endereco",), _abrir_site, pc=True),
)}
TYPES = {"string": str, "integer": int, "array": list}


def catalog(desk: Desk) -> list[Tool]:
    return [t for t in CATALOG.values() if not t.pc or desk.level in pc.LEVELS]


@dataclass(frozen=True)
class Offer:
    """Uma ferramenta como o modelo a vê, do quadro ou de um MCP."""

    name: str
    description: str
    schema: dict[str, Any]
    reads: bool
    outside: bool  # alcança algo fora do plano


def offers(desk: Desk) -> list[Offer]:
    own = [Offer(t.name, t.description, t.schema, t.name in ("consultar_quadro", "ler_documento"), t.pc) for t in catalog(desk)]
    more = desk.hub.tools.values() if desk.hub else ()
    return [*own, *(Offer(t.name, t.description, t.schema, t.reads, True) for t in more if t.name not in CATALOG)]


def call(desk: Desk, name: str, args: Any) -> tuple[str, bool]:
    """(texto, deu certo). Confere os argumentos: eles vêm do modelo."""
    tool = next((t for t in catalog(desk) if t.name == name), None)
    if tool is None and desk.hub and name in desk.hub.tools:
        return _call_hub(desk.hub, name, args)
    if tool is None:
        return f"Erro: ferramenta desconhecida: {name}", False
    values = {k: v for k, v in args.items() if v is not None} if isinstance(args, dict) else {}
    for key, value in values.items():
        spec = tool.properties.get(key)
        if spec is None:
            return f"Erro: argumento desconhecido: {key}", False
        if type(value) is not TYPES[spec["type"]] or (spec["type"] == "array" and any(type(v) is not int for v in value)):
            return f"Erro: {key} tem o tipo errado", False
    try:
        return tool.run(desk, **values), True
    except ToolError as err:
        return f"Erro: {err}", False


def _call_hub(hub: Hub, name: str, args: Any) -> tuple[str, bool]:
    values = {k: v for k, v in args.items() if v is not None} if isinstance(args, dict) else {}
    schema = hub.tools[name].schema
    known = schema.get("properties") if isinstance(schema.get("properties"), dict) else {}
    for key, value in values.items():
        wanted = TYPES.get(str((known.get(key) or {}).get("type"))) if isinstance(known.get(key), dict) else None
        if wanted and type(value) is not wanted:
            return f"Erro: {key} tem o tipo errado", False
        if key not in known and hub.tools[name].original == name:  # as do Paradgma não aceitam nada a mais
            return f"Erro: argumento desconhecido: {key}", False
    if missing := [k for k in schema.get("required") or [] if k not in values]:
        return f"Erro: falta {', '.join(map(str, missing))}", False
    return hub.call(name, values)


def langchain(desk: Desk) -> list[Any]:
    from langchain_core.tools import StructuredTool

    def bind(name: str) -> Callable[..., str]:
        return lambda **values: call(desk, name, values)[0]

    return [StructuredTool.from_function(bind(t.name), name=t.name, description=t.description, args_schema=t.schema)
            for t in offers(desk)]
