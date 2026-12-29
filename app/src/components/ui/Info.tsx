"use client";

import { useId, useState, type ReactNode } from "react";
import { Icon } from "./Icon";
import { cn } from "./primitives";
import { tr } from "@/lib/i18n";

export function InfoButton({ label, open, controls, onClick }: { label: string; open?: boolean; controls?: string; onClick: () => void }) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-label={label}
      title={label}
      aria-expanded={open}
      aria-controls={open ? controls : undefined}
      className={cn("grid size-10 shrink-0 place-items-center rounded-full", open ? "bg-accent/10 text-accent" : "text-muted hover:bg-surface-2 hover:text-text")}
    >
      <Icon name="info" className="size-5" />
    </button>
  );
}

/** Um controle com o botão "i" ao lado. Tocar no "i" mostra a explicação logo abaixo. */
export function WithInfo({ about, info, children }: { about: string; info: ReactNode; children: ReactNode }) {
  const [open, setOpen] = useState(false);
  const id = useId();
  return (
    <div className="space-y-2">
      <div className="flex items-center gap-1">
        <div className="min-w-0 flex-1">{children}</div>
        <InfoButton label={tr("O que é: {0}", about)} open={open} controls={id} onClick={() => setOpen(!open)} />
      </div>
      {open && (
        <div id={id} className="space-y-1.5 rounded-xl bg-surface-2 p-3 text-xs leading-relaxed text-muted">
          {info}
        </div>
      )}
    </div>
  );
}
