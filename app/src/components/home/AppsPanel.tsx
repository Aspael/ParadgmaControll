"use client";

import { useEffect, useMemo, useState } from "react";
import { getApps } from "@/lib/api";
import { CATEGORY_LABELS } from "@/lib/suggestions";
import { APP_CATEGORIES, type AppCategory, type InstalledApp } from "@/lib/types";
import { Empty, Message, Skeleton, cn } from "@/components/ui/primitives";
import { AppCard } from "./AppCard";
import { AppSheet } from "./AppSheet";
import { tr } from "@/lib/i18n";

const INITIAL_VISIBLE = 6;

export function AppsPanel({ onSuggestion }: { onSuggestion: (prompt: string) => void }) {
  const [apps, setApps] = useState<InstalledApp[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [filter, setFilter] = useState<AppCategory | "all">("all");
  const [query, setQuery] = useState("");
  const [expanded, setExpanded] = useState(false);
  const [selected, setSelected] = useState<InstalledApp | null>(null);

  useEffect(() => {
    getApps()
      .then(setApps)
      .catch(() => setError(tr("Falha ao carregar os programas.")));
  }, []);

  const categories = useMemo(
    () => APP_CATEGORIES.filter((c) => apps?.some((a) => a.category === c)),
    [apps],
  );

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return (apps ?? []).filter(
      (a) => (filter === "all" || a.category === filter) && (!q || a.displayName.toLowerCase().includes(q)),
    );
  }, [apps, filter, query]);

  const visible = expanded ? filtered : filtered.slice(0, INITIAL_VISIBLE);

  return (
    <div>
      {error && <Message tone="error">{error}</Message>}

      {!apps && !error && (
        <div className="space-y-2">
          {Array.from({ length: 3 }, (_, i) => (
            <Skeleton key={i} className="h-16" />
          ))}
        </div>
      )}

      {apps && (
        <>
          <input
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder={tr("Buscar programa…")}
            maxLength={60}
            className="mb-3 min-h-11 w-full rounded-xl border border-border bg-surface px-3 text-base outline-none placeholder:text-muted focus:border-accent"
          />

          <div className="scroll-x -mx-1 mb-3 flex gap-1.5 overflow-x-auto px-1">
            {(["all", ...categories] as const).map((c) => (
              <button
                key={c}
                type="button"
                onClick={() => setFilter(c)}
                className={cn(
                  "min-h-9 shrink-0 rounded-lg px-3 text-sm font-medium transition-colors",
                  filter === c ? "bg-accent text-white" : "bg-surface-2 text-muted hover:text-text",
                )}
              >
                {c === "all" ? tr("Todos") : CATEGORY_LABELS[c]}
              </button>
            ))}
          </div>

          {visible.length === 0 ? (
            <Empty icon="apps">{tr("Nenhum programa com esse nome ou categoria.")}</Empty>
          ) : (
            <ul className="-mx-2">
              {visible.map((app) => (
                <AppCard key={app.id} app={app} onSelect={setSelected} />
              ))}
            </ul>
          )}

          {filtered.length > INITIAL_VISIBLE && (
            <button
              type="button"
              onClick={() => setExpanded((v) => !v)}
              className="mt-2 min-h-11 w-full text-center text-sm font-semibold text-accent hover:underline"
            >
              {expanded ? tr("Mostrar menos") : tr("Ver todos ({0})", filtered.length)}
            </button>
          )}

          <p className="mt-3 text-xs leading-snug text-muted">
            {tr("Terminais (cmd, PowerShell, WSL…) não aparecem e não podem ser abertos.")}
          </p>
        </>
      )}
      <AppSheet
        app={selected}
        onClose={() => setSelected(null)}
        onSuggestion={(prompt) => {
          setSelected(null);
          onSuggestion(prompt);
        }}
      />
    </div>
  );
}
