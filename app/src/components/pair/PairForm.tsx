"use client";

import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import { pair } from "@/lib/api";
import { Icon } from "@/components/ui/Icon";
import { Button, Spinner } from "@/components/ui/primitives";

export function PairForm() {
  const router = useRouter();
  const [code, setCode] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      await pair(code);
      router.replace("/");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Falha no pareamento.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="mx-auto flex w-full max-w-sm flex-1 flex-col justify-center px-6 py-12">
      <span className="mb-6 grid size-12 place-items-center rounded-2xl bg-accent/15 text-accent">
        <Icon name="power" className="size-6" />
      </span>
      <h1 className="text-2xl font-semibold tracking-tight">Parear este aparelho</h1>
      <p className="mt-2 text-sm leading-relaxed text-muted">
        No computador, na pasta <code className="font-mono text-text">api</code>, rode{" "}
        <code className="font-mono text-text">uv run python -m app pair</code> e digite o código de 8 caracteres. O código vale por 5 minutos e só pode ser usado uma vez.
      </p>

      <form onSubmit={submit} className="mt-8 space-y-3">
        <label htmlFor="pair-code" className="text-xs font-medium text-muted">
          Código de pareamento
        </label>
        <input
          id="pair-code"
          value={code}
          onChange={(e) => setCode(e.target.value.toUpperCase().replace(/[^A-Z0-9]/g, "").slice(0, 8))}
          inputMode="text"
          autoComplete="one-time-code"
          autoCapitalize="characters"
          placeholder="ABCD1234"
          className="w-full rounded-xl border border-border bg-surface px-4 py-3 text-center font-mono text-xl tracking-[0.4em] outline-none focus:border-accent"
        />
        {error && <p className="text-sm text-critical">{error}</p>}
        <Button type="submit" className="w-full" disabled={loading || code.length < 8}>
          {loading ? <Spinner /> : "Parear"}
        </Button>
      </form>
    </div>
  );
}
