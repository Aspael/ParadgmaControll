"use client";

import { useState } from "react";
import { usd } from "@/lib/ant";
import type { AntEstimate, AntEstimateParams } from "@/lib/types";
import { Icon } from "@/components/ui/Icon";
import { WithInfo } from "@/components/ui/Info";
import { Button, Message, Spinner } from "@/components/ui/primitives";
import { ErrorText, FIELD, Field, reason } from "./antUi";

const brl = (value: number) =>
  value.toLocaleString("pt-BR", { style: "currency", currency: "BRL", maximumFractionDigits: value < 1 ? 4 : 2 });
const count = (value: number) => value.toLocaleString("pt-BR");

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
        about="orçamento do Neurix"
        info={
          <>
            <p>O Neurix conta os tokens do prompt de cada tarefa e multiplica pelo preço do modelo e pelo número de chamadas.</p>
            <p>Se o worker já rodou neste plano, vale a média do que ele gastou de verdade. Modelos do Ollama rodam no PC e não custam nada.</p>
            <p>Em Personalizar você muda a conta ou vê quanto sairia em outro modelo. Isso não troca o modelo do plano.</p>
          </>
        }
      >
        <Button variant="outline" className="w-full" disabled={disabled || busy || bad} onClick={calculate}>
          {busy ? <Spinner /> : <Icon name="chart" className="size-4" />} {estimate ? "Calcular de novo" : "Calcular orçamento"}
        </Button>
      </WithInfo>
      {error && <ErrorText>{error}</ErrorText>}
      {estimate && (
        <div className="space-y-3 rounded-xl bg-surface-2 p-3 text-xs">
          <div role="status">
            <p className="text-sm font-semibold">
              ≈ {estimate.brl !== null ? `${brl(estimate.brl)} (${usd(estimate.usd)})` : usd(estimate.usd)}
              {estimate.unknown > 0 && estimate.unknown < estimate.tasks.length && " + o que falta"}
            </p>
            {estimate.simulated && <p className="text-muted">Simulação: todas as tarefas em {estimate.simulated}.</p>}
          </div>
          <ul className="space-y-2">
            {estimate.tasks.map((t) => (
              <li key={t.number} className="border-t border-border pt-2">
                <p className="flex justify-between gap-3 font-medium">
                  <span className="truncate">T{t.number} · {t.worker}{t.times > 1 && ` · ${t.times} vezes`}</span>
                  <span className="shrink-0 tabular-nums">{t.usd === null ? "?" : usd(t.usd * t.times)}</span>
                </p>
                <p className="break-words text-muted">{estimate.simulated ? "" : `${t.agent} · `}{t.model || "modelo padrão do programa"}</p>
                <p className="text-muted tabular-nums">
                  {t.basis === "neurix" && t.inputTokens !== null && t.outputTokens !== null
                    ? `${estimate.calls} × (${count(t.inputTokens)} de entrada + ${count(t.outputTokens)} de saída)`
                    : BASIS[t.basis]}
                  {t.inputPrice !== null && t.outputPrice !== null && ` · ${usd(t.inputPrice)} e ${usd(t.outputPrice)} por 1M`}
                </p>
              </li>
            ))}
          </ul>
          {estimate.unknown > 0 && (
            <Message tone="warning">
              {estimate.neurix ? "Onde há ?, o modelo não tem preço conhecido. Escolha um modelo em Personalizar para ter uma ideia." : "O Neurix não está disponível no PC, então faltam preços."}
            </Message>
          )}
          <details>
            <summary className="cursor-pointer font-medium text-accent">Personalizar a conta</summary>
            <div className="mt-3 space-y-3">
              <Field label="Comparar com o modelo">
                <select value={model} onChange={(e) => setModel(e.target.value)} className={FIELD}>
                  <option value="">O de cada worker</option>
                  {estimate.models.map((m) => (
                    <option key={m.id} value={m.id}>
                      {m.name} ({usd(m.inputPrice)} / {usd(m.outputPrice)})
                    </option>
                  ))}
                </select>
              </Field>
              <div className="grid grid-cols-2 gap-3">
                <Field label="Chamadas por tarefa">
                  <input value={calls} onChange={(e) => setCalls(e.target.value)} inputMode="numeric" placeholder="5" className={FIELD} />
                </Field>
                <Field label="Tokens por resposta">
                  <input value={output} onChange={(e) => setOutput(e.target.value)} inputMode="numeric" placeholder="800" className={FIELD} />
                </Field>
              </div>
              {bad && <ErrorText>Use de 1 a 100 chamadas e de 1 a 100.000 tokens.</ErrorText>}
              <Button className="w-full" disabled={disabled || busy || bad} onClick={calculate}>
                {busy ? <Spinner /> : "Recalcular"}
              </Button>
            </div>
          </details>
          <p className="leading-relaxed text-muted">
            É uma estimativa: tarefas que leem muitos arquivos custam mais.
            {estimate.usdBrl !== null && ` Dólar a ${estimate.usdBrl.toLocaleString("pt-BR", { style: "currency", currency: "BRL" })}`}
            {estimate.usdBrl !== null && (estimate.quotedAt ? ` em ${new Date(estimate.quotedAt).toLocaleDateString("pt-BR")}.` : ".")}
          </p>
        </div>
      )}
    </div>
  );
}

const BASIS = { neurix: "calculado pelo Neurix", session: "média do que este worker já gastou", local: "roda no PC, sem custo", unknown: "sem preço conhecido" } as const;
