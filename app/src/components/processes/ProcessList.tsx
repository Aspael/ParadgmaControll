"use client";

import { useEffect, useState } from "react";
import { getProcesses, stopProcess } from "@/lib/api";
import { cleanText } from "@/lib/sanitize";
import type { ProcessInfo } from "@/lib/types";
import { Icon } from "@/components/ui/Icon";
import { ConfirmSheet } from "@/components/ui/Sheet";
import { LEVEL_TEXT, Meter, Skeleton, cn } from "@/components/ui/primitives";

function level(cpu: number) {
  return cpu > 50 ? "critical" : cpu > 20 ? "warning" : "ok";
}

/** Processos por uso de CPU, com opção de parar (sempre com pop-up de confirmação). */
export function ProcessList() {
  const [processes, setProcesses] = useState<ProcessInfo[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [toStop, setToStop] = useState<ProcessInfo | null>(null);
  const [stopping, setStopping] = useState(false);
  const [notice, setNotice] = useState<{ text: string; ok: boolean } | null>(null);

  useEffect(() => {
    getProcesses()
      .then((list) => setProcesses([...list].sort((a, b) => b.cpuPercent - a.cpuPercent)))
      .catch(() => setError("Falha ao carregar os processos."));
  }, []);

  async function confirmStop() {
    if (!toStop) return;
    const target = toStop;
    setStopping(true);
    try {
      await stopProcess(target.pid);
      setProcesses((list) => list?.filter((p) => p.pid !== target.pid) ?? null);
      setNotice({ text: `${cleanText(target.name, 60)} foi parado.`, ok: true });
    } catch (err) {
      setNotice({ text: err instanceof Error ? err.message : "Não foi possível parar.", ok: false });
    } finally {
      setStopping(false);
      setToStop(null);
    }
  }

  if (error) return <p className="text-sm text-critical">{error}</p>;

  if (!processes) {
    return (
      <div className="space-y-2">
        {Array.from({ length: 5 }, (_, i) => (
          <Skeleton key={i} className="h-16" />
        ))}
      </div>
    );
  }

  return (
    <>
      {notice && (
        <p
          className={cn(
            "mb-3 rounded-xl px-3 py-2 text-sm",
            notice.ok ? "bg-ok/10 text-ok" : "bg-critical/10 text-critical",
          )}
          role="status"
        >
          {notice.text}
        </p>
      )}

      <ul className="space-y-2">
        {processes.map((p) => {
          const lv = level(p.cpuPercent);
          const name = cleanText(p.name, 60);
          return (
            <li key={p.pid} className="flex items-center gap-3 rounded-xl bg-surface-2 p-3">
              <span className="grid size-10 shrink-0 place-items-center rounded-xl bg-surface text-accent">
                <Icon name="cpu" className="size-5" />
              </span>
              <div className="min-w-0 flex-1">
                <div className="mb-1.5 flex items-baseline justify-between gap-2">
                  <span className="truncate font-mono text-sm">{name}</span>
                  <span className={cn("text-sm font-semibold tabular-nums", lv !== "ok" && LEVEL_TEXT[lv])}>
                    {p.cpuPercent.toFixed(1)}%
                  </span>
                </div>
                <Meter value={p.cpuPercent} level={lv} />
                <p className="mt-1 text-[11px] text-muted">
                  PID {p.pid} · {p.memoryMb.toLocaleString("pt-BR")} MB
                </p>
              </div>
              {p.protected ? (
                <span className="flex w-16 shrink-0 flex-col items-center gap-0.5 text-[10px] text-muted" title="Processo do sistema: não pode ser parado">
                  <Icon name="shield" className="size-4" />
                  protegido
                </span>
              ) : (
                <button
                  type="button"
                  onClick={() => setToStop(p)}
                  className="flex w-16 shrink-0 flex-col items-center gap-0.5 rounded-lg py-1 text-[11px] font-medium text-critical transition hover:bg-critical/10"
                >
                  <Icon name="stop" className="size-4" />
                  Parar
                </button>
              )}
            </li>
          );
        })}
      </ul>

      <ConfirmSheet
        open={toStop !== null}
        title="Deseja realmente parar?"
        danger
        busy={stopping}
        confirmLabel="Sim, parar"
        cancelLabel="Não"
        onCancel={() => setToStop(null)}
        onConfirm={confirmStop}
        message={
          toStop && (
            <>
              O processo <span className="font-mono font-medium text-text">{cleanText(toStop.name, 60)}</span> (PID{" "}
              {toStop.pid}) será encerrado. Trabalho não salvo nele pode ser perdido.
            </>
          )
        }
      />
    </>
  );
}
