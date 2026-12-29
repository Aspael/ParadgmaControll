"use client";

import { useEffect, useState } from "react";
import { getHistory } from "@/lib/api";
import { cleanAiText } from "@/lib/sanitize";
import type { TaskSummary } from "@/lib/types";
import { useChat } from "@/components/chat/ChatProvider";
import { Icon, type IconName } from "@/components/ui/Icon";
import { Button, Empty, Message, PageTitle, Skeleton, Spinner, cn } from "@/components/ui/primitives";
import { locale, tr } from "@/lib/i18n";
import { useLanguage } from "@/lib/useLanguage";

const STATUS: Record<TaskSummary["status"], { label: string; className: string; icon: IconName | null }> = {
  running: { get label() { return tr("Em andamento"); }, className: "text-accent", icon: null },
  completed: { get label() { return tr("Concluída"); }, className: "text-ok", icon: "check" },
  failed: { get label() { return tr("Falhou"); }, className: "text-critical", icon: "alert" },
  cancelled: { get label() { return tr("Cancelada"); }, className: "text-muted", icon: "x" },
};

const formatDate = (iso: string) => new Date(iso).toLocaleString(locale(), { dateStyle: "short", timeStyle: "short" });

export function HistoryList() {
  useLanguage();
  const chat = useChat();
  const [tasks, setTasks] = useState<TaskSummary[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    getHistory()
      .then(setTasks)
      .catch(() => setError(tr("Falha ao carregar o histórico.")));
  }, []);

  return (
    <div className="mx-auto max-w-2xl space-y-5">
      <PageTitle title={tr("Histórico")} detail={tr("O que você pediu ao PC e o que aconteceu")} />
      {error && <Message tone="error">{error}</Message>}
      {!tasks && !error && <Skeleton className="h-64" />}
      {tasks?.length === 0 && (
        <Empty
          icon="history"
          action={
            <Button icon="chat" onClick={chat.open}>
              {tr("Fazer um pedido")}
            </Button>
          }
        >
          {tr("Nenhuma tarefa ainda. Os pedidos feitos na conversa aparecem aqui.")}
        </Empty>
      )}
      {tasks && tasks.length > 0 && (
        <ul className="divide-y divide-border rounded-2xl border border-border bg-surface">
          {tasks.map((t) => {
            const s = STATUS[t.status];
            return (
              <li key={t.id} className="p-4">
                <p className="text-base font-semibold break-words">{t.request}</p>
                {t.result && <p className="mt-1 text-sm leading-relaxed break-words text-muted">{cleanAiText(t.result, 300)}</p>}
                <p className="mt-2 flex items-center gap-1.5 text-xs text-muted">
                  <span className={cn("flex items-center gap-1 font-semibold", s.className)}>
                    {s.icon ? <Icon name={s.icon} className="size-3.5" /> : <Spinner className="size-3" />}
                    {s.label}
                  </span>
                  <span>{tr("em {0}", formatDate(t.createdAt))}</span>
                </p>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
