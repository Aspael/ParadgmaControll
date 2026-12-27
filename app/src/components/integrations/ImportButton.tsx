"use client";

import { useEffect, useRef, useState } from "react";
import { MARKDOWN_EXAMPLE, parsePlanMarkdown, type ImportedPlan } from "@/lib/planMarkdown";
import { Icon } from "@/components/ui/Icon";
import { Sheet } from "@/components/ui/Sheet";
import { Button, Spinner, cn } from "@/components/ui/primitives";
import { ErrorText } from "./antUi";

const MAX_BYTES = 200_000;
const STEP_MS = 300; // cada linha do carregamento fica visível antes da próxima

const PARTS: [string, string][] = [
  ["# Título", "o nome do plano."],
  ["## Objetivo", "o que deve ficar pronto. É a única parte obrigatória."],
  ["## Workers", "um por linha, nome: o que faz. Com (depois de: nome), ele só começa quando o outro encerrar."],
  ["## Execução", "Repetir: quantas vezes. Terminar até: o horário."],
  ["## Tarefas", "uma por linha, com @worker. Com (depende: T1), ela espera a T1."],
];

/** "Importar Markdown": explica o formato, lê o arquivo escolhido e entrega o plano que está nele. */
export function ImportButton({ maxTasks, onImport, className }: {
  maxTasks: number;
  onImport: (plan: ImportedPlan) => void;
  className?: string;
}) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <Button variant="outline" icon="upload" className={className} onClick={() => setOpen(true)}>
        Importar Markdown
      </Button>
      <Sheet open={open} onClose={() => setOpen(false)} title="Importar Markdown" icon="upload">
        {open && (
          <Importer
            maxTasks={maxTasks}
            onImport={(plan) => {
              setOpen(false);
              onImport(plan);
            }}
          />
        )}
      </Sheet>
    </>
  );
}

function Importer({ maxTasks, onImport }: { maxTasks: number; onImport: (plan: ImportedPlan) => void }) {
  const input = useRef<HTMLInputElement>(null);
  const [error, setError] = useState<string | null>(null);
  const [found, setFound] = useState<{ file: string; plan: ImportedPlan } | null>(null);

  async function read(file: File) {
    setError(null);
    if (!/\.(md|markdown|txt)$/i.test(file.name)) return setError("Escolha um arquivo .md, .markdown ou .txt.");
    if (file.size > MAX_BYTES) return setError("Esse arquivo é grande demais. O limite é 200 KB.");
    try {
      const plan = parsePlanMarkdown(await file.text(), file.name, maxTasks);
      if (!plan.objective && !plan.tasks.length) return setError("Não achei texto nem tarefas nesse arquivo.");
      setFound({ file: file.name, plan });
    } catch {
      setError("Não foi possível ler esse arquivo.");
    }
  }

  if (found) return <Loading file={found.file} plan={found.plan} onDone={() => onImport(found.plan)} />;
  return (
    <div className="space-y-4 text-sm leading-relaxed">
      <p className="text-muted">Escreva o plano num arquivo .md como este e ele preenche o formulário. Você revê tudo antes de criar.</p>
      <pre className="overflow-x-auto rounded-xl bg-surface-2 p-3 text-xs whitespace-pre-wrap">{MARKDOWN_EXAMPLE}</pre>
      <dl className="space-y-2">
        {PARTS.map(([part, about]) => (
          <div key={part}>
            <dt className="inline font-semibold">{part}: </dt>
            <dd className="inline text-muted">{about}</dd>
          </div>
        ))}
      </dl>
      <p className="text-muted">Um .md em outro formato também serve: o texto vira o objetivo e as caixinhas - [ ] viram tarefas.</p>
      {error && <ErrorText>{error}</ErrorText>}
      <div className="sticky -bottom-5 -mb-5 grid grid-cols-2 gap-2 bg-surface pt-3 pb-5">
        <a
          href={`data:text/markdown;charset=utf-8,${encodeURIComponent(MARKDOWN_EXAMPLE)}`}
          download="plano.md"
          className="inline-flex min-h-11 items-center justify-center gap-2 rounded-xl border border-border px-2 text-sm font-semibold hover:bg-surface-2"
        >
          <Icon name="doc" className="size-4" /> Baixar modelo
        </a>
        <Button icon="folder" className="px-2" onClick={() => input.current?.click()}>
          Escolher arquivo
        </Button>
      </div>
      <input
        ref={input}
        type="file"
        accept=".md,.markdown,.txt,text/markdown,text/plain"
        hidden
        onChange={(e) => {
          const file = e.target.files?.[0];
          e.target.value = ""; // deixa escolher o mesmo arquivo de novo
          if (file) void read(file);
        }}
      />
    </div>
  );
}

const count = (n: number, one: string, many: string) => (n === 0 ? "não veio no arquivo" : `${n} ${n === 1 ? one : many}`);

/** Mostra o que está entrando no formulário. Fechar o pop-up no meio cancela. */
function Loading({ file, plan, onDone }: { file: string; plan: ImportedPlan; onDone: () => void }) {
  const [step, setStep] = useState(0);
  const done = useRef(onDone);
  const run = [plan.repeat && plan.repeat > 1 ? `${plan.repeat} vezes` : "", plan.endTime ? `até ${plan.endTime}` : ""].filter(Boolean).join(", ");
  const rows: [string, string][] = [
    ["Nome", plan.name],
    ["Objetivo", plan.objective ? plan.objective.split("\n")[0] : "não veio no arquivo"],
    ["Workers", count(plan.workers.length, "worker", "workers")],
    ["Tarefas", count(plan.tasks.length, "tarefa", "tarefas")],
    ...(run ? [["Execução", run] as [string, string]] : []),
  ];
  const last = rows.length;

  useEffect(() => {
    const timer = setTimeout(() => (step > last ? done.current() : setStep(step + 1)), STEP_MS);
    return () => clearTimeout(timer);
  }, [step, last]);

  return (
    <div className="space-y-4 py-2">
      <p role="status" className="flex items-center gap-2.5 text-base font-semibold">
        <Spinner className="size-5 text-accent" /> Importando o plano
      </p>
      <p className="truncate text-sm text-muted">{file}</p>
      <ul className="space-y-2.5 text-sm">
        {rows.map(([label, value], i) => (
          <li key={label} className={cn("flex items-center gap-2.5 transition-opacity", i >= step && "opacity-40")}>
            <Icon name={i < step ? "check" : "clock"} className={cn("size-4 shrink-0", i < step ? "text-ok" : "text-muted")} />
            <span className="w-20 shrink-0 font-medium">{label}</span>
            <span className="min-w-0 flex-1 truncate text-muted">{i < step ? value : ""}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}
