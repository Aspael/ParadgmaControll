"use client";

import { useEffect, useState, useSyncExternalStore } from "react";
import { getDevices, revokeDevice } from "@/lib/api";
import { getServerDemoMode, isDemoMode, setDemoMode, subscribeDemoMode } from "@/lib/mode";
import { cleanText } from "@/lib/sanitize";
import { THEMES, getServerTheme, getTheme, setTheme, subscribeTheme } from "@/lib/theme";
import type { Device } from "@/lib/types";
import { Icon } from "@/components/ui/Icon";
import { ConfirmSheet, Sheet } from "@/components/ui/Sheet";
import { Switch } from "@/components/ui/Switch";
import { Badge, Skeleton, cn } from "@/components/ui/primitives";

const dateFormat = new Intl.DateTimeFormat("pt-BR", { dateStyle: "short", timeStyle: "short" });

function Group({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="space-y-2">
      <h3 className="text-xs font-semibold tracking-wide text-muted uppercase">{title}</h3>
      {children}
    </section>
  );
}

/** Ajustes em uma gaveta lateral que desliza da direita. */
export function SettingsDrawer({ open, onClose }: { open: boolean; onClose: () => void }) {
  const demo = useSyncExternalStore(subscribeDemoMode, isDemoMode, getServerDemoMode);
  const theme = useSyncExternalStore(subscribeTheme, getTheme, getServerTheme);
  const [devices, setDevices] = useState<Device[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [toRevoke, setToRevoke] = useState<Device | null>(null);
  const [revoking, setRevoking] = useState(false);

  useEffect(() => {
    if (!open) return;
    let cancelled = false;
    getDevices()
      .then((list) => {
        if (cancelled) return;
        setDevices(list);
        setError(null);
      })
      .catch(() => {
        if (cancelled) return;
        setDevices([]);
        setError("Falha ao carregar os dispositivos.");
      });
    return () => {
      cancelled = true;
    };
  }, [open, demo]);

  async function confirmRevoke() {
    if (!toRevoke) return;
    const target = toRevoke;
    setRevoking(true);
    try {
      await revokeDevice(target.id);
      setDevices((list) => list?.filter((d) => d.id !== target.id) ?? null);
    } catch {
      setError("Não foi possível revogar.");
    } finally {
      setRevoking(false);
      setToRevoke(null);
    }
  }

  return (
    <Sheet open={open} onClose={onClose} title="Ajustes" side="right" bodyClassName="space-y-6 pt-2">
      <Group title="Tema">
        <div role="radiogroup" aria-label="Tema" className="space-y-2">
          {THEMES.map((t) => {
            const selected = theme === t.id;
            return (
              <button
                key={t.id}
                type="button"
                role="radio"
                aria-checked={selected}
                onClick={() => setTheme(t.id)}
                className={cn(
                  "flex w-full items-center gap-3 rounded-xl border p-3 text-left transition",
                  selected ? "border-accent bg-accent/10" : "border-border hover:bg-surface-2",
                )}
              >
                <span className="flex shrink-0 overflow-hidden rounded-lg border border-border" aria-hidden>
                  {t.swatch.map((c) => (
                    <span key={c} className="h-8 w-4" style={{ background: c }} />
                  ))}
                </span>
                <span className="min-w-0 flex-1">
                  <span className="block text-sm font-medium">{t.name}</span>
                  <span className="block text-xs text-muted">{t.description}</span>
                </span>
                {selected && <Icon name="check" className="size-5 text-accent" />}
              </button>
            );
          })}
        </div>
      </Group>

      <Group title="Geral">
        <div className="flex items-center justify-between gap-4 rounded-xl bg-surface-2 p-3">
          <div>
            <p className="text-sm font-medium">Modo demonstração</p>
            <p className="mt-0.5 text-xs leading-snug text-muted">
              {demo ? "Dados simulados." : "Conectado ao PC real."}
            </p>
          </div>
          <Switch checked={demo} onChange={setDemoMode} label="Modo demonstração" />
        </div>
      </Group>

      <Group title="Dispositivos pareados">
        {error && <p className="text-sm text-critical">{error}</p>}
        {!devices && <Skeleton className="h-16" />}
        {devices && (
          <ul className="space-y-2">
            {devices.map((d) => (
              <li key={d.id} className="flex items-center justify-between gap-3 rounded-xl bg-surface-2 p-3">
                <div className="min-w-0">
                  <p className="truncate text-sm font-medium">{cleanText(d.name)}</p>
                  <p className="text-[11px] text-muted">Visto em {dateFormat.format(new Date(d.lastSeenAt))}</p>
                </div>
                {d.current ? (
                  <Badge className="shrink-0 border-accent/40 text-accent">este aparelho</Badge>
                ) : (
                  <button
                    type="button"
                    onClick={() => setToRevoke(d)}
                    className="shrink-0 rounded-lg px-2 py-1 text-xs font-medium text-critical hover:bg-critical/10"
                  >
                    Revogar
                  </button>
                )}
              </li>
            ))}
          </ul>
        )}
      </Group>

      <Group title="Segurança">
        <p className="text-xs leading-relaxed text-muted">
          Pastas permitidas, ferramentas de risco alto e a lista de programas bloqueados só podem ser alteradas no
          próprio computador, no arquivo <code className="font-mono text-text">config.toml</code>.
        </p>
      </Group>

      <ConfirmSheet
        open={toRevoke !== null}
        title="Revogar dispositivo?"
        danger
        busy={revoking}
        confirmLabel="Sim, revogar"
        onCancel={() => setToRevoke(null)}
        onConfirm={confirmRevoke}
        message={
          <>
            <span className="font-medium text-text">{toRevoke ? cleanText(toRevoke.name) : ""}</span> perderá o acesso
            ao PC e precisará ser pareado de novo.
          </>
        }
      />
    </Sheet>
  );
}
