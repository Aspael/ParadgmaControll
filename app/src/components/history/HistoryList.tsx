"use client";

import { useEffect, useState } from "react";
import { getHistory } from "@/lib/api";
import { cleanAiText } from "@/lib/sanitize";
import type { TaskSummary } from "@/lib/types";
import { Badge, Section, Skeleton, cn } from "@/components/ui/primitives";

const STATUS: Record<TaskSummary["status"], { label: string; className: string }> = {
  running: { label: "em andamento", className: "text-accent" },
  completed: { label: "concluída", className: "text-ok border-ok/40" },
  failed: { label: "falhou", className: "text-critical border-critical/40" },
  cancelled: { label: "cancelada", className: "text-muted" },
};

const dateFormat = new Intl.DateTimeFormat("pt-BR", { dateStyle: "short", timeStyle: "short" });

export function HistoryList() {
  const [tasks, setTasks] = useState<TaskSummary[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    getHistory()
      .then(setTasks)
      .catch(() => setError("Falha ao carregar o histórico."));
  }, []);

  return (
    <Section title="Histórico de tarefas" icon="history">
      {error && <p className="text-sm text-critical">{error}</p>}
      {!tasks && !error && (
        <div className="space-y-2">
          {Array.from({ length: 3 }, (_, i) => (
            <Skeleton key={i} className="h-16" />
          ))}
        </div>
      )}
      {tasks?.length === 0 && <p className="py-4 text-center text-sm text-muted">Nenhuma tarefa ainda.</p>}
      {tasks && tasks.length > 0 && (
        <ul className="space-y-2">
          {tasks.map((t) => (
            <li key={t.id} className="rounded-xl bg-surface-2 p-3">
              <div className="flex items-start justify-between gap-2">
                <p className="text-sm font-medium">{t.request}</p>
                <Badge className={cn("shrink-0", STATUS[t.status].className)}>{STATUS[t.status].label}</Badge>
              </div>
              {t.result && <p className="mt-1 text-sm text-muted">{cleanAiText(t.result, 300)}</p>}
              <p className="mt-1.5 text-[11px] text-muted">{dateFormat.format(new Date(t.createdAt))}</p>
            </li>
          ))}
        </ul>
      )}
    </Section>
  );
}
