"use client";

import { useState } from "react";
import { usd } from "@/lib/ant";
import type { AntEstimate, AntEstimateParams } from "@/lib/types";
import { Icon } from "@/components/ui/Icon";
import { WithInfo } from "@/components/ui/Info";
import { Button, Message, Spinner } from "@/components/ui/primitives";
import { ErrorText, FIELD, Field, reason } from "./antUi";
import { locale, tr } from "@/lib/i18n";

const brl = (value: number) =>
  value.toLocaleString(locale(), { style: "currency", currency: "BRL", maximumFractionDigits: value < 1 ? 4 : 2 });
const count = (value: number) => value.toLocaleString(locale());

/** Orçamento do Neurix: o cálculo, o modelo de cada tarefa e os ajustes da conta. */
export function AntEstimateBox({ load, disabled }: { load: (params: AntEstimateParams) => Promise<AntEstimate>; disabled?: boolean }) {
  const [estimate, setEstimate] = useState<AntEstimate | null>(null);
  const [calls, setCalls] = useState("");
  const [output, setOutput] = useState("");
  const [model, setModel] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const number = (text: string, max: number) => (text.trim() === "" ? null : /^\d+$/.test(text.trim()) && +text >= 1 && +text <= max ? +text : NaN);
  const params = { calls: number(calls, 100), outputTokens: number(output, 100_000), model: model || null };
  const bad = Number.isNaN(params.calls) || Number.isNaN(params.outputTokens);

  async function calculate() {
    setBusy(true);
    setError(null);
    try {
      setEstimate(await load(params));
    } catch (e) {
      setError(reason(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-2">
      <WithInfo
        about={tr("orçamento do Neurix")}
        info={
          <>
            <p>{tr("O Neurix conta os tokens do prompt de cada tarefa e multiplica pelo preço do modelo e pelo número de chamadas.")}</p>
            <p>{tr("Se o worker já rodou neste plano, vale a média do que ele gastou de verdade. Modelos do Ollama rodam no PC e não custam nada.")}</p>
            <p>{tr("Em Personalizar você muda a conta ou vê quanto sairia em outro modelo. Isso não troca o modelo do plano.")}</p>
          </>
        }
      >
        <Button variant="outline" className="w-full" disabled={disabled || busy || bad} onClick={calculate}>
          {busy ? <Spinner /> : <Icon name="chart" className="size-4" />} {estimate ? tr("Calcular de novo") : tr("Calcular orçamento")}
        </Button>
      </WithInfo>
      {error && <ErrorText>{error}</ErrorText>}
      {estimate && (
        <div className="space-y-3 rounded-xl bg-surface-2 p-3 text-xs">
          <div role="status">
            <p className="text-sm font-semibold">
              ≈ {estimate.brl !== null ? `${brl(estimate.brl)} (${usd(estimate.usd)})` : usd(estimate.usd)}
              {estimate.unknown > 0 && estimate.unknown < estimate.tasks.length && tr(" + o que falta")}
            </p>
            {estimate.simulated && <p className="text-muted">{tr("Simulação: todas as tarefas em {0}.", estimate.simulated)}</p>}
          </div>
          <ul className="space-y-2">
            {estimate.tasks.map((t) => (
              <li key={t.number} className="border-t border-border pt-2">
                <p className="flex justify-between gap-3 font-medium">
                  <span className="truncate">T{t.number} · {t.worker}{t.times > 1 && tr(" · {0} vezes", t.times)}</span>
                  <span className="shrink-0 tabular-nums">{t.usd === null ? "?" : usd(t.usd * t.times)}</span>
                </p>
                <p className="break-words text-muted">{estimate.simulated ? "" : `${t.agent} · `}{t.model || tr("modelo padrão do programa")}</p>
                <p className="text-muted tabular-nums">
                  {t.basis === "neurix" && t.inputTokens !== null && t.outputTokens !== null
                    ? tr("{0} × ({1} de entrada + {2} de saída)", estimate.calls, count(t.inputTokens), count(t.outputTokens))
                    : BASIS[t.basis]}
                  {t.inputPrice !== null && t.outputPrice !== null && tr(" · {0} e {1} por 1M", usd(t.inputPrice), usd(t.outputPrice))}
                </p>
              </li>
            ))}
          </ul>
          {estimate.unknown > 0 && (
            <Message tone="warning">
              {estimate.neurix ? tr("Onde há ?, o modelo não tem preço conhecido. Escolha um modelo em Personalizar para ter uma ideia.") : tr("O Neurix não está disponível no PC, então faltam preços.")}
            </Message>
          )}
          <details>
            <summary className="cursor-pointer font-medium text-accent">{tr("Personalizar a conta")}</summary>
            <div className="mt-3 space-y-3">
              <Field label={tr("Comparar com o modelo")}>
                <select value={model} onChange={(e) => setModel(e.target.value)} className={FIELD}>
                  <option value="">{tr("O de cada worker")}</option>
                  {estimate.models.map((m) => (
                    <option key={m.id} value={m.id}>
                      {m.name} ({usd(m.inputPrice)} / {usd(m.outputPrice)})
                    </option>
                  ))}
                </select>
              </Field>
              <div className="grid grid-cols-2 gap-3">
                <Field label={tr("Chamadas por tarefa")}>
                  <input value={calls} onChange={(e) => setCalls(e.target.value)} inputMode="numeric" placeholder="5" className={FIELD} />
                </Field>
                <Field label={tr("Tokens por resposta")}>
                  <input value={output} onChange={(e) => setOutput(e.target.value)} inputMode="numeric" placeholder="800" className={FIELD} />
                </Field>
              </div>
              {bad && <ErrorText>{tr("Use de 1 a 100 chamadas e de 1 a 100.000 tokens.")}</ErrorText>}
              <Button className="w-full" disabled={disabled || busy || bad} onClick={calculate}>
                {busy ? <Spinner /> : tr("Recalcular")}
              </Button>
            </div>
          </details>
          <p className="leading-relaxed text-muted">
            {tr("É uma estimativa: tarefas que leem muitos arquivos custam mais.{0}{1}", estimate.usdBrl !== null && tr(" Dólar a {0}", estimate.usdBrl.toLocaleString(locale(), { style: "currency", currency: "BRL" })), estimate.usdBrl !== null && (estimate.quotedAt ? tr(" em {0}.", new Date(estimate.quotedAt).toLocaleDateString(locale())) : "."))}
          </p>
        </div>
      )}
    </div>
  );
}

const BASIS = { get neurix() { return tr("calculado pelo Neurix"); }, get session() { return tr("média do que este worker já gastou"); }, get local() { return tr("roda no PC, sem custo"); }, get unknown() { return tr("sem preço conhecido"); } } as const;
