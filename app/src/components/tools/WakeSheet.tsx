"use client";

import { useEffect, useState, type FormEvent } from "react";
import { getWakeUrl, removeWakeUrl, saveWakeUrl } from "@/lib/api";
import { Sheet } from "@/components/ui/Sheet";
import { Skeleton } from "@/components/ui/primitives";

/** Com o PC desligado a API não responde: o celular abre direto o endereço do equipamento da pessoa. */
export function WakeSheet({ open, onClose }: { open: boolean; onClose: () => void }) {
  return (
    <Sheet open={open} onClose={onClose} title="Ligar computador">
      {open && <WakePanel />}
    </Sheet>
  );
}

function WakePanel() {
  const [url, setUrl] = useState<string | null | undefined>(undefined);
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    getWakeUrl()
      .then((u) => alive && setUrl(u))
      .catch(() => alive && setError("O PC não respondeu e este celular ainda não tem o endereço do equipamento."));
    return () => {
      alive = false;
    };
  }, []);

  async function act(action: () => Promise<string | null>) {
    setBusy(true);
    setError(null);
    try {
      setUrl(await action());
    } catch (e) {
      setError(e instanceof Error && !(e instanceof TypeError) ? e.message : "Não foi possível falar com o PC.");
    } finally {
      setBusy(false);
    }
  }

  const problem = error && (
    <p role="alert" className="rounded-xl bg-critical/10 px-3 py-2 text-sm text-critical">
      {error}
    </p>
  );
  if (url === undefined) return problem ?? <Skeleton className="h-40" />;

  if (url)
    return (
      <div className="space-y-4 pb-2">
        <a
          href={url}
          target="_blank"
          rel="noreferrer"
          className="flex min-h-12 w-full items-center justify-center rounded-xl bg-accent text-sm font-semibold text-white hover:bg-accent-strong"
        >
          Ligar agora
        </a>
        <p className="font-mono text-xs break-all text-muted">{url}</p>
        <p className="text-xs leading-relaxed text-muted">
          Abre o endereço do seu equipamento, com o Tailscale ativo no celular.{" "}
          <span className="font-semibold text-text">Salve esse endereço também na tela inicial:</span> com o PC desligado, o
          Paradgma só funciona se já estiver aberto.
        </p>
        {problem}
        <button
          type="button"
          disabled={busy}
          onClick={() => void act(() => removeWakeUrl().then(() => null))}
          className="min-h-10 w-full text-sm font-semibold text-critical disabled:opacity-60"
        >
          Remover endereço
        </button>
      </div>
    );

  return (
    <form
      onSubmit={(e: FormEvent) => {
        e.preventDefault();
        void act(() => saveWakeUrl(draft));
      }}
      className="space-y-4 pb-2"
    >
      <p className="text-sm leading-relaxed text-muted">
        Informe o endereço do equipamento que liga o seu PC (Arduino com Wi-Fi, ESP32, Raspberry Pi). Ele precisa ficar sempre
        ligado e ser acessível pelo Tailscale. A montagem é por sua conta.
      </p>
      <label className="block text-xs font-medium text-muted">
        Endereço do equipamento
        <input
          type="url"
          required
          maxLength={300}
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          placeholder="https://ligador.tailXXXX.ts.net/ligar"
          autoCapitalize="none"
          autoComplete="off"
          className="mt-1 min-h-12 w-full min-w-0 rounded-xl border border-border bg-surface px-3 text-base text-text outline-none focus:border-accent"
        />
      </label>
      {problem}
      <button
        type="submit"
        disabled={busy}
        className="min-h-11 w-full rounded-xl bg-accent text-sm font-semibold text-white hover:bg-accent-strong disabled:opacity-50"
      >
        Salvar endereço
      </button>
    </form>
  );
}
