"use client";

import { useState, type FormEvent } from "react";
import { redeemAccess, requestAccess } from "@/lib/api";
import type { AccessStatus } from "@/lib/types";
import { Icon } from "@/components/ui/Icon";
import { Sheet } from "@/components/ui/Sheet";
import { Spinner } from "@/components/ui/primitives";

/**
 * Parear o aparelho com o PC para ver a tela, capturar e desligar:
 * 1. "Pedir acesso" avisa o PC.  2. O painel (Aparelhos › Gerar código) mostra o código.
 * 3. Digitado aqui, libera este aparelho por algumas horas ([access] hours).
 */
export function AccessSheet({
  status,
  onClose,
  onGranted,
}: {
  /** null = fechado. */
  status: AccessStatus | null;
  onClose: () => void;
  onGranted: (status: AccessStatus) => void;
}) {
  return (
    <Sheet open={status !== null} onClose={onClose} title="Parear com o PC">
      {status && <AccessForm status={status} onGranted={onGranted} />}
    </Sheet>
  );
}

export function AccessForm({ status, onGranted }: { status: AccessStatus; onGranted: (status: AccessStatus) => void }) {
  const [asked, setAsked] = useState(status.pending);
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function act(action: () => Promise<void>) {
    if (busy) return;
    setBusy(true);
    setError(null);
    try {
      await action();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Não foi possível falar com o PC.");
    } finally {
      setBusy(false);
    }
  }

  const ask = () =>
    act(async () => {
      await requestAccess();
      setCode("");
      setAsked(true);
    });

  const enter = (e: FormEvent) => {
    e.preventDefault();
    void act(async () => onGranted(await redeemAccess(code)));
  };

  return (
    <div className="space-y-3 pb-2">
      {!asked ? (
        <>
          <p className="text-sm leading-relaxed text-muted">
            Ver tela, Captura, Desligar, Agendar desligamento e o chat com a IA precisam de um código gerado no PC. Ele libera este aparelho
            por <span className="font-medium text-text">{status.hours} horas</span>.
          </p>
          <button
            type="button"
            onClick={ask}
            disabled={busy}
            className="flex min-h-11 w-full items-center justify-center gap-2 rounded-xl bg-accent text-sm font-semibold text-white hover:bg-accent-strong disabled:opacity-60"
          >
            {busy ? <Spinner className="size-4" /> : <Icon name="shield" className="size-4" />}
            Pedir acesso
          </button>
        </>
      ) : (
        <form onSubmit={enter} className="space-y-3">
          <div className="rounded-xl bg-accent/10 px-3 py-2.5 text-sm text-muted">
            <p className="font-semibold text-text">Pedido enviado ao PC.</p>
            <p className="mt-1">No PC, abra o painel do Paradgma › Aparelhos › Gerar código, ou rode:</p>
            <pre className="mt-2 overflow-x-auto rounded-lg bg-surface px-3 py-2 font-mono text-xs text-text">
              paradgma remote access authorize
            </pre>
            <p className="mt-2 text-xs">O código vale {status.codeMinutes} minutos, só uma vez e só neste aparelho.</p>
          </div>
          <label className="block text-xs font-medium text-muted" htmlFor="access-code">
            Código do PC
          </label>
          <input
            id="access-code"
            value={code}
            onChange={(e) => setCode(e.target.value.toUpperCase())}
            autoComplete="off"
            autoCapitalize="characters"
            spellCheck={false}
            maxLength={9}
            placeholder="ABCD 1234"
            className="min-h-12 w-full rounded-xl border border-border bg-surface px-3 text-center font-mono text-lg tracking-[0.3em] outline-none placeholder:text-muted/60 focus:border-accent"
          />
          <div className="grid grid-cols-2 gap-2">
            <button
              type="button"
              onClick={ask}
              disabled={busy}
              className="min-h-11 rounded-xl border border-border text-sm font-medium hover:bg-surface-2 disabled:opacity-60"
            >
              Pedir de novo
            </button>
            <button
              type="submit"
              disabled={busy || code.replace(/\s/g, "").length < 8}
              className="flex min-h-11 items-center justify-center gap-2 rounded-xl bg-accent text-sm font-semibold text-white hover:bg-accent-strong disabled:opacity-50"
            >
              {busy && <Spinner className="size-4" />}
              Parear
            </button>
          </div>
        </form>
      )}
      {error && (
        <p role="alert" className="rounded-xl bg-critical/10 px-3 py-2 text-sm text-critical">
          {error}
        </p>
      )}
    </div>
  );
}
