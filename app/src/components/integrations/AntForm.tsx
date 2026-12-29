"use client";

import { useId, useState, type FormEvent, type ReactNode } from "react";
import { createAntPlan, estimateAnt, suggestAntTasks } from "@/lib/ant";
import { awaited, type ImportedPlan } from "@/lib/planMarkdown";
import type { AntAgent, AntExecutorId, AntLevel, AntOptions, AntPlanInput } from "@/lib/types";
import { Icon } from "@/components/ui/Icon";
import { WithInfo } from "@/components/ui/Info";
import { Button, Spinner, cn } from "@/components/ui/primitives";
import { AntEstimateBox } from "./AntEstimate";
import { LEVEL, LevelInfo } from "./AntGuide";
import { ErrorText, FIELD, Field, reason } from "./antUi";
import { ImportButton } from "./ImportButton";
import { ScheduleFields, readRepeat } from "./ScheduleFields";
import { tr } from "@/lib/i18n";

// after, worker e depends guardam a key: trocar o nome de um worker não quebra as ligações.
type Worker = Omit<AntPlanInput["workers"][number], "after"> & { key: number; after: number[] };
type Task = { key: number; title: string; worker: number; depends: number[]; approval: boolean };

let lastKey = 0;
const nextKey = () => ++lastKey;

/** Junta o que veio do arquivo: cria os workers que faltam e liga as tarefas a eles. */
function merge(imported: ImportedPlan, current: Worker[], agent: AntAgent): { workers: Worker[]; tasks: Task[] } {
  const wanted = [...imported.workers, ...imported.tasks.flatMap((t) => (t.worker ? [{ name: t.worker, role: "", after: [] }] : []))];
  const names = [...new Set(wanted.map((w) => w.name))].slice(0, 8);
  const ids = names.map(nextKey);
  const workers = names.length
    ? names.map((name, i) => {
        const found = wanted.find((w) => w.name === name);
        return {
          key: ids[i], name, role: found?.role ?? "", area: "", mcps: null, executor: agent.executor, model: agent.model,
          after: (found?.after ?? []).flatMap((other) => ids[names.indexOf(other)] ?? []),
        };
      })
    : current;
  const keys = imported.tasks.map(nextKey);
  const tasks = imported.tasks.map((t, i) => ({
    key: keys[i], title: t.title, approval: false,
    worker: (workers.find((w) => w.name === t.worker) ?? workers[0]).key,
    depends: t.depends.map((d) => keys[d - 1]),
  }));
  return { workers, tasks };
}

export function AntForm({ options, imported, onCancel, onCreated }: {
  options: AntOptions;
  /** O que veio de um arquivo Markdown escolhido na lista de planos. */
  imported: ImportedPlan | null;
  onCancel: () => void;
  onCreated: (id: string) => void;
}) {
  const first = options.executors.find((e) => e.ready) ?? options.executors[0];
  const start: AntAgent = { executor: first.id, model: first.kind === "agent" ? (first.models[0] ?? "") : "" };

  const [seed] = useState(() => {
    const workers: Worker[] = [{ key: nextKey(), name: "worker-1", role: "", area: "", mcps: null, after: [], ...start }];
    return imported ? merge(imported, workers, start) : { workers, tasks: [] };
  });
  const [name, setName] = useState(imported?.name ?? "");
  const [objective, setObjective] = useState(imported?.objective ?? "");
  const [libraries, setLibraries] = useState(imported?.libraries.join(", ") ?? "");
  const [references, setReferences] = useState(imported?.references.join("\n") ?? "");
  const [notes, setNotes] = useState<string[]>(imported?.warnings ?? []);
  const [orchestrator, setOrchestrator] = useState<AntAgent>(start);
  const [workers, setWorkers] = useState<Worker[]>(seed.workers);
  const [tasks, setTasks] = useState<Task[]>(seed.tasks);
  const [folder, setFolder] = useState("");
  const [level, setLevel] = useState<AntLevel>(options.levels.includes("commands") ? "commands" : "edit");
  const [budget, setBudget] = useState("");
  const [repeat, setRepeat] = useState(String(imported?.repeat ?? 1));
  const [endTime, setEndTime] = useState(imported?.endTime ?? "");
  const [busy, setBusy] = useState<"suggest" | "create" | null>(null);
  const [error, setError] = useState<string | null>(null);

  const limit = budget.trim() ? Number(budget.replace(",", ".")) : null;
  const badBudget = limit !== null && !(limit > 0 && limit <= 1000);

  const referenceLines = references.split("\n").map((r) => r.trim()).filter(Boolean);
  const badReferences = referenceLines.length > 20 || referenceLines.some((r) => r.length > 500);

  // Sem nome, vale o começo do objetivo.
  const title = name.trim() || objective.trim().split("\n")[0].slice(0, 80).trim();

  function plan(): AntPlanInput {
    return {
      name: title, objective: objective.trim(), folder, level, budgetUsd: limit, orchestrator,
      repeat: readRepeat(repeat) ?? 1, endTime,
      libraries: libraries.split(/[,\n]/).map((l) => l.trim()).filter(Boolean),
      references: referenceLines,
      workers: workers.map(({ name, role, area, executor, model, after, mcps }) => ({
        name: name.trim(), role, area, mcps, executor, model: model.trim(),
        after: workers.filter((w) => after.includes(w.key)).map((w) => w.name.trim()),
      })),
      tasks: tasks.map((t) => ({
        title: t.title, approval: t.approval,
        worker: workers.find((w) => w.key === t.worker)?.name.trim() ?? "",
        depends: tasks.flatMap((other, i) => (t.depends.includes(other.key) ? [i + 1] : [])),
      })),
    };
  }

  async function run(kind: NonNullable<typeof busy>, action: () => Promise<void>) {
    if (busy) return;
    setBusy(kind);
    setError(null);
    try {
      await action();
    } catch (e) {
      setError(reason(e));
    } finally {
      setBusy(null);
    }
  }

  const suggest = () =>
    run("suggest", async () => {
      const found = await suggestAntTasks({ ...plan(), tasks: [] });
      const keys = found.map(nextKey);
      setTasks(found.map((t, i) => ({
        key: keys[i], title: t.title, approval: false,
        worker: workers.find((w) => w.name.trim() === t.worker)?.key ?? workers[0].key,
        depends: t.depends.map((d) => keys[d - 1]),
      })));
    });

  /** Só troca o que o arquivo trouxe. */
  function importPlan(found: ImportedPlan) {
    const next = merge(found, workers, start);
    setName(found.name);
    if (found.objective) setObjective(found.objective);
    if (found.libraries.length) setLibraries(found.libraries.join(", "));
    if (found.references.length) setReferences(found.references.join("\n"));
    if (next.tasks.length || found.workers.length) {
      setWorkers(next.workers);
      setTasks(next.tasks);
    }
    if (found.repeat) setRepeat(String(found.repeat));
    if (found.endTime) setEndTime(found.endTime);
    setNotes(found.warnings);
  }

  function submit(e: FormEvent) {
    e.preventDefault();
    void run("create", async () => onCreated((await createAntPlan(plan())).id));
  }

  const setWorker = (key: number, change: Partial<Worker>) => setWorkers((all) => all.map((w) => (w.key === key ? { ...w, ...change } : w)));
  const setTask = (key: number, change: Partial<Task>) => setTasks((all) => all.map((t) => (t.key === key ? { ...t, ...change } : t)));
  const removeWorker = (key: number) => {
    const rest = workers.filter((w) => w.key !== key).map((w) => ({ ...w, after: w.after.filter((k) => k !== key) }));
    setWorkers(rest);
    setTasks((all) => all.map((t) => (t.worker === key ? { ...t, worker: rest[0].key } : t)));
  };
  const removeTask = (key: number) =>
    setTasks((all) => all.filter((t) => t.key !== key).map((t) => ({ ...t, depends: t.depends.filter((d) => d !== key) })));

  const described = objective.trim() !== "" && workers.every((w) => /^[A-Za-z0-9_-]{1,30}$/.test(w.name.trim())) && !badReferences;
  const complete = described && !badBudget && readRepeat(repeat) !== null && tasks.length > 0 && tasks.every((t) => t.title.trim());

  return (
    <form onSubmit={submit} className="space-y-4">
      <ImportButton maxTasks={options.maxTasks} onImport={importPlan} className="w-full" />
      <Step number={1} title={tr("Plano")}>
        <Field label={tr("Nome do plano")} hint={tr("Em branco, usa o começo do objetivo.")}>
          <input value={name} onChange={(e) => setName(e.target.value)} maxLength={80} className={FIELD} />
        </Field>
        <Field label={tr("Objetivo: o que deve ficar pronto")}>
          <textarea value={objective} onChange={(e) => setObjective(e.target.value)} rows={4} maxLength={4000} className={cn(FIELD, "resize-y")} />
        </Field>
        {notes.map((note) => (
          <p key={note} role="status" className="text-xs text-warning">{note}</p>
        ))}
        <More>
          <Field label={tr("Bibliotecas, separadas por vírgula")} hint={tr("A IA usa estas bibliotecas. Se faltar alguma, ela só consegue instalar com a permissão Arquivos e comandos ou Acesso completo.")}>
            <input value={libraries} onChange={(e) => setLibraries(e.target.value)} autoCapitalize="none" placeholder="fastapi, sqlmodel" className={FIELD} />
          </Field>
          <Field label={tr("Referências, uma por linha")} hint={tr("Links e notas que todos veem no quadro. Arquivos vão na pasta references do plano, no PC.")}>
            <textarea value={references} onChange={(e) => setReferences(e.target.value)} rows={2} autoCapitalize="none" aria-invalid={badReferences} className={cn(FIELD, "resize-y")} />
          </Field>
        </More>
        {badReferences && <ErrorText>{tr("Use até 20 referências, com até 500 caracteres cada.")}</ErrorText>}
      </Step>

      <Step number={2} title={tr("Equipe")} hint={tr("Cada worker é uma IA. Um só já basta para a maioria dos planos.")}>
        {workers.map((w) => (
          <div key={w.key} className="space-y-3 rounded-xl bg-surface-2 p-3">
            <div className="flex items-end gap-2">
              <Field label={tr("Nome (letras, números e -)")} className="flex-1">
                <input value={w.name} onChange={(e) => setWorker(w.key, { name: e.target.value })} maxLength={30} autoCapitalize="none" className={FIELD} />
              </Field>
              {workers.length > 1 && <RemoveButton label={tr("Remover {0}", w.name)} onClick={() => removeWorker(w.key)} />}
            </div>
            <AgentFields value={w} options={options} onChange={(agent) => setWorker(w.key, agent)} />
            {workers.length > 1 && (
              <Chips
                label={tr("Só começa depois que encerrar")}
                about={tr("{0} só começa depois que encerrar", w.name)}
                options={workers.filter((o) => o.key !== w.key).map((o) => ({
                  key: o.key, text: o.name || tr("sem nome"), disabled: awaited(workers, o.key).has(w.key),
                }))}
                value={w.after}
                onChange={(after) => setWorker(w.key, { after })}
              />
            )}
            <More>
              <Field label={tr("Papel")}>
                <input value={w.role} onChange={(e) => setWorker(w.key, { role: e.target.value })} maxLength={300} placeholder={tr("Back-end em Python")} className={FIELD} />
              </Field>
              <Field label={tr("Pasta onde ele mexe")}>
                <input value={w.area} onChange={(e) => setWorker(w.key, { area: e.target.value })} maxLength={120} autoCapitalize="none" placeholder="api" className={FIELD} />
              </Field>
              {options.mcps.length > 0 && (
                <Chips
                  label="MCPs"
                  about={tr("MCPs de {0}", w.name)}
                  options={options.mcps.map((m, i) => ({ key: i, text: m.name, disabled: m.commands && level !== "commands" && level !== "full" }))}
                  value={options.mcps.flatMap((m, i) => (w.mcps === null || w.mcps.includes(m.id) ? [i] : []))}
                  onChange={(on) => setWorker(w.key, { mcps: on.length === options.mcps.length ? null : on.map((i) => options.mcps[i].id) })}
                />
              )}
            </More>
          </div>
        ))}
        {workers.length < 8 && (
          <Button variant="outline" className="w-full" onClick={() => {
            let n = workers.length + 1;
            while (workers.some((w) => w.name === `worker-${n}`)) n++;
            setWorkers([...workers, { key: nextKey(), name: `worker-${n}`, role: "", area: "", mcps: null, after: [], ...start }]);
          }}>
            <Icon name="plus" className="size-4" />{tr(" Worker")}
          </Button>
        )}
      </Step>

      <Step number={3} title={tr("Tarefas")} hint={tr("Rodam em ordem, uma de cada vez.")}>
        <WithInfo
          about={tr("orquestrador")}
          info={
            <>
              <p>{tr("O orquestrador é uma IA que lê o objetivo e divide o trabalho em tarefas para os workers.")}</p>
              <p>{tr("Ele só sugere: você revê a lista antes de criar o plano. O pedido já gasta um pouco da IA escolhida para ele.")}</p>
            </>
          }
        >
          <Button variant="outline" className="w-full" disabled={!described || busy !== null} onClick={suggest}>
            {busy === "suggest" ? <Spinner /> : <Icon name="sparkle" className="size-4" />}
            {busy === "suggest" ? tr("O orquestrador está pensando") : tasks.length ? tr("Trocar pelas do orquestrador") : tr("Pedir ao orquestrador")}
          </Button>
        </WithInfo>
        <More label={tr("IA do orquestrador")}>
          <AgentFields value={orchestrator} options={options} onChange={setOrchestrator} />
        </More>
        {tasks.map((t, i) => (
          <div key={t.key} className="space-y-3 rounded-xl bg-surface-2 p-3">
            <div className="flex items-end gap-2">
              <Field label={tr("T{0}: o que fazer", i + 1)} className="flex-1">
                <textarea value={t.title} onChange={(e) => setTask(t.key, { title: e.target.value })} rows={2} maxLength={500} className={cn(FIELD, "resize-y")} />
              </Field>
              <RemoveButton label={tr("Remover T{0}", i + 1)} onClick={() => removeTask(t.key)} />
            </div>
            {workers.length > 1 && (
              <Field label={tr("Worker")}>
                <select value={t.worker} onChange={(e) => setTask(t.key, { worker: Number(e.target.value) })} className={FIELD}>
                  {workers.map((w) => (
                    <option key={w.key} value={w.key}>
                      {w.name}
                    </option>
                  ))}
                </select>
              </Field>
            )}
            <label className="flex min-h-8 items-center gap-2 text-xs font-medium">
              <input type="checkbox" checked={t.approval} onChange={(e) => setTask(t.key, { approval: e.target.checked })} className="size-4 accent-accent" />
              {tr("Pedir minha aprovação antes de executar")}
            </label>
            {i > 0 && (
              <Chips
                label={tr("Depois de")}
                about={tr("T{0} depende de", i + 1)}
                options={tasks.slice(0, i).map((other, j) => ({ key: other.key, text: `T${j + 1}` }))}
                value={t.depends}
                onChange={(depends) => setTask(t.key, { depends })}
              />
            )}
          </div>
        ))}
        {tasks.length < options.maxTasks && (
          <Button variant="outline" className="w-full" onClick={() => setTasks([...tasks, { key: nextKey(), title: "", worker: workers[0].key, depends: [], approval: false }])}>
            <Icon name="plus" className="size-4" />{tr(" Tarefa")}
          </Button>
        )}
      </Step>

      <Step number={4} title={tr("Execução")}>
        <WithInfo about={tr("permissão")} info={<LevelInfo levels={options.levels} />}>
          <Field label={tr("Permissão")}>
            <select value={level} onChange={(e) => setLevel(e.target.value as AntLevel)} className={FIELD}>
              {options.levels.map((l) => (
                <option key={l} value={l}>
                  {LEVEL[l].label}
                </option>
              ))}
            </select>
          </Field>
        </WithInfo>
        <Field label={tr("Pasta de trabalho")}>
          <select value={folder} onChange={(e) => setFolder(e.target.value)} className={FIELD}>
            <option value="">{tr("Nova, só do plano")}</option>
            {options.folders.map((f) => (
              <option key={f}>{f}</option>
            ))}
          </select>
        </Field>
        <Field label={tr("Limite de gasto por sessão, em US$ (opcional)")} hint={tr("Os programas de IA só informam o gasto no fim da tarefa, então a última pode passar um pouco.")}>
          <input value={budget} onChange={(e) => setBudget(e.target.value)} inputMode="decimal" placeholder="1,00" aria-invalid={badBudget} className={FIELD} />
        </Field>
        {badBudget && <ErrorText>{tr("Use um valor entre 0 e 1000.")}</ErrorText>}
        <ScheduleFields repeat={repeat} endTime={endTime} onRepeat={setRepeat} onEndTime={setEndTime} />
        <AntEstimateBox disabled={!complete || busy !== null} load={(params) => estimateAnt(plan(), params)} />
      </Step>

      {error && <ErrorText>{error}</ErrorText>}
      <div className="grid grid-cols-2 gap-2">
        <Button variant="outline" onClick={onCancel}>
          {tr("Cancelar")}
        </Button>
        <Button type="submit" disabled={!complete || busy !== null}>
          {busy === "create" ? <Spinner /> : tr("Criar plano")}
        </Button>
      </div>
    </form>
  );
}

function AgentFields({ value, options, onChange }: { value: AntAgent; options: AntOptions; onChange: (agent: AntAgent) => void }) {
  const list = useId();
  const current = options.executors.find((e) => e.id === value.executor);
  const group = (kind: "agent" | "cli") =>
    options.executors.filter((e) => e.kind === kind).map((e) => (
      <option key={e.id} value={e.id} disabled={!e.ready}>
        {e.name}
        {e.ready ? "" : tr(" (indisponível)")}
      </option>
    ));

  return (
    <div className="space-y-1.5">
      <div className="grid grid-cols-2 gap-3">
        <Field label={tr("Agente")}>
          <select
            value={value.executor}
            onChange={(e) => {
              const next = options.executors.find((x) => x.id === e.target.value);
              onChange({ executor: e.target.value as AntExecutorId, model: next?.kind === "agent" ? (next.models[0] ?? "") : "" });
            }}
            className={FIELD}
          >
            <optgroup label="LangChain (create_agent)">{group("agent")}</optgroup>
            <optgroup label={tr("Programas do PC")}>{group("cli")}</optgroup>
          </select>
        </Field>
        <Field label={tr("Modelo")}>
          <input
            value={value.model}
            onChange={(e) => onChange({ executor: value.executor, model: e.target.value })}
            list={list}
            maxLength={100}
            autoCapitalize="none"
            autoCorrect="off"
            spellCheck={false}
            placeholder={current?.kind === "cli" ? tr("Padrão") : tr("Obrigatório")}
            className={FIELD}
          />
          <datalist id={list}>
            {current?.models.map((m) => (
              <option key={m} value={m} />
            ))}
          </datalist>
        </Field>
      </div>
      {current && !current.ready && <p className="text-xs text-critical">{current.reason}</p>}
    </div>
  );
}

/** Escolha de vários, em botões. */
function Chips({ label, about, options, value, onChange }: {
  label: string;
  about: string;
  options: { key: number; text: string; disabled?: boolean }[];
  value: number[];
  onChange: (value: number[]) => void;
}) {
  return (
    <div className="flex flex-wrap items-center gap-2 text-xs text-muted" role="group" aria-label={about}>
      {label}
      {options.map((o) => {
        const on = value.includes(o.key);
        return (
          <button
            key={o.key}
            type="button"
            aria-pressed={on}
            disabled={o.disabled && !on}
            onClick={() => onChange(on ? value.filter((k) => k !== o.key) : [...value, o.key])}
            className={cn("min-h-9 min-w-10 max-w-full truncate rounded-lg border px-3 font-medium disabled:opacity-40", on ? "border-accent bg-accent/10 text-accent" : "border-border")}
          >
            {o.text}
          </button>
        );
      })}
    </div>
  );
}

function Step({ number, title, hint, children }: { number: number; title: string; hint?: string; children: ReactNode }) {
  return (
    <section className="space-y-3 rounded-2xl border border-border p-3">
      <header className="flex items-center gap-2.5">
        <span className="grid size-6 shrink-0 place-items-center rounded-lg bg-accent text-xs font-semibold text-white" aria-hidden>
          {number}
        </span>
        <h3 className="flex-1 text-base font-semibold">{title}</h3>
      </header>
      {hint && <p className="text-xs leading-relaxed text-muted">{hint}</p>}
      {children}
    </section>
  );
}

/** O que é opcional fica recolhido. */
function More({ label = tr("Mais opções"), children }: { label?: string; children: ReactNode }) {
  return (
    <details>
      <summary className="min-h-8 cursor-pointer py-1.5 text-sm font-semibold text-accent">{label}</summary>
      <div className="mt-2 space-y-3">{children}</div>
    </details>
  );
}

function RemoveButton({ label, onClick }: { label: string; onClick: () => void }) {
  return (
    <button type="button" onClick={onClick} aria-label={label} className="grid size-11 shrink-0 place-items-center rounded-xl text-muted hover:text-critical">
      <Icon name="x" className="size-4" />
    </button>
  );
}
