"use client";

import { cleanText } from "@/lib/sanitize";
import { CATEGORY_LABELS } from "@/lib/suggestions";
import type { InstalledApp } from "@/lib/types";
import { Icon } from "@/components/ui/Icon";
import { AppIcon } from "./AppIcon";
import { tr } from "@/lib/i18n";

/** Linha da lista de programas. Tocar abre o pop-up do programa. */
export function AppCard({ app, onSelect }: { app: InstalledApp; onSelect: (app: InstalledApp) => void }) {
  const name = cleanText(app.displayName);
  return (
    <li>
      <button
        type="button"
        onClick={() => onSelect(app)}
        className="flex w-full items-center gap-3 rounded-xl px-2 py-2.5 text-left transition hover:bg-surface-2"
      >
        <AppIcon category={app.category} iconUrl={app.iconUrl} />
        <span className="min-w-0 flex-1">
          <span className="block truncate text-sm font-medium">{name}</span>
          <span className="flex items-center gap-1.5 text-xs text-muted">
            {CATEGORY_LABELS[app.category]}
            {app.running && (
              <>
                <span className="size-1.5 rounded-full bg-ok" aria-hidden />
                <span className="text-ok">{tr("aberto")}</span>
              </>
            )}
          </span>
        </span>
        <Icon name="chevron" className="size-4 shrink-0 text-muted" />
      </button>
    </li>
  );
}
