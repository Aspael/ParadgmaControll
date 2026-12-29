"use client";

import { useState } from "react";
import type { ChangedFile } from "@/lib/types";
import { tr } from "@/lib/i18n";

export type Changes = {
  turn: number;
  total: number;
  commands: boolean;
  files: ChangedFile[];
  reverted: number[];
  failed: Record<number, string>;
};

const KIND: Record<ChangedFile["kind"], string> = { get created() { return tr("criado"); }, get modified() { return tr("alterado"); }, get deleted() { return tr("apagado"); } };
const count = (n: number) => `${n} ${n === 1 ? tr("arquivo") : tr("arquivos")}`;

/** O que uma resposta mudou, com a opção de reverter tudo ou só alguns arquivos. */
export function ChangesCard({
  changes,
  disabled,
  onRevert,
}: {
  changes: Changes;
  disabled: boolean;
  onRevert: (files: number[] | null) => Promise<void>;
}) {
  const [choosing, setChoosing] = useState(false);
  const [working, setWorking] = useState(false);
  const [skipped, setSkipped] = useState<number[]>([]);
  const pending = changes.files.map((f, i) => (f.can && !changes.reverted.includes(i) ? i : -1)).filter((i) => i >= 0);
  const chosen = pending.filter((i) => !skipped.includes(i));
  const hidden = changes.total - changes.files.length;
  // Nada desmarcado nem revertido: vale também para os que não couberam na lista.
  const all = skipped.length === 0 && changes.reverted.length === 0;

  async function revert() {
    setWorking(true);
    await onRevert(all ? null : chosen);
    setWorking(false);
    setChoosing(false);
  }

  return (
    <section aria-label={tr("Arquivos alterados")} className="rounded-xl border border-border p-3 text-xs">
      <div className="flex items-center justify-between gap-2">
        <p className="font-semibold">{tr("{0} nesta resposta", count(changes.total))}</p>
        {!choosing && pending.length > 0 && (
          <button
            type="button"
            onClick={() => setChoosing(true)}
            disabled={disabled}
            className="min-h-9 shrink-0 font-semibold text-accent disabled:opacity-50"
          >
            {tr("Reverter")}
          </button>
        )}
      </div>
      <ul className="mt-1 max-h-48 space-y-1 overflow-y-auto">
        {changes.files.map((file, i) => {
          const reverted = changes.reverted.includes(i);
          const reason = reverted ? null : (changes.failed[i] ?? (file.can ? null : tr("Não dá para reverter: sem cópia do conteúdo anterior.")));
          return (
            <li key={i}>
              <label className="flex items-start gap-2 py-0.5">
                {choosing && (
                  <input
                    type="checkbox"
                    checked={chosen.includes(i)}
                    disabled={working || !pending.includes(i)}
                    onChange={(e) => setSkipped((s) => (e.target.checked ? s.filter((x) => x !== i) : [...s, i]))}
                    className="mt-0.5 size-4 shrink-0 accent-accent"
                  />
                )}
                <span className="min-w-0">
                  <span className="font-mono break-all">{file.path}</span>
                  <span className="text-muted"> · {reverted ? tr("revertido") : KIND[file.kind]}</span>
                  {reason && <span className="block text-critical">{reason}</span>}
                </span>
              </label>
            </li>
          );
        })}
      </ul>
      {hidden > 0 && <p className="mt-1 text-muted">{tr("e mais {0}", count(hidden))}</p>}
      {changes.commands && <p className="mt-2 text-muted">{tr("A IA também rodou comandos. O que eles mudaram fora da pasta não aparece aqui.")}</p>}
      {choosing && (
        <div className="mt-3 space-y-2">
          <p className="leading-relaxed text-muted">
            {tr("Os arquivos voltam a ser como eram antes desta resposta, e os criados são apagados. Desmarque o que você mesmo mudou no PC enquanto a IA respondia.")}
          </p>
          <div className="grid grid-cols-2 gap-2">
            <button
              type="button"
              onClick={() => setChoosing(false)}
              disabled={working}
              className="min-h-11 rounded-xl border border-border font-semibold"
            >
              {tr("Cancelar")}
            </button>
            <button
              type="button"
              onClick={() => void revert()}
              disabled={working || disabled || chosen.length === 0}
              className="min-h-11 rounded-xl bg-critical font-semibold text-white disabled:opacity-50"
            >
              {working ? tr("Revertendo") : tr("Reverter {0}", count(all ? chosen.length + hidden : chosen.length))}
            </button>
          </div>
        </div>
      )}
    </section>
  );
}
