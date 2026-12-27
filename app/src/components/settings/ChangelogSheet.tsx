"use client";

import { useEffect, useState } from "react";
import { getChangelog, type ReleaseNotes } from "@/lib/changelog";
import { Icon } from "@/components/ui/Icon";
import { Sheet } from "@/components/ui/Sheet";
import { Message, Skeleton } from "@/components/ui/primitives";

const formatDate = (iso: string) => iso.split("-").reverse().join("/");

/** Novidades de cada versão, no celular e no painel do PC. A mais nova já vem aberta. */
export function ChangelogSheet({ open, onClose }: { open: boolean; onClose: () => void }) {
  const [releases, setReleases] = useState<ReleaseNotes[] | null>(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    if (!open || releases) return;
    let cancelled = false;
    getChangelog()
      .then((list) => !cancelled && (setReleases(list), setError(false)))
      .catch(() => !cancelled && setError(true));
    return () => {
      cancelled = true;
    };
  }, [open, releases]);

  return (
    <Sheet open={open} onClose={onClose} title="Novidades" icon="sparkle">
      {error && <Message tone="error">Não foi possível carregar as novidades.</Message>}
      {!releases && !error && <Skeleton className="h-40" />}
      {releases && (
        <ul className="divide-y divide-border pb-2">
          {releases.map((release, i) => (
            <li key={release.version}>
              <details open={i === 0} className="group">
                <summary className="flex min-h-12 cursor-pointer list-none items-center gap-2 text-sm font-semibold [&::-webkit-details-marker]:hidden">
                  <Icon name="chevron" className="size-4 shrink-0 text-accent transition-transform group-open:rotate-90" />
                  <span className="flex-1">Versão {release.version}</span>
                  <span className="text-xs font-normal text-muted">{formatDate(release.date)}</span>
                </summary>
                <div className="space-y-4 pb-4 pl-6">
                  {release.groups.map((group) => (
                    <section key={group.title ?? "geral"}>
                      {group.title && <h3 className="mb-1.5 text-xs font-semibold text-accent">{group.title}</h3>}
                      <ul className="space-y-2.5">
                        {group.items.map((item) => (
                          <li key={item.title ?? item.text} className="text-sm leading-relaxed text-muted">
                            {item.title && <span className="block font-medium text-text">{item.title}</span>}
                            {item.text.charAt(0).toUpperCase() + item.text.slice(1)}
                          </li>
                        ))}
                      </ul>
                    </section>
                  ))}
                </div>
              </details>
            </li>
          ))}
        </ul>
      )}
    </Sheet>
  );
}
