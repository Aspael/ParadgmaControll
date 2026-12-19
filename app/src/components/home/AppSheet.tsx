"use client";

import { useState } from "react";
import { openApp } from "@/lib/api";
import { cleanText } from "@/lib/sanitize";
import { CATEGORY_LABELS, suggestionsFor } from "@/lib/suggestions";
import type { InstalledApp } from "@/lib/types";
import { Icon } from "@/components/ui/Icon";
import { Sheet } from "@/components/ui/Sheet";
import { Badge, Button, Spinner } from "@/components/ui/primitives";
import { AppIcon } from "./AppIcon";

/** Pop-up de um programa: abrir direto (sem IA) e sugestões fixas por categoria. */
export function AppSheet({
  app,
  onClose,
  onSuggestion,
}: {
  app: InstalledApp | null;
  onClose: () => void;
  onSuggestion: (prompt: string) => void;
}) {
  const [status, setStatus] = useState<"idle" | "opening" | "opened" | "error">("idle");
  const [shownId, setShownId] = useState<string | null>(null);

  // Ao trocar de programa, zera o estado do botão "Abrir".
  if (app && app.id !== shownId) {
    setShownId(app.id);
    setStatus("idle");
  }

  const name = app ? cleanText(app.displayName) : "";
  const suggestions = app ? suggestionsFor(app.category, name, app.categorySource) : [];

  async function handleOpen() {
    if (!app) return;
    setStatus("opening");
    try {
      // Abre direto pela API, sem passar pela IA.
      await openApp(app.id);
      setStatus("opened");
    } catch {
      setStatus("error");
    }
  }

  return (
    <Sheet open={app !== null} onClose={onClose} title={name || "Programa"}>
      {app && (
        <div className="space-y-5">
          <div className="flex items-center gap-4">
            <AppIcon name={name} category={app.category} iconUrl={app.iconUrl} size="lg" />
            <div className="min-w-0 space-y-1.5">
              {app.publisher && <p className="truncate text-sm text-muted">{cleanText(app.publisher)}</p>}
              <div className="flex flex-wrap gap-1.5">
                <Badge>{CATEGORY_LABELS[app.category]}</Badge>
                {app.categorySource === "ai" && <Badge>classificado pela IA</Badge>}
                {app.running && <Badge className="border-ok/40 text-ok">aberto agora</Badge>}
              </div>
            </div>
          </div>

          <Button className="w-full" onClick={handleOpen} disabled={status === "opening" || status === "opened"}>
            {status === "opening" ? <Spinner /> : status === "opened" ? "Aberto no PC ✓" : "Abrir no PC"}
          </Button>
          {status === "error" && <p className="text-center text-xs text-critical">Não foi possível abrir.</p>}

          {suggestions.length > 0 && (
            <div>
              <p className="mb-2 text-xs font-semibold tracking-wide text-muted uppercase">Sugestões</p>
              <ul className="space-y-2">
                {suggestions.map((s) => (
                  <li key={s.label}>
                    <button
                      type="button"
                      onClick={() => onSuggestion(s.prompt)}
                      className="flex w-full items-center justify-between rounded-xl border border-border px-4 py-3 text-left text-sm transition hover:border-accent/50 hover:bg-accent/5"
                    >
                      {s.label}
                      <Icon name="chat" className="size-4 text-accent" />
                    </button>
                  </li>
                ))}
              </ul>
              <p className="mt-2 text-[11px] text-muted">A sugestão abre a conversa com o pedido preenchido; você revisa e envia.</p>
            </div>
          )}

          {app.categorySource === "ai" && (
            <p className="text-[11px] leading-snug text-muted">
              Programas classificados pela IA não têm sugestões automáticas, para que um nome malicioso não vire um pedido.
            </p>
          )}
        </div>
      )}
    </Sheet>
  );
}
