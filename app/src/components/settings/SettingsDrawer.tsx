"use client";

import { useEffect, useState, useSyncExternalStore } from "react";
import { getDevices, getUpdate, revokeDevice } from "@/lib/api";
import { getServerDemoMode, isDemoMode, setDemoMode, subscribeDemoMode } from "@/lib/mode";
import { cleanText } from "@/lib/sanitize";
import { THEMES, getServerTheme, getTheme, setTheme, subscribeTheme } from "@/lib/theme";
import type { Device } from "@/lib/types";
import { Icon, type IconName } from "@/components/ui/Icon";
import { ChangelogSheet } from "@/components/settings/ChangelogSheet";
import { NotificationSettings } from "@/components/settings/NotificationSettings";
import { LanguagePicker } from "@/components/settings/LanguagePicker";
import { ConfirmSheet, Sheet } from "@/components/ui/Sheet";
import { Switch } from "@/components/ui/Switch";
import { Badge, Heading, Message, Skeleton, cn } from "@/components/ui/primitives";
import { locale, tr } from "@/lib/i18n";

const formatDate = (iso: string) => new Date(iso).toLocaleString(locale(), { dateStyle: "short", timeStyle: "short" });

function Group({ title, icon, children }: { title: string; icon: IconName; children: React.ReactNode }) {
  return (
    <section className="space-y-2">
      <Heading icon={icon}>{title}</Heading>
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
  const [update, setUpdate] = useState<{ current: string; latest: string | null } | null>(null);
  const [newsOpen, setNewsOpen] = useState(false);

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
        setError(tr("Falha ao carregar os dispositivos."));
      });
    getUpdate()
      .then((found) => !cancelled && setUpdate(found))
      .catch(() => undefined); // sem essa resposta, só não aparece o aviso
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
      setError(tr("Não foi possível revogar."));
    } finally {
      setRevoking(false);
      setToRevoke(null);
    }
  }

  return (
    <Sheet open={open} onClose={onClose} title={tr("Ajustes")} icon="settings" side="right" bodyClassName="space-y-6 pt-2">
      <Group title={tr("Tema")} icon="palette">
        <div role="radiogroup" aria-label={tr("Tema")} className="grid grid-cols-2 gap-2">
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
                  "flex h-full w-full flex-col items-start gap-1.5 rounded-xl border p-2.5 text-left transition-colors",
                  selected ? "border-accent ring-1 ring-accent" : "border-border hover:border-accent",
                )}
              >
                <span className="flex h-8 w-full overflow-hidden rounded-lg border border-border" aria-hidden>
                  {t.swatch.map((c) => (
                    <span key={c} className="flex-1" style={{ background: c }} />
                  ))}
                </span>
                <span className="flex w-full items-center justify-between gap-1 text-sm font-semibold">
                  {t.name}
                  {selected && <Icon name="check" className="size-4 text-accent" strokeWidth={2.4} />}
                </span>
                <span className="text-xs leading-snug text-muted">{t.description}</span>
              </button>
            );
          })}
        </div>
      </Group>

      <Group title={tr("Idioma")} icon="globe">
        <LanguagePicker />
      </Group>

      <Group title={tr("Notificações")} icon="bell">
        {open && <NotificationSettings key={String(demo)} demo={demo} />}
      </Group>

      <Group title={tr("Geral")} icon="settings">
        {update?.latest && (
          <Message tone="info">
            <p className="font-medium">{tr("Versão {0} disponível", update.latest)}</p>
            <p className="mt-0.5 text-xs text-muted">{tr("O PC está na {0}. Instale a nova pelo painel do Paradgma no computador.", update.current)}</p>
          </Message>
        )}
        <div className="flex items-center justify-between gap-4 rounded-xl bg-surface-2 p-3">
          <div>
            <p className="text-sm font-medium">{tr("Modo demonstração")}</p>
            <p className="mt-0.5 text-xs leading-snug text-muted">
              {demo ? tr("Dados simulados.") : tr("Conectado ao PC real.")}
            </p>
          </div>
          <Switch checked={demo} onChange={setDemoMode} label={tr("Modo demonstração")} />
        </div>
        <button
          type="button"
          onClick={() => setNewsOpen(true)}
          className="flex min-h-12 w-full items-center gap-3 rounded-xl bg-surface-2 p-3 text-left text-sm font-medium hover:text-accent"
        >
          <Icon name="sparkle" className="size-5 text-accent" />
          <span className="flex-1">{tr("Novidades")}</span>
          <Icon name="chevron" className="size-4 text-muted" />
        </button>
      </Group>

      <Group title={tr("Dispositivos pareados")} icon="phone">
        {error && <Message tone="error">{error}</Message>}
        {!devices && <Skeleton className="h-16" />}
        {devices && (
          <ul className="space-y-2">
            {devices.map((d) => (
              <li key={d.id} className="flex items-center justify-between gap-3 rounded-xl bg-surface-2 p-3">
                <div className="min-w-0">
                  <p className="truncate text-sm font-medium">{cleanText(d.name)}</p>
                  <p className="text-xs text-muted">{tr("Visto em {0}", formatDate(d.lastSeenAt))}</p>
                </div>
                {d.current ? (
                  <Badge className="shrink-0 border-accent/40 text-accent">{tr("este aparelho")}</Badge>
                ) : (
                  <button
                    type="button"
                    onClick={() => setToRevoke(d)}
                    className="shrink-0 min-h-11 rounded-xl px-3 text-sm font-semibold text-critical hover:bg-critical/10"
                  >
                    {tr("Revogar")}
                  </button>
                )}
              </li>
            ))}
          </ul>
        )}
      </Group>

      <Group title={tr("Segurança")} icon="shield">
        <p className="text-xs leading-relaxed text-muted">
          {tr("Pastas permitidas, ferramentas de risco alto e a lista de programas bloqueados só podem ser alteradas no próprio computador, no arquivo ")}<code className="font-mono text-text">config.toml</code>.
        </p>
      </Group>

      <ChangelogSheet open={newsOpen} onClose={() => setNewsOpen(false)} />

      <ConfirmSheet
        open={toRevoke !== null}
        title={tr("Revogar dispositivo?")}
        danger
        busy={revoking}
        confirmLabel={tr("Sim, revogar")}
        onCancel={() => setToRevoke(null)}
        onConfirm={confirmRevoke}
        message={
          <>
            <span className="font-medium text-text">{toRevoke ? cleanText(toRevoke.name) : ""}</span>{tr(" perderá o acesso ao PC e precisará ser pareado de novo.")}
          </>
        }
      />
    </Sheet>
  );
}
