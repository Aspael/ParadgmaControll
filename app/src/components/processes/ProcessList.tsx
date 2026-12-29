"use client";

import { useEffect, useState } from "react";
import { getProcesses, stopProcess } from "@/lib/api";
import { cleanText } from "@/lib/sanitize";
import type { ProcessInfo } from "@/lib/types";
import { Icon } from "@/components/ui/Icon";
import { ConfirmSheet } from "@/components/ui/Sheet";
import { LevelTag, Message, Meter, Skeleton } from "@/components/ui/primitives";
import { locale, tr } from "@/lib/i18n";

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
      .catch(() => setError(tr("Falha ao carregar os processos.")));
  }, []);

  async function confirmStop() {
    if (!toStop) return;
    const target = toStop;
    setStopping(true);
    try {
      await stopProcess(target.pid);
      setProcesses((list) => list?.filter((p) => p.pid !== target.pid) ?? null);
      setNotice({ text: tr("{0} foi parado.", cleanText(target.name, 60)), ok: true });
    } catch (err) {
      setNotice({ text: err instanceof Error ? err.message : tr("Não foi possível parar."), ok: false });
    } finally {
      setStopping(false);
      setToStop(null);
    }
  }

  if (error) return <Message tone="error">{error}</Message>;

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
        <Message tone={notice.ok ? "ok" : "error"} className="mb-3">
          {notice.text}
        </Message>
      )}

      <ul className="divide-y divide-border">
        {processes.map((p) => {
          const lv = level(p.cpuPercent);
          const name = cleanText(p.name, 60);
          return (
            <li key={p.pid} className="flex items-center gap-3 py-3">
              <div className="min-w-0 flex-1">
                <div className="mb-1.5 flex items-baseline justify-between gap-2">
                  <span className="truncate text-sm font-medium">{name}</span>
                  <span className="flex shrink-0 items-center gap-2">
                    <LevelTag level={lv} />
                    <b className="text-sm tabular-nums">{p.cpuPercent.toLocaleString(locale(), { minimumFractionDigits: 1, maximumFractionDigits: 1 })}%</b>
                  </span>
                </div>
                <Meter value={p.cpuPercent} level={lv} label={tr("CPU de {0}", name)} />
                <p className="mt-1 text-xs text-muted">
                  PID {p.pid} · {p.memoryMb.toLocaleString(locale())} MB
                </p>
              </div>
              {p.protected ? (
                <span className="flex w-16 shrink-0 flex-col items-center gap-0.5 text-xs text-muted" title={tr("Processo do sistema: não pode ser parado")}>
                  <Icon name="shield" className="size-4" />
                  {tr("protegido")}
                </span>
              ) : (
                <button
                  type="button"
                  onClick={() => setToStop(p)}
                  className="flex min-h-11 w-16 shrink-0 flex-col items-center justify-center gap-0.5 rounded-xl border border-border text-xs font-semibold text-accent transition-colors hover:border-accent"
                >
                  <Icon name="stop" className="size-4" />
                  {tr("Parar")}
                </button>
              )}
            </li>
          );
        })}
      </ul>

      <ConfirmSheet
        open={toStop !== null}
        title={tr("Deseja realmente parar?")}
        danger
        busy={stopping}
        confirmLabel={tr("Sim, parar")}
        cancelLabel={tr("Não")}
        onCancel={() => setToStop(null)}
        onConfirm={confirmStop}
        message={
          toStop && (
            <>
              {tr("O processo ")}<span className="font-mono font-medium text-text">{cleanText(toStop.name, 60)}</span>{tr(" (PID {0}) será encerrado. Trabalho não salvo nele pode ser perdido.", toStop.pid)}
            </>
          )
        }
      />
    </>
  );
}
