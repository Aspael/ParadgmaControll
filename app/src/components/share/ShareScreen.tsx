"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { getAccess } from "@/lib/api";
import { addAntTasks, createAntPlan, deleteAntPlan, getAntOptions, getAntPlan, listAntPlans, startAnt } from "@/lib/ant";
import { clearShared, readShared, sendFile, type Shared } from "@/lib/shared";
import type { AccessStatus, AntExecutorId, AntOptions, AntSummary } from "@/lib/types";
import { ErrorText, FIELD, Field, reason } from "@/components/integrations/antUi";
import { SessionSheet } from "@/components/integrations/SessionSheet";
import { AccessForm } from "@/components/tools/AccessSheet";
import { Icon } from "@/components/ui/Icon";
import { Button, Empty, Message, PageTitle, Skeleton, Spinner, cn } from "@/components/ui/primitives";
import { tr } from "@/lib/i18n";
import { useLanguage } from "@/lib/useLanguage";

const MAX_TITLE = 500; // os mesmos limites do PC, que confere de novo
const MAX_FILE = 25 * 1024 * 1024;
const NEW = "";

const size = (bytes: number) => (bytes < 1024 * 1024 ? `${Math.max(1, Math.round(bytes / 1024))} KB` : `${(bytes / 1024 / 1024).toFixed(1)} MB`);

/** O que veio de "Compartilhar › Paradgma" vira uma tarefa do modo Ant. Nada roda sem a pessoa tocar em Iniciar. */
export function ShareScreen() {
  useLanguage();
  const [shared, setShared] = useState<Shared | null | undefined>(undefined);
  const [access, setAccess] = useState<AccessStatus | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    Promise.all([readShared().catch(() => null), getAccess()])
      .then(([s, a]) => alive && (setShared(s), setAccess(a)))
      .catch((e) => alive && setError(reason(e)));
    return () => {
      alive = false;
    };
  }, []);

  let body;
  if (error) body = <ErrorText>{error}</ErrorText>;
  else if (shared === undefined || !access) body = <Skeleton className="h-64" />;
  else if (!shared)
    body = <Empty icon="upload">{tr("Nada compartilhado ainda. Em outro app, toque em Compartilhar e escolha o Paradgma. Se você acabou de fazer isso, tente mais uma vez.")}</Empty>;
  else if (access.grantedUntil === null) body = <AccessForm status={access} onGranted={setAccess} />;
  else body = <ShareForm shared={shared} />;

  return (
    <div className="mx-auto max-w-xl space-y-5">
      <PageTitle title={tr("Nova tarefa")} detail={tr("Com o que você compartilhou")} />
      {body}
    </div>
  );
}

function ShareForm({ shared }: { shared: Shared }) {
  const [text, setText] = useState(shared.text);
  const [files, setFiles] = useState(shared.files);
  const [options, setOptions] = useState<AntOptions | null>(null);
  const [plans, setPlans] = useState<AntSummary[]>([]);
  const [target, setTarget] = useState(NEW);
  const [agent, setAgent] = useState<AntExecutorId | "">("");
  const [model, setModel] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [created, setCreated] = useState<{ plan: string; name: string } | null>(null);
  const [panel, setPanel] = useState(false);

  useEffect(() => {
    let alive = true;
    Promise.all([getAntOptions(), listAntPlans()])
      .then(([o, p]) => {
        if (!alive) return;
        setOptions(o);
        setPlans(p.filter((plan) => plan.status !== "running" && plan.total < o.maxTasks));
        const first = o.executors.find((e) => e.ready && e.kind === "cli") ?? o.executors.find((e) => e.ready);
        if (first) choose(first.id, o);
      })
      .catch((e) => alive && setError(reason(e)));
    return () => {
      alive = false;
    };
  }, []);

  /** Os que não são programas exigem um modelo escolhido. */
  function choose(id: AntExecutorId, from: AntOptions) {
    const found = from.executors.find((e) => e.id === id);
    setAgent(id);
    setModel(found?.kind === "agent" ? (found.models[0] ?? "") : "");
  }

  const ready = options?.executors.filter((e) => e.ready) ?? [];
  const chosen = ready.find((e) => e.id === agent);
  const tooBig = files.some((f) => f.size > MAX_FILE);
  const order = text.trim();
  const canSend = !busy && !tooBig && order !== "" && (target !== NEW || agent !== "");

  async function submit(start: boolean) {
    setBusy(true);
    setError(null);
    let plan = target;
    try {
      const name = order.split("\n")[0].slice(0, 80).trim();
      if (plan === NEW) {
        if (!agent) return;
        // O plano nasce primeiro, porque os arquivos vão para a pasta dele. Lá só existem estes, então basta citar a pasta.
        const made = await createAntPlan({
          name, objective: order.slice(0, 4000), libraries: [], references: [], orchestrator: null, folder: "", level: "edit", budgetUsd: null, repeat: 1, endTime: "",
          workers: [{ name: "ant", role: "", executor: agent, model, area: "", after: [], mcps: null }],
          tasks: [{ title: taskTitle(order, files.length ? ["recebidos/"] : []), worker: "ant", depends: [] }],
        });
        plan = made.id;
        try {
          for (const file of files) await sendFile(plan, file);
        } catch (e) {
          await deleteAntPlan(plan).catch(() => undefined); // tentar de novo não deixa um plano pela metade
          throw e;
        }
      } else {
        const existing = await getAntPlan(plan);
        const paths = [];
        for (const file of files) paths.push(await sendFile(plan, file));
        await addAntTasks(plan, [{ title: taskTitle(order, paths), worker: existing.workers[0].name, depends: [] }]);
      }
      await clearShared();
      setCreated({ plan, name: plans.find((p) => p.id === plan)?.name ?? name });
      if (start) {
        await startAnt(plan);
        setPanel(true);
      }
    } catch (e) {
      setError(reason(e));
    } finally {
      setBusy(false);
    }
  }

  if (created)
    return (
      <div className="space-y-3">
        <Message tone="ok">{tr("Tarefa salva em “{0}”.", created.name)}</Message>
        {error && <ErrorText>{error}</ErrorText>}
        <Button icon="board" className="w-full" onClick={() => setPanel(true)}>
          {tr("Abrir painel ao vivo")}
        </Button>
        <Link href="/" className="flex min-h-11 items-center justify-center rounded-xl border border-border bg-surface text-sm font-semibold hover:border-accent hover:text-accent">
          {tr("Ir para o início")}
        </Link>
        <SessionSheet id={panel ? created.plan : null} onClose={() => setPanel(false)} />
      </div>
    );

  return (
    <div className="space-y-4">
      {files.length > 0 && (
        <ul className="space-y-2" aria-label={tr("Arquivos")}>
          {files.map((f, i) => (
            <li key={`${f.name}${i}`} className="flex items-center gap-3 rounded-xl bg-surface-2 py-1 pr-1 pl-3 text-sm">
              <Icon name={f.type.startsWith("image/") ? "camera" : "doc"} className="size-5 shrink-0 text-accent" />
              <span className="min-w-0 flex-1 truncate">{f.name}</span>
              <span className={cn("shrink-0 text-xs", f.size > MAX_FILE ? "text-critical" : "text-muted")}>{size(f.size)}</span>
              <button type="button" disabled={busy} onClick={() => setFiles(files.filter((_, n) => n !== i))} aria-label={tr("Tirar {0}", f.name)} className="grid size-11 place-items-center text-muted hover:text-critical">
                <Icon name="x" className="size-4" />
              </button>
            </li>
          ))}
        </ul>
      )}
      {tooBig && <Message tone="warning">{tr("Cada arquivo pode ter até 25 MB. Tire os maiores para continuar.")}</Message>}

      <Field label={tr("O que fazer com isso?")}>
        <textarea value={text} onChange={(e) => setText(e.target.value)} rows={5} maxLength={4000} placeholder={tr("Resuma este PDF em uma página")} className={cn(FIELD, "resize-y")} />
      </Field>

      <Field label={tr("Onde colocar")}>
        <select value={target} onChange={(e) => setTarget(e.target.value)} className={FIELD}>
          <option value={NEW}>{tr("Plano novo")}</option>
          {plans.map((p) => (
            <option key={p.id} value={p.id}>
              {p.name}
            </option>
          ))}
        </select>
      </Field>

      {target === NEW && options && ready.length === 0 && <Message tone="warning">{tr("Nenhuma IA pronta no PC. Instale uma ou abra o Ollama.")}</Message>}
      {target === NEW && options && ready.length > 0 && (
        <div className="grid grid-cols-2 gap-2">
          <Field label={tr("Quem faz")}>
            <select value={agent} onChange={(e) => choose(e.target.value as AntExecutorId, options)} className={FIELD}>
              {ready.map((e) => (
                <option key={e.id} value={e.id}>
                  {e.name}
                </option>
              ))}
            </select>
          </Field>
          <Field label={tr("Modelo")}>
            <select value={model} onChange={(e) => setModel(e.target.value)} className={FIELD}>
              {chosen?.kind === "cli" && <option value="">{tr("Padrão")}</option>}
              {chosen?.models.map((m) => (
                <option key={m} value={m}>
                  {m}
                </option>
              ))}
            </select>
          </Field>
        </div>
      )}
      {files.length > 0 && chosen?.kind === "agent" && target === NEW && (
        <Message tone="info">{tr("Esta IA só lê arquivos de texto. Para foto ou PDF, escolha um programa como o Claude Code.")}</Message>
      )}

      {error && <ErrorText>{error}</ErrorText>}
      <div className="grid grid-cols-2 gap-2">
        <Button variant="outline" disabled={!canSend} onClick={() => submit(false)}>
          {tr("Só salvar")}
        </Button>
        <Button icon="play" disabled={!canSend} onClick={() => submit(true)}>
          {busy ? <Spinner /> : tr("Salvar e iniciar")}
        </Button>
      </div>
      <p className="text-xs leading-relaxed text-muted">{tr("Ao iniciar, a IA trabalha no PC podendo alterar arquivos da pasta do plano.")}</p>
    </div>
  );
}

/** O pedido numa linha, com os arquivos no fim: o título é o que o worker recebe. */
function taskTitle(order: string, paths: string[]): string {
  const files = paths.length ? ` (${paths.join(", ")})` : "";
  return order.replace(/\s+/g, " ").slice(0, Math.max(0, MAX_TITLE - files.length)) + files.slice(0, MAX_TITLE);
}
