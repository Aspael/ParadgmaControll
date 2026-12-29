"use client";

import { useEffect, useState } from "react";
import { getActiveSession } from "@/lib/ant";
import type { SessionPanel } from "@/lib/types";
import { SessionSheet } from "./SessionSheet";
import { tr } from "@/lib/i18n";
import { useLanguage } from "@/lib/useLanguage";

const EVERY = 8000;
const RING = 2 * Math.PI * 10;

/** Ícone do topo: só aparece com uma sessão do modo Ant em execução. O anel mostra o progresso. */
export function SessionIcon() {
  useLanguage();
  const [active, setActive] = useState<SessionPanel | null>(null);
  const [open, setOpen] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    const load = () => {
      if (document.hidden) return;
      getActiveSession()
        .then((s) => alive && setActive(s))
        .catch(() => alive && setActive(null)); // sem rede ou sem acesso: sem ícone
    };
    load();
    const timer = setInterval(load, EVERY);
    document.addEventListener("visibilitychange", load);
    return () => {
      alive = false;
      clearInterval(timer);
      document.removeEventListener("visibilitychange", load);
    };
  }, []);

  const waiting = active?.columns.aprovacao ?? 0;
  return (
    <>
      {active && (
        <button
          type="button"
          onClick={() => setOpen(active.id)}
          aria-label={tr("Modo Ant: {0}% pronto{1}. Abrir painel", active.progress.percent, waiting ? tr(", {0} aguardando aprovação", waiting) : "")}
          className="relative -my-1 grid size-9 place-items-center rounded-full hover:bg-surface-2"
        >
          <svg viewBox="0 0 24 24" fill="none" strokeWidth={2.5} className="size-7 -rotate-90" aria-hidden>
            <circle cx={12} cy={12} r={10} className="stroke-border" />
            <circle
              cx={12} cy={12} r={10} strokeLinecap="round" className="stroke-accent transition-[stroke-dashoffset] duration-500"
              strokeDasharray={RING} strokeDashoffset={RING * (1 - active.progress.percent / 100)}
            />
          </svg>
          <span className="absolute text-[9px] font-semibold tabular-nums" aria-hidden>
            {active.progress.done}/{active.progress.total}
          </span>
          {waiting > 0 && <span className="absolute top-0.5 right-0.5 size-2.5 rounded-full border-2 border-bg bg-warning" aria-hidden />}
        </button>
      )}
      <SessionSheet id={open} onClose={() => setOpen(null)} />
    </>
  );
}
