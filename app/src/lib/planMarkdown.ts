import { tr } from "./i18n";
// Lê um arquivo Markdown e preenche o formulário do modo Ant. Nada é enviado: roda no aparelho.
// Entende o plan.md do próprio Paradgma e qualquer outro .md: o que não reconhece vai para o objetivo.

export interface ImportedPlan {
  name: string;
  objective: string;
  libraries: string[];
  references: string[];
  /** after: os workers que precisam encerrar antes deste começar. */
  workers: { name: string; role: string; after: string[] }[];
  /** worker null = não dito no arquivo; depends começa em 1. */
  tasks: { title: string; worker: string | null; depends: number[] }[];
  /** null = não dito no arquivo. */
  repeat: number | null;
  endTime: string | null;
  /** O que não coube, para avisar a pessoa. */
  warnings: string[];
}

export const markdownExample = () => tr("# Site da loja\n\n## Objetivo\nCriar uma página simples com os produtos.\n\n## Workers\n- dev: programa em Python\n- revisor: confere o resultado (depois de: dev)\n\n## Execução\n- Repetir: 2\n- Terminar até: 18:00\n\n## Tarefas\n- [ ] T1 @dev: Criar a página\n- [ ] T2 @revisor: Testar no navegador (depende: T1)");

export const MAX_REPEAT = 100; // o mesmo limite do PC

/** Quem precisa encerrar antes deste worker, direta ou indiretamente. Traz o próprio se houver um ciclo. */
export function awaited<K extends string | number>(workers: ({ after: K[] } & ({ name: K } | { key: K }))[], id: K): Set<K> {
  const direct = new Map(workers.map((w) => ["key" in w ? w.key : w.name, w.after]));
  const found = new Set<K>();
  const queue = [...(direct.get(id) ?? [])];
  while (queue.length) {
    const other = queue.pop() as K;
    if (found.has(other)) continue;
    found.add(other);
    queue.push(...(direct.get(other) ?? []));
  }
  return found;
}

type Section = "objective" | "libraries" | "references" | "workers" | "execution" | "tasks";
const SECTIONS: [Section, RegExp][] = [
  ["objective", /^(objetivos?|objectives?|goals?)$/],
  ["libraries", /^(bibliotecas|librerias|libraries|dependencias|stack)$/],
  ["references", /^(referencias|references|links)$/],
  ["workers", /^(workers|agentes|agents|equipe|equipo|team)$/],
  ["execution", /^(execucao|ejecucion|execution|repeticao|repeticion|repeat|agenda|schedule)$/],
  ["tasks", /^(tarefas|tareas|tasks|to-?do|passos|steps|etapas)$/],
];
const HEADING = /^(#{1,6})\s+(.+?)\s*#*$/;
const ITEM = /^(\s*)(?:[-*+]|\d{1,3}[.)])\s+(.*)$/;
const CHECKBOX = /^\[[^\]]?\]\s+/;
const DEPENDS = /\s*\((?:depende|depends|depois|despu[eé]s)(?: de| on)?:?\s*([T\d,\s]+)\)\s*$/i;

const AFTER = /\s*\((?:depois|despu[eé]s|ap[oó]s|after)(?:\s+(?:de|do|da|of))?:?\s+([^()]+)\)\s*$/i;

const plain = (text: string) => text.normalize("NFKD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[:*_]/g, "").trim();
const oneLine = (text: string) => text.replace(/\s+/g, " ").trim();
const cut = (text: string, max: number, what: string, warnings: string[]) => {
  if (text.length <= max) return text;
  warnings.push(tr("{0} passou de {1} caracteres e foi cortado.", what, max));
  return text.slice(0, max);
};

export function parsePlanMarkdown(source: string, fileName: string, maxTasks: number): ImportedPlan {
  const warnings: string[] = [];
  const lines = source.replace(/^\uFEFF/, "").replace(/<!--[\s\S]*?-->/g, "").split(/\r?\n/);
  const found: Record<Section, string[]> = { objective: [], libraries: [], references: [], workers: [], execution: [], tasks: [] };
  let name = "";
  let section: Section = "objective";
  let fenced = false;
  for (const line of lines) {
    if (/^\s*(```|~~~)/.test(line)) fenced = !fenced;
    const heading = fenced ? null : HEADING.exec(line);
    if (!heading) {
      found[section].push(line);
      continue;
    }
    const known = SECTIONS.find(([, pattern]) => pattern.test(plain(heading[2])));
    if (known) section = known[0];
    else if (!name && heading[1].length === 1) {
      name = oneLine(heading[2]);
      section = "objective";
    } else {
      section = "objective"; // seção desconhecida: não se perde, vai junto do objetivo
      found.objective.push(heading[2]);
    }
  }

  // Sem uma seção de tarefas, valem as caixinhas "- [ ]" de qualquer lugar do texto.
  if (!found.tasks.length) {
    const box = (line: string) => CHECKBOX.test(ITEM.exec(line)?.[2] ?? "");
    found.tasks = found.objective.filter(box);
    found.objective = found.objective.filter((line) => !box(line));
  }

  const items = (section: Section) => found[section].flatMap((line) => oneLine((ITEM.exec(line)?.[2] ?? line).replace(CHECKBOX, "")) || []);
  const workers = items("workers").flatMap((line) => {
    const after = (AFTER.exec(line)?.[1] ?? "").split(/,|\s+e\s+|\s+y\s+|\s+and\s+/).map((n) => n.replace(/[@*`\s]/g, "")).filter(Boolean);
    const item = line.replace(AFTER, "");
    const [, who, role] = /^[@*_`]*([A-Za-z0-9_-]{1,30})[*_`]*(?:\s*[:–—-]\s*(.*))?$/.exec(item) ?? [];
    return who ? [{ name: who, role: (role ?? "").replace(/^[*_`\s]+/, "").slice(0, 300), after }] : [];
  }).filter((w, i, all) => all.findIndex((other) => other.name === w.name) === i).slice(0, 8);
  // A ordem entre eles: só nomes da lista, e ninguém espera por si mesmo.
  const wanted = workers.map((w) => w.after);
  workers.forEach((w) => (w.after = []));
  for (const [i, w] of workers.entries()) {
    for (const other of new Set(wanted[i])) {
      if (!workers.some((x) => x.name === other)) warnings.push(tr("{0} espera \"{1}\", que não está na lista de workers. Essa espera ficou de fora.", w.name, other));
      else if (other === w.name || awaited(workers, other).has(w.name)) warnings.push(tr("{0} e {1} esperariam um pelo outro. Essa espera ficou de fora.", w.name, other));
      else w.after.push(other);
    }
  }

  let repeat: number | null = null;
  let endTime: string | null = null;
  for (const line of items("execution")) {
    const text = plain(line.replace(/:/g, "h"));
    const times = /^(?:repetir|repeticoes|repeticiones|repeat|rodadas|rondas|rounds)\D*(\d{1,6})/.exec(text);
    const end = /^(?:terminar|termina|parar|ate|hasta|detener|end|until|stop|finish)\D*(\d{1,2})(?:h(\d{2}))?/.exec(text);
    if (times) {
      repeat = Math.min(Math.max(Number(times[1]), 1), MAX_REPEAT);
      if (repeat !== Number(times[1])) warnings.push(tr("As repetições vão de 1 a {0}: ficou {1}.", MAX_REPEAT, repeat));
    } else if (end && Number(end[1]) < 24 && Number(end[2] ?? 0) < 60) endTime = `${end[1].padStart(2, "0")}:${end[2] ?? "00"}`;
    else warnings.push(tr("Não entendi \"{0}\" na seção Execução.", line.slice(0, 60)));
  }

  const raw: string[] = [];
  let firstIndent = 0;
  for (const line of found.tasks) {
    const item = ITEM.exec(line);
    if (item && raw.length === 0) firstIndent = item[1].length;
    if (item && item[1].length <= firstIndent) raw.push(item[2]);
    else if (raw.length && line.trim()) raw[raw.length - 1] += `; ${oneLine(item?.[2].replace(CHECKBOX, "") ?? line)}`; // detalhe da tarefa de cima
  }
  if (raw.length > maxTasks) warnings.push(tr("O arquivo tem {0} tarefas; entraram as {1} primeiras.", raw.length, maxTasks));
  const numbers = new Map<number, number>(); // T do arquivo → posição na lista
  const tasks = raw.slice(0, maxTasks).flatMap((text, i) => {
    let title = text.replace(CHECKBOX, "");
    const depends = [...(DEPENDS.exec(title)?.[1] ?? "").matchAll(/\d+/g)].map((m) => Number(m[0]));
    title = title.replace(DEPENDS, "");
    const [, number, worker, rest] = /^(?:T(\d{1,3})[:.]?\s+)?(?:@([A-Za-z0-9_-]{1,30}):?\s+)?([\s\S]*)$/.exec(title) ?? [];
    numbers.set(number ? Number(number) : i + 1, i + 1);
    return [{ title: cut(oneLine(rest ?? title), 500, tr("A T{0}", i + 1), warnings), worker: worker ?? null, depends }];
  }).map((task, i) => ({
    ...task,
    depends: [...new Set(task.depends.flatMap((d) => numbers.get(d) ?? []))].filter((d) => d <= i).sort((a, b) => a - b),
  }));

  const references = items("references");
  if (references.length > 20) warnings.push(tr("Entraram só as 20 primeiras referências."));
  return {
    name: (name || oneLine(fileName.replace(/\.[^.]+$/, ""))).slice(0, 80),
    objective: cut(found.objective.join("\n").replace(/\n{3,}/g, "\n\n").trim(), 4000, tr("O objetivo"), warnings),
    libraries: items("libraries").flatMap((l) => l.split(",")).map((l) => l.trim()).filter(Boolean).slice(0, 30),
    references: references.slice(0, 20).map((r) => r.slice(0, 500)),
    workers, tasks, repeat, endTime, warnings,
  };
}
