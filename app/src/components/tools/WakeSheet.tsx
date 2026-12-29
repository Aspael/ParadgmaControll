"use client";

import { useEffect, useState, type FormEvent } from "react";
import { getWakeUrl, removeWakeUrl, saveWakeUrl, type WakeDevice } from "@/lib/api";
import { Icon } from "@/components/ui/Icon";
import { Sheet } from "@/components/ui/Sheet";
import { Message, Skeleton } from "@/components/ui/primitives";
import { tr } from "@/lib/i18n";

/** Com o PC desligado a API não responde: o celular abre direto o endereço do equipamento da pessoa. */
export function WakeSheet({ open, onClose, onInfo }: { open: boolean; onClose: () => void; onInfo: () => void }) {
  return (
    <Sheet icon="plug" open={open} onClose={onClose} title={
        <span className="flex items-center gap-1">
          {tr("Ligar computador")}
          <button
            type="button"
            onClick={onInfo}
            aria-label={tr("Como funciona o Ligar computador")}
            className="grid size-9 place-items-center rounded-xl text-muted hover:text-accent hover:bg-surface-2"
          >
            <Icon name="info" className="size-5" />
          </button>
        </span>
      }
    >
      {open && <WakePanel />}
    </Sheet>
  );
}

function WakePanel() {
  const [device, setDevice] = useState<WakeDevice | null>(null);
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    getWakeUrl()
      .then((u) => alive && setDevice(u))
      .catch(() => alive && setError(tr("O PC não respondeu e este celular ainda não tem o endereço do equipamento.")));
    return () => {
      alive = false;
    };
  }, []);

  async function act(action: () => Promise<WakeDevice>) {
    setBusy(true);
    setError(null);
    try {
      setDevice(await action());
    } catch (e) {
      setError(e instanceof Error && !(e instanceof TypeError) ? e.message : tr("Não foi possível falar com o PC."));
    } finally {
      setBusy(false);
    }
  }

  const problem = error && (
    <Message tone="error">{error}</Message>
  );
  if (!device) return problem ?? <Skeleton className="h-40" />;
  const { url, fixed } = device;

  if (url)
    return (
      <div className="space-y-4 pb-2">
        <a
          href={url}
          target="_blank"
          rel="noreferrer"
          className="flex min-h-12 w-full items-center justify-center gap-2 rounded-xl bg-accent text-sm font-semibold text-white hover:bg-accent-strong"
        >
          <Icon name="power" className="size-5" />{tr(" Ligar agora")}
        </a>
        <p className="font-mono text-xs break-all text-muted">{url}</p>
        <p className="text-xs leading-relaxed text-muted">
          {tr("Abre o endereço do seu equipamento, com o Tailscale ativo no celular. ")}
          <span className="font-semibold text-text">{tr("Salve esse endereço também na tela inicial:")}</span>{tr(" com o PC desligado, o Paradgma só funciona se já estiver aberto.")}
        </p>
        {problem}
        {fixed ? (
          <p className="text-xs text-muted">
            {tr("Definido no ")}<code className="font-mono">config.toml</code>{tr(" do PC, em ")}<code className="font-mono">[wake]</code>{tr(". Para mudar, edite o arquivo.")}
          </p>
        ) : (
          <button
            type="button"
            disabled={busy}
            onClick={() => void act(removeWakeUrl)}
            className="min-h-11 w-full text-sm font-semibold text-critical disabled:opacity-60"
          >
            {tr("Remover endereço")}
          </button>
        )}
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
        {tr("Informe o endereço do equipamento que liga o seu PC (Arduino com Wi-Fi, ESP32, Raspberry Pi). Ele precisa ficar sempre ligado e ser acessível pelo Tailscale. A montagem é por sua conta.")}
      </p>
      <label className="block text-sm font-medium">
        {tr("Endereço do equipamento")}
        <input
          type="url"
          required
          maxLength={300}
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          placeholder={tr("https://ligador.tailXXXX.ts.net/ligar")}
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
        {tr("Salvar endereço")}
      </button>
    </form>
  );
}
