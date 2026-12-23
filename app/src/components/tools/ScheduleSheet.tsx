"use client";

import { useState, type FormEvent } from "react";
import { cancelShutdownSchedule, scheduleShutdown } from "@/lib/api";
import type { ShutdownSchedule } from "@/lib/types";
import { ConfirmSheet, Sheet } from "@/components/ui/Sheet";

/** "sexta-feira, 26 de dezembro de 2026 às 22:30" */
export function formatSchedule(at: string | Date): string {
  return new Date(at).toLocaleString("pt-BR", { dateStyle: "full", timeStyle: "short" });
}

const pad = (n: number) => String(n).padStart(2, "0");
const dateValue = (d: Date) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;

/** Agendar o desligamento do PC para um dia e hora exatos (um por vez). */
export function ScheduleSheet({
  open,
  current,
  onClose,
  onChange,
}: {
  open: boolean;
  current: ShutdownSchedule;
  onClose: () => void;
  onChange: (schedule: ShutdownSchedule) => void;
}) {
  return (
    <Sheet open={open} onClose={onClose} title="Agendar desligamento">
      {open && <ScheduleForm current={current} onChange={onChange} />}
    </Sheet>
  );
}

function ScheduleForm({ current, onChange }: { current: ShutdownSchedule; onChange: (s: ShutdownSchedule) => void }) {
  // Sugestão inicial: daqui a uma hora.
  const [initial] = useState(() => new Date(Date.now() + 3600_000));
  const [today] = useState(() => dateValue(new Date()));
  const [date, setDate] = useState(dateValue(initial));
  const [time, setTime] = useState(`${pad(initial.getHours())}:${pad(initial.getMinutes())}`);
  const [confirming, setConfirming] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Sem fuso no texto: o navegador entende como horário deste aparelho.
  const chosen = new Date(`${date}T${time}`);
  const valid = !Number.isNaN(chosen.getTime());

  async function act(action: () => Promise<ShutdownSchedule>) {
    setBusy(true);
    setError(null);
    try {
      onChange(await action());
    } catch (e) {
      setError(e instanceof Error ? e.message : "Não foi possível falar com o PC.");
    } finally {
      setBusy(false);
      setConfirming(false);
    }
  }

  function submit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    if (chosen.getTime() - Date.now() < 120_000) return setError("Escolha um horário pelo menos 2 minutos à frente.");
    setConfirming(true);
  }

  const field =
    "mt-1 min-h-12 w-full min-w-0 rounded-xl border border-border bg-surface px-3 text-base text-text outline-none focus:border-accent";

  return (
    <div className="space-y-4 pb-2">
      {current.at && (
        <div className="rounded-xl border border-critical/40 bg-critical/10 p-3">
          <p className="text-xs text-muted">{current.warning ? "Desligando agora" : "Agendado para"}</p>
          <p className="text-sm font-semibold">{formatSchedule(current.at)}</p>
          <button
            type="button"
            disabled={busy}
            onClick={() => act(cancelShutdownSchedule)}
            className="mt-3 min-h-10 w-full rounded-lg bg-surface text-sm font-semibold text-critical shadow-sm disabled:opacity-60"
          >
            Cancelar agendamento
          </button>
        </div>
      )}

      <form onSubmit={submit} className="space-y-4">
        <div className="grid grid-cols-2 gap-3">
          <label className="text-xs font-medium text-muted">
            Dia
            <input type="date" required min={today} value={date} onChange={(e) => setDate(e.target.value)} className={field} />
          </label>
          <label className="text-xs font-medium text-muted">
            Hora
            <input type="time" required value={time} onChange={(e) => setTime(e.target.value)} className={field} />
          </label>
        </div>
        <button
          type="submit"
          disabled={busy || !valid}
          className="min-h-11 w-full rounded-xl bg-critical text-sm font-semibold text-white hover:brightness-110 disabled:opacity-50"
        >
          {current.at ? "Trocar horário" : "Agendar desligamento"}
        </button>
      </form>

      {error && (
        <p role="alert" className="rounded-xl bg-critical/10 px-3 py-2 text-sm text-critical">
          {error}
        </p>
      )}
      <p className="text-xs leading-relaxed text-muted">
        O PC avisa 60 segundos antes. O Paradgma precisa estar aberto e o PC acordado na hora marcada; se não estiver, o
        desligamento é ignorado.
      </p>

      <ConfirmSheet
        open={confirming}
        title="Agendar o desligamento?"
        danger
        busy={busy}
        confirmLabel="Sim, agendar"
        onCancel={() => setConfirming(false)}
        onConfirm={() => act(() => scheduleShutdown(chosen))}
        message={
          <>
            O PC será desligado em <span className="font-medium text-text">{valid && formatSchedule(chosen)}</span>. Salve o
            que estiver aberto: <span className="font-medium text-critical">o acesso remoto será encerrado</span> e o PC só
            volta quando alguém ligá-lo.
          </>
        }
      />
    </div>
  );
}
