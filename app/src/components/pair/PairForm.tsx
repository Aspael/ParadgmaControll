"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";
import { pair } from "@/lib/api";
import { hasShared } from "@/lib/shared";
import { Logo } from "@/components/ui/Logo";
import { Button, Message, Spinner } from "@/components/ui/primitives";
import { tr } from "@/lib/i18n";
import { useLanguage } from "@/lib/useLanguage";

export function PairForm() {
  useLanguage();
  const router = useRouter();
  const [code, setCode] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // QR Code do painel do PC: /pair/#ABCD1234. O fragmento (#) não vai ao servidor;
  // é lido aqui, preenche o campo e some da barra de endereço.
  useEffect(() => {
    const fromLink = cleanCode(window.location.hash.slice(1));
    if (!fromLink) return;
    window.history.replaceState(null, "", window.location.pathname + window.location.search);
    void Promise.resolve().then(() => setCode(fromLink));
  }, []);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      await pair(code);
      router.replace((await hasShared().catch(() => false)) ? "/share" : "/"); // havia um compartilhamento esperando
    } catch (err) {
      setError(err instanceof Error ? err.message : tr("Falha no pareamento."));
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="mx-auto flex w-full max-w-sm flex-1 flex-col justify-center px-6 py-12">
      <div className="mb-8">
        <Logo />
      </div>
      <h1 className="text-2xl font-bold tracking-tight">{tr("Parear este aparelho")}</h1>
      <p className="mt-2 text-sm leading-relaxed text-muted">
        {tr("No Paradgma do computador, clique em ")}<b className="text-text">{tr("Conectar celular")}</b>{tr(" e aponte a câmera para o QR Code, ou digite o código de 8 caracteres (no terminal: ")}<code className="font-mono text-text">paradgma pair</code>{tr("). O código vale por 5 minutos e só pode ser usado uma vez.")}
      </p>

      <form onSubmit={submit} className="mt-8 space-y-3">
        <label htmlFor="pair-code" className="mb-1.5 block text-sm font-semibold">
          {tr("Código de pareamento")}
        </label>
        <input
          id="pair-code"
          value={code}
          onChange={(e) => setCode(cleanCode(e.target.value))}
          inputMode="text"
          autoComplete="one-time-code"
          autoCapitalize="characters"
          placeholder="ABCD1234"
          className="w-full rounded-xl border border-border bg-surface px-4 py-3 text-center font-mono text-xl tracking-[0.4em] outline-none focus:border-accent"
        />
        {error && <Message tone="error">{error}</Message>}
        <Button type="submit" className="w-full" disabled={loading || code.length < 8}>
          {loading ? <Spinner /> : tr("Parear")}
        </Button>
      </form>
    </div>
  );
}

function cleanCode(value: string) {
  return value.toUpperCase().replace(/[^A-Z0-9]/g, "").slice(0, 8);
}
