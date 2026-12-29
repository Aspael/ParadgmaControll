// Peças pequenas usadas nas telas do modo Ant.
import type { ReactNode } from "react";
import { Message, cn } from "@/components/ui/primitives";
import { tr } from "@/lib/i18n";

export const FIELD = "w-full min-w-0 rounded-xl border border-border bg-surface px-3 py-2.5 text-base outline-none focus:border-accent";

export const reason = (e: unknown) => (e instanceof Error && !(e instanceof TypeError) ? e.message : tr("Não foi possível falar com o PC."));

export function Field({ label, hint, className, children }: { label: string; hint?: string; className?: string; children: ReactNode }) {
  return (
    <label className={cn("block min-w-0 space-y-1.5 text-sm font-medium", className)}>
      <span className="block">{label}</span>
      {children}
      {hint && <span className="block text-xs font-normal text-muted">{hint}</span>}
    </label>
  );
}

export function ErrorText({ children }: { children: ReactNode }) {
  return <Message tone="error">{children}</Message>;
}
