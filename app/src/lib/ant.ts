// Modo Ant: chamadas à API e a simulação do modo demonstração.

import { locale, tr } from "./i18n";
import { request } from "./api";
import { demoMcpChoices } from "./mcps";
import { isDemoMode } from "./mode";
import { awaited } from "./planMarkdown";
import type {
  AntEntry, AntEstimate, AntEstimateParams, AntEvent, AntOptions, AntPlan, AntPlanChange, AntPlanInput, AntRun, AntSummary, AntTaskInput,
  SessionColumn, SessionPanel, SessionTask,
} from "./types";

export const usd = (value: number) =>
  value.toLocaleString(locale(), { style: "currency", currency: "USD", maximumFractionDigits: value < 1 ? 4 : 2 });

/** "às 18:00" ou "às 06:30 de amanhã", no relógio deste aparelho. */
export function endLabel(endsAt: string): string {
  const end = new Date(endsAt);
  const tomorrow = end.toDateString() !== new Date().toDateString();
  return tr("às {0}{1}", end.toLocaleTimeString(locale(), { hour: "2-digit", minute: "2-digit" }), tomorrow ? tr(" de amanhã") : "");
}

const wait = (ms = 400) => new Promise<void>((r) => setTimeout(r, ms));
const post = (body?: unknown): RequestInit => ({ method: "POST", body: body === undefined ? undefined : JSON.stringify(body) });

export async function getAntOptions(): Promise<AntOptions> {
  if (isDemoMode()) {
    await wait();
    return {
      executors: [
        { id: "ollama", name: "Ollama", kind: "agent", ready: true, reason: null, models: ["qwen3:4b"] },
        { id: "claude_code", name: "Claude Code", kind: "cli", ready: true, reason: null, models: ["modelo-a", "modelo-b"] },
        { id: "codex", name: "Codex", kind: "cli", ready: false, reason: tr("Não está instalado no PC."), models: [] },
      ],
      folders: [tr("Documentos")], levels: ["read", "edit", "commands"], mcps: demoMcpChoices(), maxTasks: 20,
    };
  }
  return request("/api/ant/options");
}

export async function listAntPlans(): Promise<AntSummary[]> {
  if (isDemoMode()) {
    await wait();
    return demo.map((p) => ({
      id: p.id, name: p.name, status: p.status, createdAt: new Date().toISOString(), repeat: p.repeat, round: p.round,
      total: p.tasks.length, done: p.tasks.filter((t) => t.status === "done").length,
    }));
  }
  return request("/api/ant/plans");
}

export async function suggestAntTasks(plan: AntPlanInput): Promise<AntTaskInput[]> {
  if (isDemoMode()) {
    await wait(900);
    const worker = plan.workers[0].name;
    return [
      { title: tr("Montar a estrutura do projeto"), worker, depends: [] },
      { title: tr("Escrever a primeira versão"), worker, depends: [1] },
      { title: tr("Revisar o resultado"), worker: plan.workers.at(-1)?.name ?? worker, depends: [2] },
    ];
  }
  return request("/api/ant/suggest", post(plan));
}

function demoEstimate(numbers: number[], worker: string, times: number, params: AntEstimateParams): AntEstimate {
  const calls = params.calls ?? 5;
  const outputTokens = params.outputTokens ?? 800;
  const each = (calls * (1200 * 1 + outputTokens * 5)) / 1_000_000;
  return {
    tasks: numbers.map((number) => ({
      number, times, worker, agent: "Claude Code", model: params.model ?? "modelo-a", usd: each, brl: each * 5.5, basis: "neurix",
      inputTokens: 1200, outputTokens, inputPrice: 1, outputPrice: 5,
    })),
    usd: each * numbers.length * times, brl: each * 5.5 * numbers.length * times, unknown: 0, neurix: true, calls, outputTokens,
    simulated: params.model, usdBrl: 5.5, quotedAt: null,
    models: [{ id: "modelo-a", name: tr("Modelo A"), inputPrice: 1, outputPrice: 5 }, { id: "modelo-b", name: tr("Modelo B"), inputPrice: 1, outputPrice: 5 }],
  };
}

/** Antes de criar, pelo formulário; depois, pelo plano salvo (usa o gasto das sessões anteriores). */
export async function estimateAnt(plan: AntPlanInput | string, params: AntEstimateParams): Promise<AntEstimate> {
  if (isDemoMode()) {
    await wait(700);
    const { tasks, repeat } = typeof plan === "string" ? findDemo(plan) : plan;
    return demoEstimate(tasks.map((_, i) => i + 1), tasks[0]?.worker ?? "", repeat, params);
  }
  const query = new URLSearchParams(Object.entries(params).flatMap(([key, value]) => (value === null ? [] : [[key, String(value)]])));
  return typeof plan === "string" ? request(`/api/ant/plans/${plan}/estimate?${query}`) : request(`/api/ant/estimate?${query}`, post(plan));
}

/** Troca a permissão, as repetições ou o horário de um plano parado. */
export async function changeAntPlan(id: string, change: AntPlanChange): Promise<AntPlan> {
  if (isDemoMode()) {
    await wait();
    const plan = Object.assign(findDemo(id), change);
    plan.endsAt = nextTime(plan.endTime);
    if (plan.tasks.every((t) => t.status === "done")) plan.status = plan.round < plan.repeat ? "stopped" : "done";
    return structuredClone(plan);
  }
  return request(`/api/ant/plans/${id}`, { method: "PATCH", body: JSON.stringify(change) });
}

/** O orquestrador propõe tarefas a mais para um plano salvo. Só entram com addAntTasks. */
export async function reviewAntPlan(id: string, text: string): Promise<AntTaskInput[]> {
  if (isDemoMode()) {
    await wait(900);
    const plan = findDemo(id);
    return [{ title: text.trim() || tr("Conferir se o objetivo foi cumprido"), worker: plan.workers[0].name, depends: [plan.tasks.length] }];
  }
  return request(`/api/ant/plans/${id}/suggest`, post({ request: text }));
}

export async function addAntTasks(id: string, tasks: AntTaskInput[]): Promise<AntPlan> {
  if (isDemoMode()) {
    await wait();
    const plan = findDemo(id);
    for (const t of tasks) plan.tasks.push({ ...t, number: plan.tasks.length + 1, status: "pending", reason: "" });
    if (plan.status === "done") plan.status = "stopped";
    return structuredClone(plan);
  }
  return request(`/api/ant/plans/${id}/tasks`, post({ tasks }));
}

export async function createAntPlan(plan: AntPlanInput): Promise<AntPlan> {
  if (isDemoMode()) {
    await wait();
    const id = `demo${demo.length + 1}`;
    const { references, ...saved } = plan;
    demo.unshift({
      ...saved, id, status: "draft", session: 0, round: 1, endsAt: nextTime(plan.endTime), runs: [], events: [], spentUsd: 0, totalUsd: 0, unpriced: false, levels: ["read", "edit", "commands"],
      entries: references.map((text, i) => ({
        number: i + 1, kind: "referencia", author: tr("você"), task: null, title: text, content: text, basedOn: [], createdAt: new Date().toISOString(),
      })),
      boardFolder: `Paradgma Ant/plano-${id}`, tasks: plan.tasks.map((t, i) => ({ ...t, number: i + 1, status: "pending", reason: "" })),
    });
    return structuredClone(demo[0]);
  }
  return request("/api/ant/plans", post(plan));
}

export async function getAntPlan(id: string): Promise<AntPlan> {
  if (isDemoMode()) return wait(150).then(() => structuredClone(findDemo(id)));
  return request(`/api/ant/plans/${id}`);
}

export async function startAnt(id: string): Promise<AntPlan> {
  if (isDemoMode()) {
    void runDemo(findDemo(id));
    return structuredClone(findDemo(id));
  }
  return request(`/api/ant/plans/${id}/start`, post());
}

export async function stopAnt(id: string): Promise<void> {
  if (isDemoMode()) {
    findDemo(id).status = "stopped";
    return;
  }
  return request(`/api/ant/plans/${id}/stop`, post());
}

export async function deleteAntPlan(id: string): Promise<void> {
  if (isDemoMode()) {
    demo.splice(demo.indexOf(findDemo(id)), 1);
    return;
  }
  return request(`/api/ant/plans/${id}`, { method: "DELETE" });
}

// --- Painel da sessão (/api/sessions) ---

export async function getActiveSession(): Promise<SessionPanel | null> {
  if (isDemoMode()) {
    const plan = demo.find((p) => p.status === "running");
    return plan ? demoPanel(plan) : null;
  }
  return request("/api/sessions/active");
}

export async function getSessionPanel(id: string): Promise<SessionPanel> {
  if (isDemoMode()) return demoPanel(findDemo(id));
  return request(`/api/sessions/${id}/painel`);
}

export async function getSessionRuns(id: string): Promise<AntRun[]> {
  if (isDemoMode()) return findDemo(id).runs.toReversed();
  return request(`/api/sessions/${id}/runs`);
}

export async function decideApproval(id: string, task: number, approved: boolean): Promise<void> {
  if (isDemoMode()) {
    const found = findDemo(id).tasks.find((t) => t.number === task);
    if (found) Object.assign(found, approved ? { status: "pending", approval: false } : { status: "blocked", reason: tr("precisa de aprovação: você recusou") });
    return;
  }
  return request(`/api/sessions/${id}/tasks/${task}/approval`, { method: "POST", body: JSON.stringify({ approved }) });
}

const EVENT_KINDS = ["log", "task.update", "approval.request", "session.update"] as const;

/** Eventos ao vivo (SSE): primeiro os guardados, depois os novos. `onChange` avisa que o resumo mudou. */
export function watchSession(id: string, onEvent: (event: AntEvent) => void, onChange: () => void, onLive: (live: boolean) => void): () => void {
  let last = 0;
  const receive = (event: AntEvent) => {
    if (event.id <= last) return;
    last = event.id;
    onEvent(event);
    onChange();
  };
  if (isDemoMode()) {
    const timer = setInterval(() => {
      demo.find((p) => p.id === id)?.events.forEach(receive);
      onChange();
    }, 700);
    onLive(true);
    return () => clearInterval(timer);
  }
  let source: EventSource;
  let retry: ReturnType<typeof setTimeout>;
  const open = () => {
    source = new EventSource(`/api/sessions/${id}/events?after=${last}`);
    source.onopen = () => {
      onLive(true);
      onChange();
    };
    source.onerror = () => {
      onLive(false);
      // Queda de rede: o navegador reabre sozinho. Resposta de erro: ele desiste, então tentamos de novo.
      if (source.readyState === EventSource.CLOSED) retry = setTimeout(open, 5000);
    };
    for (const kind of EVENT_KINDS) source.addEventListener(kind, (e) => receive(JSON.parse(e.data) as AntEvent));
    source.addEventListener("progress", onChange);
  };
  open();
  return () => {
    clearTimeout(retry);
    source.close();
  };
}

// Demonstração: nada é enviado ao PC.
const demo: AntPlan[] = [];

function nextTime(time: string): string | null {
  if (!time) return null;
  const end = new Date();
  end.setHours(Number(time.slice(0, 2)), Number(time.slice(3)), 0, 0);
  if (end <= new Date()) end.setDate(end.getDate() + 1);
  return end.toISOString();
}

/** Os workers que este espera e que ainda têm tarefa por fazer. */
function demoWaiting(plan: AntPlan, worker: string): string[] {
  const before = awaited(plan.workers, worker);
  return plan.workers.map((w) => w.name).filter((name) => before.has(name) && plan.tasks.some((t) => t.worker === name && t.status !== "done"));
}

function findDemo(id: string): AntPlan {
  const found = demo.find((p) => p.id === id);
  if (!found) throw new Error(tr("Plano não encontrado."));
  return found;
}

function demoPanel(plan: AntPlan): SessionPanel {
  const done = new Set(plan.tasks.filter((t) => t.status === "done").map((t) => t.number));
  const sum = (runs: AntRun[]) => (runs.length ? runs.reduce((total, r) => total + (r.costUsd ?? 0), 0) : null);
  const tasks: SessionTask[] = plan.tasks.map((t) => {
    const missing = t.depends.filter((d) => !done.has(d));
    const waiting = demoWaiting(plan, t.worker);
    const runs = plan.runs.filter((r) => r.number === t.number);
    const column: SessionColumn =
      t.status === "done" ? "feito" : t.status === "running" ? "executando" : t.status === "approval" ? "aprovacao"
      : t.status === "pending" && !missing.length && !waiting.length ? "livre" : "bloqueado";
    const reason = t.reason || (column !== "bloqueado" ? "" : missing.length ? tr("precisa de {0}", missing.map((d) => `T${d}`).join(", ")) : tr("espera {0} encerrar", waiting.join(tr(" e "))));
    return { number: t.number, title: t.title, worker: t.worker, column, reason, attempts: runs.filter((r) => r.round === plan.round).length, costUsd: sum(runs) };
  });
  const count = (column: SessionColumn) => tasks.filter((t) => t.column === column).length;
  return {
    id: plan.id, name: plan.name, status: plan.status, session: plan.session,
    repeat: plan.repeat, round: plan.round, endTime: plan.endTime, endsAt: plan.endsAt, lastEvent: plan.events.length, runs: plan.runs.length,
    progress: { done: done.size, total: tasks.length, percent: Math.round((100 * done.size) / tasks.length) },
    cost: { sessionUsd: plan.spentUsd, totalUsd: plan.totalUsd, budgetUsd: plan.budgetUsd, unpriced: false },
    tokens: { input: plan.runs.length * 1200, output: plan.runs.length * 300 },
    columns: { livre: count("livre"), executando: count("executando"), aprovacao: count("aprovacao"), bloqueado: count("bloqueado"), feito: count("feito") },
    tasks,
    agents: plan.workers.map((w) => {
      const now = tasks.find((t) => t.worker === w.name && (t.column === "executando" || t.column === "aprovacao"));
      const runs = plan.runs.filter((r) => r.worker === w.name);
      return {
        worker: w.name, agent: w.executor, model: w.model, task: now?.number ?? null, state: now?.column ?? "parado",
        doing: now ? `T${now.number} · ${now.title}` : tr("Na fila"), runs: runs.length, costUsd: sum(runs),
      };
    }),
    models: [...new Set(plan.runs.map((r) => `${r.executor}|${r.model}`))].map((key) => {
      const [agent, model] = key.split("|");
      const runs = plan.runs.filter((r) => r.executor === agent && r.model === model);
      return {
        agent, model, runs: runs.length, running: runs.some((r) => r.status === "running"),
        inputTokens: runs.length * 1200, outputTokens: runs.length * 300, costUsd: sum(runs), unpriced: false,
      };
    }),
    neurix: { estimateUsd: 0.02 * (tasks.length - done.size) },
  };
}

async function runDemo(plan: AntPlan) {
  const log = (text: string, kind: AntEvent["kind"] = "log", task: number | null = null) =>
    plan.events.push({ id: plan.events.length + 1, kind, task, status: null, text, createdAt: new Date().toISOString() });
  const publish = (entry: Pick<AntEntry, "kind" | "author" | "task" | "title" | "content" | "basedOn">) =>
    plan.entries.push({ ...entry, number: plan.entries.length + 1, createdAt: new Date().toISOString() });
  plan.status = "running";
  plan.session += 1;
  plan.spentUsd = 0;
  log(tr("Sessão {0} iniciada", plan.session), "session.update");
  plan.endsAt = nextTime(plan.endTime);
  const kinds = ["dado", "padrao", "conclusao"] as const;
  const approvals = plan.tasks.map((t) => t.approval);
  for (;;) {
    const done = new Set(plan.tasks.filter((t) => t.status === "done").map((t) => t.number));
    const task = plan.tasks.find((t) => t.status === "pending" && t.depends.every((d) => done.has(d)) && !demoWaiting(plan, t.worker).length);
    if (!task) {
      if (done.size < plan.tasks.length || plan.round >= plan.repeat) break;
      plan.round += 1;
      plan.tasks.forEach((t, i) => Object.assign(t, { status: "pending", approval: approvals[i] }));
      log(tr("Rodada {0} de {1} iniciada", plan.round, plan.repeat), "session.update");
      continue;
    }
    if (plan.endsAt && new Date(plan.endsAt) <= new Date()) {
      plan.status = "time";
      log(tr("Sessão parada: chegou o horário de terminar ({0})", plan.endTime), "session.update");
      return;
    }
    if (task.approval) {
      task.status = "approval";
      log(tr("T{0} espera a sua aprovação: {1}", task.number, task.title), "approval.request", task.number);
      while ((task.status as string) === "approval" && plan.status === "running") await wait(300);
      if ((task.status as string) === "blocked") continue;
    }
    if (plan.status !== "running") return;
    task.status = "running";
    log(`T${task.number} → ${task.worker}`, "task.update", task.number);
    const worker = plan.workers.find((w) => w.name === task.worker) ?? plan.workers[0];
    const run: AntRun = {
      id: plan.runs.length + 1, number: task.number, attempt: plan.runs.filter((r) => r.number === task.number && r.round === plan.round).length + 1, round: plan.round, session: plan.session,
      worker: worker.name, executor: worker.executor, model: worker.model, status: "running", text: "",
      inputTokens: 1200, outputTokens: 300, costUsd: 0.02, startedAt: new Date().toISOString(), finishedAt: null,
    };
    plan.runs.push(run);
    await wait(2500);
    if (plan.status !== "running") {
      task.status = "pending";
      Object.assign(run, { status: "stopped", finishedAt: new Date().toISOString() });
      return;
    }
    task.status = "done";
    Object.assign(run, { status: "done", text: tr("Modo demonstração: nada foi enviado ao PC."), finishedAt: new Date().toISOString() });
    const last = plan.entries.findLast((e) => e.task !== null);
    publish({
      kind: kinds[Math.min(task.number, 3) - 1], author: task.worker, task: task.number, title: tr("Exemplo da T{0}", task.number),
      content: tr("Modo demonstração: uma descoberta publicada no quadro."), basedOn: last ? [last.number] : [],
    });
    plan.spentUsd += 0.02;
    plan.totalUsd += 0.02;
    log(tr("T{0} pronta", task.number), "task.update", task.number);
  }
  const finished = plan.tasks.every((t) => t.status === "done");
  plan.status = finished ? "done" : "failed";
  log(finished ? tr("Plano concluído") : tr("Sessão encerrada com tarefas por fazer"), "session.update");
}
