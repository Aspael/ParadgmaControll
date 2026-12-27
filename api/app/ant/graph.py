"""O grafo do modo Ant.

    sincronizar_board ──► executar_agente (create_agent) ──┐
          ▲          └──► executar_cli    (programa)   ────┤
          └────────────────────────────────────────────────┘

É o controle do quadro (blackboard): escolhe a próxima tarefa que já pode andar, entrega
o quadro ao worker e publica o que ele deixou. Os workers nunca falam entre si.

O state só espelha: leva o número da tarefa e o prompt `despachar`. Quem está com a
tarefa, qual executor, o resultado e o que falta são lidos do SQLite em cada nó.
Por isso não há checkpointer: depois de uma queda, o banco diz de onde continuar.
"""

from __future__ import annotations

from typing import Any, TypedDict

from app.ant import adapters, board, store


class Mirror(TypedDict, total=False):
    projeto: str
    tarefa: int | None
    despachar: str


def build(session: Any) -> Any:
    """session: ver service.Session (stop, wait, new_job, over_budget, hub, cache)."""
    from langgraph.graph import END, START, StateGraph

    def sincronizar_board(state: Mirror) -> Mirror:
        project_id = state["projeto"]
        plan = board.sync(project_id)
        while not session.stop.is_set() and not session.over_budget(plan):
            task = board.next_task(plan)
            if task is None:
                if board.round_over(plan) and not board.finished(plan):
                    session.cache.clear()  # rodada nova, conversa nova
                    store.next_round(project_id)
                    board.write(project_id)
                    plan = board.sync(project_id)
                    continue
                if not any(t["status"] == "approval" for t in plan["tasks"]):
                    break
                session.wait()  # o que falta depende da pessoa: espera a resposta ou o Parar
                plan = board.sync(project_id)
                continue
            if task["approval"] == "needed":  # pede e segue com outra tarefa enquanto espera
                store.ask_approval(project_id, task["number"], task["title"])
                plan = board.sync(project_id)
                continue
            worker = next(w for w in plan["workers"] if w["name"] == task["worker"])
            text = f"T{task['number']} → {worker['name']} ({adapters.NAMES[worker['executor']]})"
            if store.claim(project_id, task["number"], worker, plan["session"], text) is not None:
                board.write(project_id)
                return {"tarefa": task["number"], "despachar": board.dispatch(plan, task, session.hub(plan, worker).names())}
            fresh = store.load(project_id)  # outro laço pegou: olha o banco de novo
            if fresh is None or fresh["tasks"] == plan["tasks"]:
                break
            plan = fresh
        return {"tarefa": None, "despachar": ""}

    def rota(state: Mirror) -> str:
        claim = store.open_run(state["projeto"]) if state.get("tarefa") else None
        if claim is None or claim["number"] != state["tarefa"]:
            return END
        return "executar_cli" if claim["executor"] in adapters.CLIS else "executar_agente"

    def executar(state: Mirror) -> Mirror:
        project_id = state["projeto"]
        claim, plan = store.open_run(project_id), store.load(project_id)
        assert claim is not None and plan is not None
        worker = next(w for w in plan["workers"] if w["name"] == claim["worker"])
        job = session.new_job(plan, worker, claim)
        try:
            outcome, text = "done", adapters.run(job, state["despachar"])
        except adapters.Stopped as err:
            outcome, text = "stopped", str(err)
        except adapters.RunError as err:
            outcome, text = "failed", str(err)
        finally:
            job.desk.hub.close()
        reason = text if outcome == "failed" else ""
        if job.desk.needs and outcome in ("done", "failed"):
            outcome, reason = "blocked", f"precisa: {job.desk.needs}"
        store.finish(claim, outcome, text, job.input_tokens, job.output_tokens, job.cost, reason)
        if outcome == "done":
            number = claim["number"]
            if not job.desk.published:  # modelo sem ferramentas: vale o que ele escreveu
                for kind, found in board.discoveries_in(text):
                    store.publish(project_id, kind, worker["name"], number, found[:board.MAX_ENTRY_TITLE], found, [])
            store.publish(project_id, "resultado", worker["name"], number, f"Resultado da T{number}{f' (rodada {plan["round"]})' if plan['round'] > 1 else ''}", text[:board.MAX_CONTENT], [])
        return {}

    graph = StateGraph(Mirror)
    graph.add_node("sincronizar_board", sincronizar_board)
    graph.add_node("executar_agente", executar)
    graph.add_node("executar_cli", executar)
    graph.add_edge(START, "sincronizar_board")
    graph.add_conditional_edges("sincronizar_board", rota, ["executar_agente", "executar_cli", END])
    graph.add_edge("executar_agente", "sincronizar_board")
    graph.add_edge("executar_cli", "sincronizar_board")
    return graph.compile()
