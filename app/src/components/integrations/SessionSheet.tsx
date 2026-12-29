"use client";

import { useEffect, useState } from "react";
import { decideApproval, endLabel, getSessionPanel, getSessionRuns, usd, watchSession } from "@/lib/ant";
import type { AntEvent, AntRun, SessionColumn, SessionPanel, SessionTask } from "@/lib/types";
import { Icon } from "@/components/ui/Icon";
import { Sheet } from "@/components/ui/Sheet";
import { Badge, Button, Meter, Skeleton, Spinner, Tabs, cn } from "@/components/ui/primitives";
import { STATUS } from "./AntTab";
import { ErrorText } from "./antUi";
import { locale, tr } from "@/lib/i18n";

export const COLUMNS: { id: SessionColumn; label: string; dot: string }[] = [
  { id: "livre", get label() { return tr("Livre"); }, dot: "bg-muted" },
  { id: "executando", get label() { return tr("Em execução"); }, dot: "bg-accent" },
  { id: "aprovacao", get label() { return tr("Aguardando aprovação"); }, dot: "bg-warning" },
  { id: "bloqueado", get label() { return tr("Bloqueado"); }, dot: "bg-critical" },
  { id: "feito", get label() { return tr("Feito"); }, dot: "bg-ok" },
];
const TABS = [
  { id: "kanban", label: "Kanban", icon: "board" },
  { id: "agentes", get label() { return tr("Agentes"); }, icon: "users" },
  { id: "eventos", get label() { return tr("Eventos"); }, icon: "history" },
  { id: "runs", get label() { return tr("Runs"); }, icon: "play" },
] as const;
const RUN: Record<AntRun["status"], { label: string; className: string }> = {
  running: { get label() { return tr("em execução"); }, className: "text-accent" },
  done: { get label() { return tr("feito"); }, className: "text-ok" },
  failed: { get label() { return tr("falhou"); }, className: "text-critical" },
  blocked: { get label() { return tr("bloqueado"); }, className: "text-critical" },
  stopped: { get label() { return tr("interrompido"); }, className: "text-muted" },
  abandoned: { get label() { return tr("abandonado"); }, className: "text-muted" },
};
const REFRESH = 700; // junta uma rajada de eventos numa consulta só
const MAX_EVENTS = 300;

const money = (value: number | null) => (value === null ? tr("sem preço") : usd(value));
const time = (iso: string) => new Date(iso).toLocaleTimeString(locale());
const message = (e: unknown) => (e instanceof Error && !(e instanceof TypeError) ? e.message : tr("Não foi possível falar com o PC."));

/** Painel ao vivo de uma sessão do modo Ant. id null = fechado. */
export function SessionSheet({ id, onClose }: { id: string | null; onClose: () => void }) {
  return (
    <Sheet open={id !== null} onClose={onClose} title={tr("Painel da sessão")} icon="chart">
      {id && <Panel key={id} id={id} />}
    </Sheet>
  );
}

/** O resumo, as execuções e os eventos de um plano, ao vivo. */
export function useSession(id: string) {
  const [panel, setPanel] = useState<SessionPanel | null>(null);
  const [runs, setRuns] = useState<AntRun[] | null>(null);
  const [events, setEvents] = useState<AntEvent[]>([]);
  const [live, setLive] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // O evento só avisa que mudou: os números vêm sempre somados do banco.
  useEffect(() => {
    let alive = true;
    let timer: ReturnType<typeof setTimeout> | undefined;
    let loading = false;
    let again = false;
    // Uma consulta por vez: uma resposta atrasada não passa por cima de outra mais nova.
    const load = async () => {
      timer = undefined;
      if (loading) {
        again = true;
        return;
      }
      loading = true;
      try {
        const [p, r] = await Promise.all([getSessionPanel(id), getSessionRuns(id)]);
        if (!alive) return;
        setPanel(p);
        setRuns(r);
        setError(null);
      } catch (e) {
        if (alive) setError(message(e));
      } finally {
        loading = false;
        if (again && alive) {
          again = false;
          timer ??= setTimeout(load, REFRESH);
        }
      }
    };
    void load();
    const stop = watchSession(
      id,
      (event) => setEvents((all) => [event, ...all].slice(0, MAX_EVENTS)),
      () => {
        timer ??= setTimeout(load, REFRESH);
      },
      setLive,
    );
    return () => {
      alive = false;
      clearTimeout(timer);
      stop();
    };
  }, [id]);

  return { panel, runs, events, live, error };
}

function Panel({ id }: { id: string }) {
  const { panel, runs, events, live, error } = useSession(id);
  const [tab, setTab] = useState<(typeof TABS)[number]["id"]>("kanban");

  if (!panel) return error ? <ErrorText>{error}</ErrorText> : <Skeleton className="h-64" />;

  const { progress, cost } = panel;
  const waiting = panel.tasks.filter((t) => t.column === "aprovacao");
  return (
    <div className="space-y-4">
      <section className="space-y-2" aria-label={tr("Resumo")}>
        <div className="flex items-center justify-between gap-3">
          <h3 className="min-w-0 truncate text-xl font-bold tracking-tight">{panel.name}</h3>
          <Badge className={cn("shrink-0", STATUS[panel.status].className)}>{STATUS[panel.status].label}</Badge>
        </div>
        {(panel.repeat > 1 || panel.endsAt) && (
          <p className="flex items-center gap-1.5 text-sm">
            <Icon name="clock" className="size-4 shrink-0 text-accent" />
            {[panel.repeat > 1 && tr("Rodada {0} de {1}", panel.round, panel.repeat), panel.endsAt && (panel.status === "running" ? tr("Para {0}", endLabel(panel.endsAt)) : tr("Terminar até {0}", panel.endTime))].filter(Boolean).join(" · ")}
          </p>
        )}
        <Meter value={progress.percent} label={panel.repeat > 1 ? tr("Progresso da rodada") : tr("Progresso")} />
        <dl className="grid grid-cols-3 gap-2 text-xs">
          <Fact label={tr("Progresso")} value={tr("{0} de {1}", progress.done, progress.total)} />
          <Fact label={tr("Em execução")} value={String(panel.columns.executando)} />
          <Fact label={cost.budgetUsd === null ? tr("Custo da sessão") : tr("Custo, de {0}", usd(cost.budgetUsd))} value={usd(cost.sessionUsd)} />
        </dl>
        {cost.unpriced && <p className="text-xs text-warning">{tr("Parte da sessão usou um modelo sem preço conhecido, que não entra no custo.")}</p>}
        <p className="flex items-center gap-1.5 text-xs text-muted" role="status">
          <span className={cn("size-1.5 rounded-full", live ? "bg-ok" : "bg-warning")} aria-hidden />
          {live ? tr("Ao vivo") : tr("Reconectando")}
        </p>
      </section>

      {waiting.map((t) => (
        <Approval key={t.number} id={id} task={t} />
      ))}
      {error && <ErrorText>{error}</ErrorText>}

      <Tabs label={tr("Partes do painel")} tabs={TABS} value={tab} onChange={setTab} />

      <div role="tabpanel" aria-label={TABS.find((t) => t.id === tab)?.label}>
        {tab === "kanban" && <Kanban tasks={panel.tasks} />}
        {tab === "agentes" && <Agents panel={panel} />}
        {tab === "eventos" && <Events events={events} />}
        {tab === "runs" && <Runs runs={runs ?? []} />}
      </div>
    </div>
  );
}

function Fact({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-xl bg-surface-2 p-2.5">
      <dt className="text-muted">{label}</dt>
      <dd className="mt-0.5 text-base font-bold tabular-nums">{value}</dd>
    </div>
  );
}

/** Recusar ou Aprovar uma tarefa que espera a pessoa. */
export function Decide({ plan, task, onDone }: { plan: string; task: number; onDone?: () => void }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function decide(approved: boolean) {
    setBusy(true);
    setError(null);
    try {
      await decideApproval(plan, task, approved); // o cartão some quando o painel atualizar
      onDone?.();
    } catch (e) {
      setError(message(e));
      setBusy(false);
    }
  }

  return (
    <div className="space-y-2">
      {error && <ErrorText>{error}</ErrorText>}
      <div className="grid grid-cols-2 gap-2">
        <Button variant="outline" disabled={busy} onClick={() => decide(false)}>
          {tr("Recusar")}
        </Button>
        <Button disabled={busy} onClick={() => decide(true)}>
          {busy ? <Spinner /> : tr("Aprovar")}
        </Button>
      </div>
    </div>
  );
}

function Approval({ id, task }: { id: string; task: SessionTask }) {
  return (
    <section className="space-y-3 rounded-xl border border-warning/50 bg-warning/10 p-3" aria-label={tr("Aprovação da T{0}", task.number)}>
      <p className="flex items-start gap-2 text-sm break-words">
        <Icon name="alert" className="mt-0.5 size-4 shrink-0 text-warning" />
        <span>
        <b>{tr("T{0} espera a sua aprovação.", task.number)}</b> {task.title}
        </span>
      </p>
      <Decide plan={id} task={task.number} />
    </section>
  );
}

function Kanban({ tasks }: { tasks: SessionTask[] }) {
  return (
    <div className="-mx-5 flex snap-x gap-3 overflow-x-auto px-5 pb-2">
      {COLUMNS.map((c) => {
        const mine = tasks.filter((t) => t.column === c.id);
        return (
          <section key={c.id} aria-label={c.label} className="w-44 shrink-0 snap-start scroll-ml-5 space-y-2">
            <h4 className="flex items-center gap-1.5 text-xs font-semibold">
              <span className={cn("size-2 shrink-0 rounded-full", c.dot)} aria-hidden />
              <span className="truncate">{c.label}</span>
              <span className="font-normal text-muted tabular-nums">{mine.length}</span>
            </h4>
            {mine.length === 0 && <p className="rounded-xl border border-dashed border-border p-3 text-xs text-muted">{tr("Nenhuma")}</p>}
            {mine.map((t) => (
              <article key={t.number} className="space-y-1.5 rounded-xl border border-border bg-surface p-2.5 text-xs">
                <p className="line-clamp-3 text-sm font-medium break-words">{t.title}</p>
                <p className="text-muted">
                  T{t.number} · {t.worker}
                </p>
                {t.reason && <p className="flex gap-1 break-words text-critical"><Icon name="alert" className="mt-0.5 size-3.5 shrink-0" /><span className="min-w-0">{t.reason}</span></p>}
                {t.attempts > 0 && (
                  <p className="flex flex-wrap items-center gap-1.5">
                    <Badge className={t.attempts > 1 ? "border-warning/40 text-warning" : undefined}>
                      {t.attempts} {t.attempts === 1 ? tr("tentativa") : tr("tentativas")}
                    </Badge>
                    {t.costUsd !== null && <span className="text-muted tabular-nums">{usd(t.costUsd)}</span>}
                  </p>
                )}
              </article>
            ))}
          </section>
        );
      })}
    </div>
  );
}

function Agents({ panel }: { panel: SessionPanel }) {
  return (
    <div className="space-y-4 text-xs">
      <ul className="space-y-2" aria-label={tr("Lanes dos agentes")}>
        {panel.agents.map((a) => (
          <li key={a.worker} className="flex gap-3 rounded-xl bg-surface-2 p-3">
            <span className="mt-0.5 grid size-4 shrink-0 place-items-center">
              {a.state === "executando" ? (
                <Spinner className="size-4 text-accent" />
              ) : (
                <span className={cn("size-2 rounded-full", COLUMNS.find((c) => c.id === a.state)?.dot ?? "bg-border")} aria-hidden />
              )}
            </span>
            <div className="min-w-0 flex-1">
              <p className="truncate">
                <b className="text-sm">{a.worker}</b> <span className="text-muted">{a.agent}</span>
              </p>
              <p className="line-clamp-2 break-words text-muted">{a.doing}</p>
            </div>
            {a.costUsd !== null && <span className="shrink-0 tabular-nums">{usd(a.costUsd)}</span>}
          </li>
        ))}
      </ul>

      <section className="space-y-2">
        <h4 className="text-sm font-semibold">{tr("Custo por modelo")}</h4>
        <ul className="divide-y divide-border rounded-xl border border-border">
          {panel.models.map((m) => (
            <Line
              key={`${m.agent}/${m.model}`}
              name={m.model ? `${m.agent} · ${m.model}` : tr("{0} · modelo padrão", m.agent)}
              detail={`${m.runs} ${m.runs === 1 ? "run" : "runs"} · ${(m.inputTokens + m.outputTokens).toLocaleString(locale())} tokens${m.running ? tr(" · em execução") : ""}`}
              value={m.costUsd === null && m.running ? tr("ainda não informado") : money(m.costUsd)}
            />
          ))}
          <Line
            name="Neurix"
            detail={tr("Estimativa do que falta. O Neurix calcula no PC e não custa nada")}
            value={panel.neurix.estimateUsd === null ? tr("sem estimativa") : `≈ ${usd(panel.neurix.estimateUsd)}`}
          />
        </ul>
      </section>
    </div>
  );
}

function Line({ name, detail, value }: { name: string; detail: string; value: string }) {
  return (
    <li className="flex items-center justify-between gap-3 p-3">
      <span className="min-w-0">
        <span className="block truncate font-medium">{name}</span>
        <span className="block text-muted">{detail}</span>
      </span>
      <span className="shrink-0 tabular-nums">{value}</span>
    </li>
  );
}

function Events({ events }: { events: AntEvent[] }) {
  if (!events.length) return <p className="py-6 text-center text-sm text-muted">{tr("Nenhum evento ainda.")}</p>;
  return (
    <ul className="space-y-1.5 text-xs">
      {events.map((e) => (
        <li key={e.id} className="flex gap-2">
          <span className="shrink-0 text-muted tabular-nums">{time(e.createdAt)}</span>
          <span className={cn("min-w-0 break-words", e.kind === "approval.request" ? "text-warning" : e.kind === "log" ? "text-muted" : "font-medium")}>
            {e.text}
          </span>
        </li>
      ))}
    </ul>
  );
}

function Runs({ runs }: { runs: AntRun[] }) {
  if (!runs.length) return <p className="py-6 text-center text-sm text-muted">{tr("Nenhuma execução ainda.")}</p>;
  return (
    <ul className="space-y-2 text-xs">
      {runs.map((r, _, all) => (
        <li key={r.id} className="rounded-xl bg-surface-2 p-3">
          <p className="flex items-center justify-between gap-3">
            <b>
              {tr("T{0}{1} · tentativa {2}", r.number, all[0].round > 1 && tr(" · rodada {0}", r.round), r.attempt)}
            </b>
            <span className={RUN[r.status].className}>{RUN[r.status].label}</span>
          </p>
          <p className="mt-0.5 break-words text-muted">
            {r.worker}
            {r.model && ` · ${r.model}`} · {time(r.startedAt)}
            {r.finishedAt && tr(" até {0}", time(r.finishedAt))}
          </p>
          <p className="text-muted tabular-nums">
            {(r.inputTokens + r.outputTokens).toLocaleString(locale())} tokens · {r.status === "running" && r.costUsd === null ? tr("custo ainda não informado") : money(r.costUsd)}
          </p>
          {r.text && (
            <details className="mt-1.5">
              <summary className="cursor-pointer font-medium text-accent">{tr("Ver resposta")}</summary>
              <p className="mt-1.5 max-h-60 overflow-y-auto leading-relaxed break-words whitespace-pre-wrap">{r.text}</p>
            </details>
          )}
        </li>
      ))}
    </ul>
  );
}
