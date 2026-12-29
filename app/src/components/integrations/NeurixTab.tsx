"use client";

import { useEffect, useState, type FormEvent, type ReactNode } from "react";
import { getNeurixCost, getNeurixHardware, getNeurixStatus, optimizeWithNeurix } from "@/lib/api";
import type { NeurixCost, NeurixHardware, NeurixOptimized, NeurixStatus } from "@/lib/types";
import { ErrorText } from "./antUi";
import { Badge, Button, Skeleton, Spinner, cn } from "@/components/ui/primitives";
import { locale, tr } from "@/lib/i18n";

const MAX_TEXT = 20_000;
const VIEWS = [
  { id: "cost", get label() { return tr("Custo"); } },
  { id: "optimize", get label() { return tr("Otimizar"); } },
  { id: "pc", get label() { return tr("Meu PC"); } },
] as const;
type View = (typeof VIEWS)[number]["id"];

const ISSUES: Record<string, string> = {
  get prettyJson() { return tr("JSON com recuo"); },
  get trailingSpaces() { return tr("Espaços no fim da linha"); },
  get multiSpaces() { return tr("Espaços repetidos"); },
  get blankLines() { return tr("Linhas em branco a mais"); },
  get indentation() { return tr("Recuo no texto"); },
  get invisible() { return tr("Caracteres invisíveis"); },
  get duplicateLines() { return tr("Linhas repetidas"); },
};

const number = (n: number) => n.toLocaleString(locale());
const money = (value: number, currency: "BRL" | "USD") =>
  value.toLocaleString(locale(), { style: "currency", currency, maximumFractionDigits: value < 1 ? 4 : 2 });

/** Guarda resultado, espera e erro de uma consulta ao Neurix. */
function useQuery<T>() {
  const [data, setData] = useState<T | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function run(query: () => Promise<T>) {
    setBusy(true);
    setError(null);
    try {
      setData(await query());
    } catch (err) {
      setData(null);
      setError(err instanceof Error ? err.message : tr("Não foi possível falar com o PC."));
    } finally {
      setBusy(false);
    }
  }
  return { data, busy, error, run };
}

/** Aba "Neurix": tokens, custo e hardware, calculados no PC pelo pacote aspael-neurix. */
export function NeurixTab() {
  const [status, setStatus] = useState<NeurixStatus | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [view, setView] = useState<View>("cost");
  const [text, setText] = useState("");

  useEffect(() => {
    let cancelled = false;
    getNeurixStatus()
      .then((s) => !cancelled && setStatus(s))
      .catch(() => !cancelled && setError(tr("Não foi possível falar com o PC.")));
    return () => {
      cancelled = true;
    };
  }, []);

  if (error) return <ErrorText>{error}</ErrorText>;
  if (!status) return <Skeleton className="h-40" />;
  if (!status.available) return <p className="rounded-xl bg-surface-2 p-3 text-sm leading-relaxed text-muted">{status.reason}</p>;

  return (
    <div className="space-y-4">
      <p className="text-sm leading-relaxed text-muted">
        {tr("Quantos tokens, quanto custa e o que roda no seu PC. O texto é calculado no próprio PC.")}
      </p>
      <div className="flex gap-2" role="group" aria-label={tr("Ferramentas do Neurix")}>
        {VIEWS.map((v) => (
          <button
            key={v.id}
            type="button"
            aria-pressed={view === v.id}
            onClick={() => setView(v.id)}
            className={cn(
              "min-h-10 rounded-xl border px-3 text-sm font-medium transition-colors",
              view === v.id ? "border-accent bg-accent/10 text-accent" : "border-border text-muted hover:text-text",
            )}
          >
            {v.label}
          </button>
        ))}
      </div>
      {view === "cost" && <CostView text={text} onText={setText} />}
      {view === "optimize" && <OptimizeView text={text} onText={setText} />}
      {view === "pc" && <PcView />}
      {status.version && <p className="text-xs text-muted">Neurix v{status.version}</p>}
    </div>
  );
}

type TextProps = { text: string; onText: (text: string) => void };

function CostView({ text, onText }: TextProps) {
  const [output, setOutput] = useState("300");
  const [calls, setCalls] = useState("1");
  const { data, busy, error, run } = useQuery<NeurixCost[]>();
  const cheapest = data?.findIndex((m) => m.fits) ?? -1;
  const valid = text.trim() && inRange(output, 0, 100_000) && inRange(calls, 1, 1_000_000);

  function submit(e: FormEvent) {
    e.preventDefault();
    void run(() => getNeurixCost(text, Number(output), Number(calls)));
  }

  return (
    <form onSubmit={submit} className="space-y-3">
      <TextField text={text} onText={onText} />
      <div className="grid grid-cols-2 gap-3">
        <NumberField label={tr("Tokens da resposta")} value={output} onChange={setOutput} />
        <NumberField label={tr("Número de chamadas")} value={calls} onChange={setCalls} />
      </div>
      <Button type="submit" icon="coin" className="w-full" disabled={busy || !valid}>
        {busy ? <Spinner /> : tr("Calcular custo")}
      </Button>
      {error && <ErrorText>{error}</ErrorText>}
      {data && !busy && (
        <>
          <ul className="space-y-2">
            {data.map((m, i) => (
              <li key={m.id} className="flex items-center gap-3 rounded-xl bg-surface-2 p-3">
                <div className="min-w-0 flex-1">
                  <p className="flex flex-wrap items-center gap-2 text-sm font-medium">
                    {m.name}
                    {i === cheapest && <Badge className="border-ok/40 text-ok">{tr("mais barato")}</Badge>}
                    {!m.fits && <Badge className="border-critical/40 text-critical">{tr("não cabe")}</Badge>}
                  </p>
                  <p className="text-xs text-muted">
                    {tr("{0}{1} tokens de entrada", m.exact ? "" : "≈ ", number(m.inputTokens))}
                  </p>
                </div>
                <div className="shrink-0 text-right tabular-nums">
                  <p className="text-sm font-semibold">{m.total.brl !== null ? money(m.total.brl, "BRL") : money(m.total.usd, "USD")}</p>
                  {m.total.brl !== null && <p className="text-xs text-muted">{money(m.total.usd, "USD")}</p>}
                </div>
              </li>
            ))}
          </ul>
          <p className="text-xs leading-snug text-muted">{tr("≈ é uma estimativa: esses provedores não publicam como contam os tokens.")}</p>
        </>
      )}
    </form>
  );
}

function OptimizeView({ text, onText }: TextProps) {
  const { data, busy, error, run } = useQuery<NeurixOptimized>();

  function submit(e: FormEvent) {
    e.preventDefault();
    void run(() => optimizeWithNeurix(text));
  }

  return (
    <form onSubmit={submit} className="space-y-3">
      <TextField text={text} onText={onText} />
      <Button type="submit" className="w-full" disabled={busy || !text.trim()}>
        {busy ? <Spinner /> : tr("Encontrar tokens desperdiçados")}
      </Button>
      {error && <ErrorText>{error}</ErrorText>}
      {data && !busy && (
        <div className="space-y-3 rounded-xl bg-surface-2 p-3">
          <p className="text-sm font-medium">
            {number(data.originalTokens)} → {number(data.optimizedTokens)} tokens
            <span className="ml-2 text-ok">−{number(data.savedPct)}%</span>
          </p>
          {data.issues.length === 0 && <p className="text-xs text-muted">{tr("Nada a cortar: o texto já está enxuto.")}</p>}
          <ul className="space-y-1 text-xs text-muted">
            {data.issues.map((i) => (
              <li key={i.kind} className="flex justify-between gap-3">
                <span>{ISSUES[i.kind] ?? tr("Outro desperdício")}</span>
                <span className="tabular-nums">{i.applied ? `−${number(i.tokensSaved)} tokens` : tr("só aviso")}</span>
              </li>
            ))}
          </ul>
          {data.issues.some((i) => i.applied) && (
            <>
              <pre className="max-h-40 overflow-auto rounded-lg bg-surface p-3 text-xs break-words whitespace-pre-wrap">{data.text}</pre>
              <Button variant="outline" className="w-full" onClick={() => onText(data.text)}>
                {tr("Usar este texto")}
              </Button>
            </>
          )}
        </div>
      )}
    </form>
  );
}

function PcView() {
  const { data, busy, error, run } = useQuery<NeurixHardware>();
  return (
    <div className="space-y-3">
      <Button icon="cpu" className="w-full" disabled={busy} onClick={() => run(getNeurixHardware)}>
        {busy ? <Spinner /> : tr("Analisar meu PC")}
      </Button>
      {error && <ErrorText>{error}</ErrorText>}
      {data && !busy && (
        <dl className="space-y-3 rounded-xl bg-surface-2 p-3 text-sm">
          <Row label={tr("Processador")}>{data.cpu ?? tr("Não identificado")}</Row>
          <Row label={tr("Memória RAM")}>{data.ramGb !== null ? `${number(data.ramGb)} GB` : tr("Não identificada")}</Row>
          <Row label={tr("Placa de vídeo")}>
            {data.gpus.length
              ? data.gpus
                  .map((g) => `${g.name ?? "GPU"}${g.vramGb !== null ? ` · ${number(g.vramGb)} GB` : ""}${g.integrated ? " (integrada)" : ""}`)
                  .join(", ")
              : tr("Nenhuma encontrada")}
          </Row>
          <Row label={tr("Maior modelo que roda bem")}>
            {data.bestModel ?? tr("Nenhum na placa de vídeo. Modelos pequenos rodam no processador, mais devagar.")}
          </Row>
          <Row label={tr("Modelos instalados (Ollama e LM Studio)")}>
            {data.installedModels.length ? data.installedModels.join(", ") : tr("Nenhum")}
          </Row>
        </dl>
      )}
    </div>
  );
}

function Row({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div>
      <dt className="text-xs text-muted">{label}</dt>
      <dd className="font-medium break-words">{children}</dd>
    </div>
  );
}

function inRange(value: string, min: number, max: number) {
  return /^\d+$/.test(value) && Number(value) >= min && Number(value) <= max;
}

const FIELD = "w-full rounded-xl border border-border bg-surface px-4 py-3 text-base outline-none focus:border-accent";

function TextField({ text, onText }: TextProps) {
  return (
    <label className="block space-y-1.5 text-sm font-medium">
      <span className="block">{tr("Texto ou prompt")}</span>
      <textarea
        value={text}
        onChange={(e) => onText(e.target.value)}
        rows={4}
        maxLength={MAX_TEXT}
        placeholder={tr("Cole aqui o texto que você enviaria à IA")}
        className={cn(FIELD, "resize-y")}
      />
    </label>
  );
}

function NumberField({ label, value, onChange }: { label: string; value: string; onChange: (value: string) => void }) {
  return (
    <label className="block space-y-1.5 text-sm font-medium">
      <span className="block">{label}</span>
      <input value={value} onChange={(e) => onChange(e.target.value.replace(/\D/g, ""))} inputMode="numeric" maxLength={7} className={FIELD} />
    </label>
  );
}
