"""Avisos para os celulares: um só lugar decide o texto e para quem vai.

- app aberto: SSE em /api/notices/events (app/routers/notices.py);
- app fechado: Web Push (push_service), com os botões Aprovar e Negar;
- ntfy continua à parte, com um texto sem detalhes, porque o servidor dele lê a mensagem.
"""

from __future__ import annotations

import threading
import time
from collections import deque
from typing import Any

from app.services import access_service, push_service

TEXTS: dict[str, dict[str, tuple[str, str]]] = {
    "approval": {
        "pt": ("Aprovar a T{task}? · {plan}", "{title}"),
        "en": ("Approve T{task}? · {plan}", "{title}"),
        "es": ("¿Aprobar la T{task}? · {plan}", "{title}"),
    },
    "done": {"pt": ("{plan}", "Plano concluído."), "en": ("{plan}", "Plan completed."), "es": ("{plan}", "Plan completado.")},
    "time": {
        "pt": ("{plan}", "Parou: chegou o horário de terminar."), "en": ("{plan}", "Stopped: the end time was reached."),
        "es": ("{plan}", "Se detuvo: llegó la hora de terminar."),
    },
    "budget": {
        "pt": ("{plan}", "Parou: o orçamento acabou."), "en": ("{plan}", "Stopped: the budget ran out."),
        "es": ("{plan}", "Se detuvo: se acabó el presupuesto."),
    },
    "failed": {
        "pt": ("{plan}", "Parou com tarefas por fazer."), "en": ("{plan}", "Stopped with tasks left to do."),
        "es": ("{plan}", "Se detuvo con tareas por hacer."),
    },
    "paired": {
        "pt": ("Aparelho novo no Paradgma", "{device} foi pareado. Se não foi você, remova em Aparelhos, no painel do PC."),
        "en": ("New device on Paradgma", "{device} was paired. If it wasn't you, remove it under Devices, in the PC panel."),
        "es": ("Dispositivo nuevo en Paradgma", "{device} fue vinculado. Si no fuiste tú, quítalo en Dispositivos, en el panel del PC."),
    },
    "test": {
        "pt": ("Avisos ligados", "É assim que o Paradgma vai avisar você."), "en": ("Notifications are on", "This is how Paradgma will notify you."),
        "es": ("Avisos activados", "Así te avisará Paradgma."),
    },
}
# Botões da notificação e o que ela diz quando a resposta não chega ao PC.
LABELS = {
    "pt": {"approve": "Aprovar", "deny": "Negar", "failed": "A resposta não chegou ao PC. Ligue a VPN e tente de novo.",
           "answered": "Esta tarefa já não espera aprovação."},
    "en": {"approve": "Approve", "deny": "Deny", "failed": "The answer did not reach the PC. Turn on the VPN and try again.",
           "answered": "This task is no longer waiting for approval."},
    "es": {"approve": "Aprobar", "deny": "Rechazar", "failed": "La respuesta no llegó al PC. Activa la VPN e inténtalo de nuevo.",
           "answered": "Esta tarea ya no espera aprobación."},
}
PRIVATE = {"approval", "done", "time", "budget", "failed"}  # falam de um plano: só para aparelho liberado

_recent: deque[dict[str, Any]] = deque(maxlen=50)
_lock = threading.Lock()
# Continua subindo depois de reiniciar: o app não confunde um aviso novo com um que já mostrou.
last_id = int(time.time() * 1000)


def _allowed(notice: dict[str, Any], device_id: str) -> bool:
    return notice["skip"] != device_id and (notice["kind"] not in PRIVATE or access_service.granted_until(device_id) is not None)


def render(notice: dict[str, Any], language: str) -> dict[str, Any]:
    language = language if language in LABELS else "pt"
    title, body = TEXTS[notice["kind"]][language]
    values = {k: str(v)[:200] for k, v in notice["values"].items()}
    plan, task = notice["plan"], notice["values"].get("task")
    return {"id": notice["id"], "kind": notice["kind"], "title": title.format(**values), "body": body.format(**values),
            "plan": plan, "task": task, "url": f"/?session={plan}" if plan else "/",
            "tag": f"{plan}-{task}" if task else plan or notice["kind"], "labels": LABELS[language]}


def publish(kind: str, plan_id: str | None = None, skip: str | None = None, **values: Any) -> None:
    """Não espera nem falha: quem avisa não pode parar por causa do aviso. skip: aparelho que não precisa saber."""
    global last_id
    with _lock:
        last_id += 1
        notice = {"id": last_id, "kind": kind, "plan": plan_id, "skip": skip, "values": values}
        _recent.append(notice)
    threading.Thread(target=_push, args=(notice,), name="avisos", daemon=True).start()


def after(notice_id: int, device_id: str, language: str) -> list[dict[str, Any]]:
    with _lock:
        fresh = [n for n in _recent if n["id"] > notice_id]
    return [render(n, language) for n in fresh if _allowed(n, device_id)]


def _push(notice: dict[str, Any]) -> None:
    try:
        for subscription in push_service.subscriptions():
            if _allowed(notice, subscription["device_id"]):
                try:
                    push_service.deliver(subscription, render(notice, subscription["language"]))
                except push_service.PushError as err:
                    print(f"[avisos] {err}", flush=True)
    except Exception as err:  # noqa: BLE001 - um aviso que falha não derruba nada
        print(f"[avisos] {type(err).__name__}", flush=True)


def test(device_id: str) -> None:
    """Envia agora só para este aparelho. Levanta PushError com o motivo."""
    mine = push_service.subscriptions(device_id)
    if not mine:
        raise push_service.PushError("Os avisos estão desligados neste aparelho.")
    notice = {"id": int(time.time() * 1000), "kind": "test", "plan": None, "values": {}}
    for subscription in mine:
        push_service.deliver(subscription, render(notice, subscription["language"]))
