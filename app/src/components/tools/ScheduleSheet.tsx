"use client";

import { useState, type FormEvent } from "react";
import { cancelShutdownSchedule, scheduleShutdown } from "@/lib/api";
import type { ShutdownSchedule } from "@/lib/types";
import { ConfirmSheet, Sheet } from "@/components/ui/Sheet";
import { Message, Button } from "@/components/ui/primitives";
import { locale, tr } from "@/lib/i18n";

/** "sexta-feira, 26 de dezembro de 2026 às 22:30" */
export function formatSchedule(at: string | Date): string {
  return new Date(at).toLocaleString(locale(), { dateStyle: "full", timeStyle: "short" });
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
    <Sheet open={open} onClose={onClose} title={tr("Agendar desligamento")} icon="clock">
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
      setError(e instanceof Error ? e.message : tr("Não foi possível falar com o PC."));
    } finally {
      setBusy(false);
      setConfirming(false);
    }
  }

  function submit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    if (chosen.getTime() - Date.now() < 120_000) return setError(tr("Escolha um horário pelo menos 2 minutos à frente."));
    setConfirming(true);
  }

  const field =
    "mt-1 min-h-12 w-full min-w-0 rounded-xl border border-border bg-surface px-3 text-base text-text outline-none focus:border-accent";

  return (
    <div className="space-y-4 pb-2">
      {current.at && (
        <div className="rounded-xl border border-border bg-surface-2 p-3">
          <p className="text-xs text-muted">{current.warning ? tr("Desligando agora") : tr("Agendado para")}</p>
          <p className="text-lg font-bold">{formatSchedule(current.at)}</p>
          <Button icon="x" variant="outline" className="mt-3 w-full" disabled={busy} onClick={() => act(cancelShutdownSchedule)}>
            {tr("Cancelar agendamento")}
          </Button>
        </div>
      )}

      <form onSubmit={submit} className="space-y-4">
        <div className="grid grid-cols-2 gap-3">
          <label className="text-sm font-medium">
            {tr("Dia")}
            <input type="date" required min={today} value={date} onChange={(e) => setDate(e.target.value)} className={field} />
          </label>
          <label className="text-sm font-medium">
            {tr("Hora")}
            <input type="time" required value={time} onChange={(e) => setTime(e.target.value)} className={field} />
          </label>
        </div>
        <Button type="submit" icon="clock" className="w-full" disabled={busy || !valid}>
          {current.at ? tr("Trocar horário") : tr("Agendar desligamento")}
        </Button>
      </form>

      {error && (
        <Message tone="error">{error}</Message>
      )}
      <p className="text-xs leading-relaxed text-muted">
        {tr("O PC avisa 60 segundos antes. O Paradgma precisa estar aberto e o PC acordado na hora marcada; se não estiver, o desligamento é ignorado.")}
      </p>

      <ConfirmSheet
        open={confirming}
        title={tr("Agendar o desligamento?")}
        danger
        busy={busy}
        confirmLabel={tr("Sim, agendar")}
        onCancel={() => setConfirming(false)}
        onConfirm={() => act(() => scheduleShutdown(chosen))}
        message={
          <>
            {tr("O PC será desligado em ")}<span className="font-medium text-text">{valid && formatSchedule(chosen)}</span>{tr(". Salve o que estiver aberto: ")}<span className="font-medium text-critical">{tr("o acesso remoto será encerrado")}</span>{tr(" e o PC só volta quando alguém ligá-lo.")}
          </>
        }
      />
    </div>
  );
}
