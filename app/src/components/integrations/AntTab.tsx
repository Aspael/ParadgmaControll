"use client";

import { useEffect, useState } from "react";
import { getAccess } from "@/lib/api";
import {
  addAntTasks,
  changeAntPlan,
  deleteAntPlan,
  endLabel,
  estimateAnt,
  getAntOptions,
  getAntPlan,
  listAntPlans,
  reviewAntPlan,
  startAnt,
  stopAnt,
  usd,
} from "@/lib/ant";
import type { AccessStatus, AntEntry, AntEntryKind, AntLevel, AntOptions, AntPlan, AntPlanChange, AntStatus, AntSummary, AntTaskInput } from "@/lib/types";
import type { ImportedPlan } from "@/lib/planMarkdown";
import { AccessForm } from "@/components/tools/AccessSheet";
import { Icon } from "@/components/ui/Icon";
import { InfoButton, WithInfo } from "@/components/ui/Info";
import { ConfirmSheet } from "@/components/ui/Sheet";
import { Badge, Button, Message, Skeleton, Spinner, cn } from "@/components/ui/primitives";
import { AntEstimateBox } from "./AntEstimate";
import { AntForm } from "./AntForm";
import { AntGuide, LEVEL, LevelInfo } from "./AntGuide";
import { ErrorText, FIELD, Field, reason } from "./antUi";
import { ImportButton } from "./ImportButton";
import { ScheduleFields, readRepeat } from "./ScheduleFields";
import { SessionSheet } from "./SessionSheet";
import { locale, tr } from "@/lib/i18n";

export const STATUS: Record<AntStatus, { label: string; className?: string }> = {
  draft: { get label() { return tr("novo"); } },
  running: { get label() { return tr("executando"); }, className: "border-accent/40 text-accent" },
  done: { get label() { return tr("concluído"); }, className: "border-ok/40 text-ok" },
  failed: { get label() { return tr("com falha"); }, className: "border-critical/40 text-critical" },
  stopped: { get label() { return tr("parado"); } },
  budget: { get label() { return tr("orçamento acabou"); }, className: "border-warning/40 text-warning" },
  time: { get label() { return tr("horário acabou"); }, className: "border-warning/40 text-warning" },
};

const MAX_TASKS = 20; // o mesmo limite do PC, que confere de novo

type Screen = { at: "list" } | { at: "form"; imported: ImportedPlan | null } | { at: "plan"; id: string };

/** Aba "Ant": um plano com orquestrador, workers e tarefas, executado no PC. */
export function AntTab() {
  const [access, setAccess] = useState<AccessStatus | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [screen, setScreen] = useState<Screen>({ at: "list" });

  useEffect(() => {
    let alive = true;
    getAccess()
      .then((a) => alive && setAccess(a))
      .catch((e) => alive && setError(reason(e)));
    return () => {
      alive = false;
    };
  }, []);

  if (error) return <ErrorText>{error}</ErrorText>;
  if (!access) return <Skeleton className="h-40" />;
  if (access.grantedUntil === null) return <AccessForm status={access} onGranted={setAccess} />;

  const back = () => setScreen({ at: "list" });
  if (screen.at === "form") return <NewPlan imported={screen.imported} onCancel={back} onCreated={(id) => setScreen({ at: "plan", id })} />;
  if (screen.at === "plan") return <PlanView key={screen.id} id={screen.id} onBack={back} />;
  return <PlanList onNew={(imported) => setScreen({ at: "form", imported })} onOpen={(id) => setScreen({ at: "plan", id })} />;
}

/** Pergunta ao PC quais agentes existem (pode levar alguns segundos) e abre o formulário. */
function NewPlan({ imported, onCancel, onCreated }: { imported: ImportedPlan | null; onCancel: () => void; onCreated: (id: string) => void }) {
  const [options, setOptions] = useState<AntOptions | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    getAntOptions()
      .then((o) => alive && setOptions(o))
      .catch((e) => alive && setError(reason(e)));
    return () => {
      alive = false;
    };
  }, []);

  if (options) return <AntForm options={options} imported={imported} onCancel={onCancel} onCreated={onCreated} />;
  return (
    <div className="space-y-3">
      {error ? (
        <ErrorText>{error}</ErrorText>
      ) : (
        <p role="status" className="flex items-center justify-center gap-2 py-10 text-sm text-muted">
          <Spinner />{tr(" Procurando os agentes do PC")}
        </p>
      )}
      <Button variant="outline" className="w-full" onClick={onCancel}>
        {tr("Voltar")}
      </Button>
    </div>
  );
}

function PlanList({ onNew, onOpen }: { onNew: (imported: ImportedPlan | null) => void; onOpen: (id: string) => void }) {
  const [plans, setPlans] = useState<AntSummary[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [guide, setGuide] = useState(false);

  useEffect(() => {
    let alive = true;
    listAntPlans()
      .then((p) => alive && setPlans(p))
      .catch((e) => alive && setError(reason(e)));
    return () => {
      alive = false;
    };
  }, []);

  return (
    <div className="space-y-4">
      <div className="flex items-center gap-1">
        <p className="flex-1 text-sm leading-relaxed text-muted">{tr("Diga o que quer pronto e uma equipe de IAs faz no seu PC.")}</p>
        <InfoButton label={tr("O que é o modo Ant e como usar")} onClick={() => setGuide(true)} />
      </div>
      <AntGuide open={guide} onClose={() => setGuide(false)} />
      <div className="flex flex-wrap gap-2">
        <Button icon="plus" className="flex-1 whitespace-nowrap" onClick={() => onNew(null)}>
          {tr("Novo plano")}
        </Button>
        <ImportButton maxTasks={MAX_TASKS} onImport={onNew} className="flex-1 px-3 whitespace-nowrap" />
      </div>
      {error && <ErrorText>{error}</ErrorText>}
      {!plans && !error && <Skeleton className="h-16" />}
      <ul className="space-y-2">
        {plans?.map((p) => (
          <li key={p.id}>
            <button type="button" onClick={() => onOpen(p.id)} className="flex w-full items-center gap-3 rounded-xl bg-surface-2 p-3 text-left">
              <span className="min-w-0 flex-1">
                <span className="block truncate text-sm font-medium">{p.name}</span>
                <span className="text-xs text-muted">
                  {tr("{0} de {1} {2}{3}", p.done, p.total, p.total === 1 ? tr("tarefa pronta") : tr("tarefas prontas"), p.repeat > 1 && tr(" · rodada {0} de {1}", p.round, p.repeat))}
                </span>
              </span>
              <Badge className={cn("shrink-0", STATUS[p.status].className)}>{STATUS[p.status].label}</Badge>
              <Icon name="chevron" className="size-4 shrink-0 text-muted" />
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}

function PlanView({ id, onBack }: { id: string; onBack: () => void }) {
  const [plan, setPlan] = useState<AntPlan | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [asking, setAsking] = useState<"start" | "delete" | null>(null);
  const [panel, setPanel] = useState(false);
  const running = plan?.status === "running";

  // Enquanto executa, relê o plano: o banco do PC é a verdade, a tela só mostra.
  useEffect(() => {
    let alive = true;
    let timer: ReturnType<typeof setTimeout>;
    async function load() {
      try {
        const fresh = await getAntPlan(id);
        if (!alive) return;
        setPlan(fresh);
        setError(null);
        if (fresh.status === "running") timer = setTimeout(load, 2000);
      } catch (e) {
        if (!alive) return;
        setError(reason(e));
        if (e instanceof TypeError) timer = setTimeout(load, 4000); // rede caiu: a sessão segue no PC
      }
    }
    void load();
    return () => {
      alive = false;
      clearTimeout(timer);
    };
  }, [id, running]);

  async function act(action: () => Promise<void>) {
    setBusy(true);
    setError(null);
    try {
      await action();
    } catch (e) {
      setError(reason(e));
    } finally {
      setBusy(false);
      setAsking(null);
    }
  }

  if (!plan) return error ? <ErrorText>{error}</ErrorText> : <Skeleton className="h-64" />;

  const left = plan.tasks.filter((t) => t.status !== "done").length;
  const rounds = plan.repeat - plan.round; // as que vêm depois desta
  const unfinished = left > 0 || rounds > 0;
  const runs = left + rounds * plan.tasks.length;
  const needsMore = !running && (plan.level === "read" || plan.level === "edit") && plan.levels.includes("commands")
    && plan.tasks.some((t) => t.status === "blocked" || t.status === "failed");
  const after = (worker: string) => plan.workers.find((w) => w.name === worker)?.after ?? [];
  return (
    <div className="space-y-4">
      <div className="flex items-center gap-2">
        <button type="button" onClick={onBack} aria-label={tr("Voltar aos planos")} className="grid size-11 shrink-0 place-items-center rounded-xl border border-border text-muted hover:border-accent hover:text-accent">
          <Icon name="chevron" className="size-4 rotate-180" />
        </button>
        <h3 className="min-w-0 flex-1 truncate text-xl font-bold tracking-tight">{plan.name}</h3>
        <span role="status">
          <Badge className={STATUS[plan.status].className}>{STATUS[plan.status].label}</Badge>
        </span>
      </div>
      <p className="line-clamp-3 text-sm leading-relaxed break-words whitespace-pre-wrap text-muted">{plan.objective}</p>

      <div className="space-y-2">
        <Button variant="outline" className="w-full" onClick={() => setPanel(true)}>
          <Icon name="apps" className="size-4" />{tr(" Abrir painel ao vivo")}
        </Button>
        {!running && plan.orchestrator && <AskOrchestrator plan={plan} onAdded={setPlan} />}
        {!running && unfinished && <AntEstimateBox disabled={busy} load={(params) => estimateAnt(id, params)} />}
      </div>
      <SessionSheet id={panel ? id : null} onClose={() => setPanel(false)} />

      <div className="space-y-2 rounded-xl border border-border p-3 text-xs text-muted">
        <WithInfo about={tr("permissão")} info={<LevelInfo levels={plan.levels} />}>
          <Field label={tr("Permissão dos workers")}>
            <select
              value={plan.level}
              disabled={running || busy}
              onChange={(e) => act(async () => setPlan(await changeAntPlan(id, { level: e.target.value as AntLevel })))}
              className={FIELD}
            >
              {[...new Set([...plan.levels, plan.level])].map((l) => (
                <option key={l} value={l} disabled={!plan.levels.includes(l)}>
                  {LEVEL[l].label}
                  {plan.levels.includes(l) ? "" : tr(" (desligado no PC)")}
                </option>
              ))}
            </select>
          </Field>
        </WithInfo>
        {needsMore && (
          <Message tone="warning">
            {tr("Uma tarefa parou. Se faltou terminal ou programa, mude para {0} e toque em Continuar.", LEVEL.commands.label)}
          </Message>
        )}
        <Schedule key={`${plan.repeat} ${plan.endTime}`} plan={plan} disabled={running || busy} onSave={(change) => act(async () => setPlan(await changeAntPlan(id, change)))} />
        {(plan.repeat > 1 || (running && plan.endsAt)) && (
          <p>
            {[plan.repeat > 1 && tr("Rodada {0} de {1}", plan.round, plan.repeat), running && plan.endsAt && tr("para {0}", endLabel(plan.endsAt))].filter(Boolean).join(" · ")}
          </p>
        )}
        <p>
          {tr("Gasto da sessão: ")}<b className="text-text tabular-nums">{usd(plan.spentUsd)}</b>
          {plan.budgetUsd !== null && tr(" de {0}", usd(plan.budgetUsd))}
          {plan.totalUsd > plan.spentUsd && tr(" · total {0}", usd(plan.totalUsd))}
        </p>
        {plan.unpriced && <p className="text-warning">{tr("Parte da sessão usou um modelo sem preço conhecido, que não entra nessa conta.")}</p>}
        <p className="break-all">{tr("Pasta no PC: {0}", plan.boardFolder)}</p>
      </div>

      <ol className="space-y-2">
        {plan.tasks.map((t) => {
          const result = plan.runs.findLast((r) => r.number === t.number && r.finishedAt !== null && r.text !== "");
          return (
            <li key={t.number} className="rounded-xl bg-surface-2 p-3">
              <div className="flex items-start gap-3">
                <span className="mt-0.5 grid size-5 shrink-0 place-items-center" title={TASK[t.status]}>
                  {t.status === "running" && running ? (
                    <Spinner className="size-4 text-accent" />
                  ) : (
                    <Icon
                      name={t.status === "done" ? "check" : t.status === "failed" || t.status === "blocked" ? "x" : "clock"}
                      label={TASK[t.status]}
                      className={cn("size-4", t.status === "done" ? "text-ok" : t.status === "failed" || t.status === "blocked" ? "text-critical" : t.status === "approval" ? "text-warning" : "text-muted")}
                    />
                  )}
                </span>
                <div className="min-w-0 flex-1">
                  <p className="text-sm font-medium break-words">{t.title}</p>
                  <p className="text-xs text-muted">
                    T{t.number} · {t.worker}
                    {t.depends.length > 0 && tr(" · depois de {0}", t.depends.map((d) => `T${d}`).join(", "))}
                    {after(t.worker).length > 0 && tr(" · quando {0} encerrar", after(t.worker).join(tr(" e ")))}
                  </p>
                  {t.reason && <p className="flex gap-1 text-xs break-words text-critical"><Icon name="alert" className="mt-0.5 size-3.5 shrink-0" /><span className="min-w-0">{t.reason}</span></p>}
                </div>
              </div>
              {result && (
                <details className="mt-2 text-xs text-muted">
                  <summary className="cursor-pointer font-medium text-accent">
                    {result.status === "done" ? tr("Ver resultado") : tr("Ver o que houve")}
                    {result.costUsd !== null && <span className="font-normal text-muted"> · {usd(result.costUsd)}</span>}
                  </summary>
                  <p className="mt-2 max-h-72 overflow-y-auto leading-relaxed break-words whitespace-pre-wrap text-text">{result.text}</p>
                </details>
              )}
            </li>
          );
        })}
      </ol>

      {plan.entries.length > 0 && <Board entries={plan.entries} />}
      {plan.events.length > 0 && (
        <details className="rounded-xl border border-border p-3 text-xs">
          <summary className="cursor-pointer truncate font-semibold">
            {tr("Atividade")}<span className="font-normal text-muted"> · {plan.events.at(-1)?.text}</span>
          </summary>
          <ul className="mt-2 max-h-56 space-y-1 overflow-y-auto text-muted">
            {plan.events.toReversed().map((e) => (
              <li key={e.id} className="break-words">
                <span className="tabular-nums">{new Date(e.createdAt).toLocaleTimeString(locale())}</span> {e.text}
              </li>
            ))}
          </ul>
        </details>
      )}

      {error && <ErrorText>{error}</ErrorText>}
      {running ? (
        <Button variant="danger" className="w-full" disabled={busy} onClick={() => act(() => stopAnt(id))}>
          {busy ? <Spinner /> : tr("Parar")}
        </Button>
      ) : (
        <div className="space-y-3">
          {unfinished && (
            <Button className="w-full" disabled={busy} onClick={() => setAsking("start")}>
              {plan.session ? tr("Continuar") : tr("Iniciar")}
            </Button>
          )}
          <button type="button" onClick={() => setAsking("delete")} className="min-h-11 w-full text-sm font-semibold text-critical">
            {tr("Apagar plano")}
          </button>
        </div>
      )}

      <ConfirmSheet
        open={asking === "start"}
        title={tr("Executar o plano?")}
        busy={busy}
        confirmLabel={tr("Sim, executar")}
        onCancel={() => setAsking(null)}
        onConfirm={() => act(async () => setPlan(await startAnt(id)))}
        message={
          <>
            {tr("{0} rodar no PC sem perguntar nada, {1} em ", runs === 1 ? tr("Uma tarefa vai") : tr("{0} {1} vão", runs, rounds > 0 ? tr("execuções") : tr("tarefas")), DOING[plan.level])}<b className="text-text">{plan.folder || tr("uma pasta só do plano")}</b>.
            {plan.level === "commands" && tr(" Um comando também pode mexer fora dessa pasta.")}
            {plan.level === "full" && tr(" Os workers alcançam qualquer pasta do PC.")}
            {plan.level !== "read" && tr(" As mudanças não têm botão de reverter.")}
            {rounds > 0 && tr(" São {0} rodadas do plano.", rounds + 1)}
            {plan.endsAt && tr(" O PC para {0}, mesmo sem terminar.", endLabel(plan.endsAt))}
            {plan.budgetUsd === null && tr(" Este plano não tem limite de gasto.")}
          </>
        }
      />
      <ConfirmSheet
        open={asking === "delete"}
        title={tr("Apagar o plano?")}
        danger
        busy={busy}
        confirmLabel={tr("Sim, apagar")}
        onCancel={() => setAsking(null)}
        onConfirm={() => act(async () => {
          await deleteAntPlan(id);
          onBack();
        })}
        message={tr("Ele sai do Paradgma. A pasta com os arquivos continua no PC.")}
      />
    </div>
  );
}

/** Repetição e horário de um plano parado. Só grava quando a pessoa toca em Salvar. */
function Schedule({ plan, disabled, onSave }: { plan: AntPlan; disabled: boolean; onSave: (change: AntPlanChange) => void }) {
  const [repeat, setRepeat] = useState(String(plan.repeat));
  const [endTime, setEndTime] = useState(plan.endTime);
  const times = readRepeat(repeat);
  const changed = times !== plan.repeat || endTime !== plan.endTime;
  return (
    <>
      <ScheduleFields repeat={repeat} endTime={endTime} disabled={disabled} onRepeat={setRepeat} onEndTime={setEndTime} />
      {changed && (
        <Button className="w-full" disabled={disabled || times === null} onClick={() => times !== null && onSave({ repeat: times, endTime })}>
          {tr("Salvar repetição e horário")}
        </Button>
      )}
    </>
  );
}

const DOING: Record<AntLevel, string> = {
  get read() { return tr("só lendo arquivos"); }, get edit() { return tr("podendo alterar arquivos"); },
  get commands() { return tr("podendo alterar arquivos, usar o terminal e abrir programas"); },
  get full() { return tr("podendo alterar arquivos, usar o terminal e abrir programas"); },
};

/** Pede ao orquestrador tarefas a mais para um plano que já existe. Só entram se a pessoa aceitar. */
function AskOrchestrator({ plan, onAdded }: { plan: AntPlan; onAdded: (plan: AntPlan) => void }) {
  const [open, setOpen] = useState(false);
  const [text, setText] = useState("");
  const [found, setFound] = useState<AntTaskInput[] | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function run(action: () => Promise<void>) {
    setBusy(true);
    setError(null);
    try {
      await action();
    } catch (e) {
      setError(reason(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-2">
      <WithInfo
        about={tr("pedir ao orquestrador")}
        info={
          <>
            <p>{tr("O orquestrador lê o plano, o quadro e as tarefas paradas, e sugere o que falta fazer.")}</p>
            <p>{tr("Use quando o resultado não ficou completo ou quando você quer pedir algo a mais. Nada muda até você aceitar.")}</p>
            <p>{tr("O pedido usa a IA escolhida para ele e gasta um pouco dela.")}</p>
          </>
        }
      >
        <Button variant="outline" className="w-full" aria-expanded={open} onClick={() => setOpen(!open)}>
          <Icon name="sparkle" className="size-4" />{tr(" Pedir ao orquestrador")}
        </Button>
      </WithInfo>
      {open && (
        <div className="space-y-3 rounded-xl bg-surface-2 p-3">
          {found ? (
            <>
              <ol className="space-y-2 text-sm">
                {found.map((t, i) => (
                  <li key={i} className="break-words">
                    <b>T{plan.tasks.length + i + 1}</b> {t.title}
                    <span className="block text-xs text-muted">
                      {t.worker}
                      {t.depends.length > 0 && tr(" · depois de {0}", t.depends.map((d) => `T${d}`).join(", "))}
                    </span>
                  </li>
                ))}
              </ol>
              <div className="grid grid-cols-2 gap-2">
                <Button variant="outline" disabled={busy} onClick={() => setFound(null)}>
                  {tr("Descartar")}
                </Button>
                <Button disabled={busy} onClick={() => run(async () => {
                  onAdded(await addAntTasks(plan.id, found));
                  setFound(null);
                  setText("");
                  setOpen(false);
                })}>
                  {busy ? <Spinner /> : tr("Acrescentar")}
                </Button>
              </div>
            </>
          ) : (
            <>
              <Field label={tr("O que você quer? (opcional)")}>
                <textarea value={text} onChange={(e) => setText(e.target.value)} rows={2} maxLength={2000} placeholder={tr("Veja o que falta para terminar")} className={cn(FIELD, "resize-y")} />
              </Field>
              <Button className="w-full" disabled={busy} onClick={() => run(async () => setFound(await reviewAntPlan(plan.id, text)))}>
                {busy ? <Spinner /> : null} {busy ? tr("O orquestrador está pensando") : tr("Pedir sugestões")}
              </Button>
            </>
          )}
          {error && <ErrorText>{error}</ErrorText>}
        </div>
      )}
    </div>
  );
}

const KIND: Record<AntEntryKind, string> = {
  get dado() { return tr("Dados"); }, get padrao() { return tr("Padrões"); }, get conclusao() { return tr("Conclusões"); }, get decisao() { return tr("Decisões"); }, get referencia() { return tr("Referências"); }, get resultado() { return tr("Resultados"); },
};

/** O quadro compartilhado: o que cada agente publicou e em que se baseou. */
function Board({ entries }: { entries: AntEntry[] }) {
  const [kind, setKind] = useState<AntEntryKind | null>(null);
  const kinds = (Object.keys(KIND) as AntEntryKind[]).filter((k) => entries.some((e) => e.kind === k));
  // Os resultados já aparecem em cada tarefa: só entram quando pedidos.
  const shown = entries.filter((e) => (kind ? e.kind === kind : e.kind !== "resultado")).toReversed();
  return (
    <details className="rounded-xl border border-border p-3 text-xs">
      <summary className="cursor-pointer font-semibold">
        {tr("Quadro")}<span className="font-normal text-muted">{tr(" · o que os agentes descobriram ({0})", entries.length)}</span>
      </summary>
      <div className="mt-3 mb-3 flex flex-wrap gap-2">
        {kinds.map((k) => (
          <button
            key={k}
            type="button"
            aria-pressed={kind === k}
            onClick={() => setKind(kind === k ? null : k)}
            className={cn("min-h-9 rounded-lg border px-3 font-medium", kind === k ? "border-accent bg-accent/10 text-accent" : "border-border text-muted")}
          >
            {KIND[k]} {entries.filter((e) => e.kind === k).length}
          </button>
        ))}
      </div>
      <ul className="max-h-96 space-y-2 overflow-y-auto">
        {shown.map((e) => (
          <li key={e.number} className="rounded-lg bg-surface-2 p-2.5">
            <details>
              <summary className="cursor-pointer break-words">
                <span className="text-muted tabular-nums">#{e.number}</span> <b>{e.title}</b>
                <span className="mt-0.5 block text-muted">
                  {KIND[e.kind]} · {e.author}
                  {e.task !== null && ` · T${e.task}`}
                  {e.basedOn.length > 0 && tr(" · baseado em {0}", e.basedOn.map((n) => `#${n}`).join(", "))}
                </span>
              </summary>
              <p className="mt-2 leading-relaxed break-words whitespace-pre-wrap">{e.content}</p>
            </details>
          </li>
        ))}
      </ul>
    </details>
  );
}

const TASK = {
  get pending() { return tr("na fila"); }, get running() { return tr("em andamento"); }, get approval() { return tr("aguardando aprovação"); }, get blocked() { return tr("bloqueada"); }, get done() { return tr("pronta"); }, get failed() { return tr("falhou"); },
} as const;
