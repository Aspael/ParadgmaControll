"use client";

import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";
import {
  errorMessage,
  waitForDesktopApi,
  type AccessInfo,
  type DesktopApi,
  type DesktopStatus,
  type PairedDevice,
  type TailscaleInfo,
  type TerminalRequest,
  type UpdateInfo,
} from "@/lib/desktop";
import { setTheme, THEMES, type ThemeId } from "@/lib/theme";
import { cn, Spinner } from "@/components/ui/primitives";
import { DevicesSection, HomeSection, PairSection, ServerSection, SettingsSection, TerminalSection } from "./sections";

export type SectionId = "home" | "server" | "pair" | "devices" | "terminal" | "settings";

const NAV: { id: SectionId; label: string }[] = [
  { id: "home", label: "Início" },
  { id: "server", label: "Servidor" },
  { id: "pair", label: "Conectar celular" },
  { id: "devices", label: "Aparelhos" },
  { id: "terminal", label: "Terminal remoto" },
  { id: "settings", label: "Configuração" },
];

export type PanelContext = {
  api: DesktopApi;
  status: DesktopStatus;
  tailscale: TailscaleInfo | null;
  update: UpdateInfo | null;
  devices: PairedDevice[];
  requests: TerminalRequest[];
  access: AccessInfo;
  now: number;
  go: (id: SectionId) => void;
  refresh: () => Promise<void>;
  refreshTailscale: () => Promise<void>;
  refreshUpdate: () => Promise<void>;
  run: <T>(action: () => Promise<T>, success?: string) => Promise<T | undefined>;
  notify: (message: string, tone?: "ok" | "error") => void;
  restartNeeded: boolean;
  setRestartNeeded: (value: boolean) => void;
};

const isTheme = (value: string): value is ThemeId => THEMES.some((t) => t.id === value);

export function DesktopPanel() {
  const [api, setApi] = useState<DesktopApi | null | undefined>(undefined);
  const [status, setStatus] = useState<DesktopStatus | null>(null);
  const [tailscale, setTailscale] = useState<TailscaleInfo | null>(null);
  const [update, setUpdate] = useState<UpdateInfo | null>(null);
  const [devices, setDevices] = useState<PairedDevice[]>([]);
  const [requests, setRequests] = useState<TerminalRequest[]>([]);
  const [access, setAccess] = useState<AccessInfo>({ requests: [], grants: [], primary: null });
  const [section, setSection] = useState<SectionId>("home");
  const [now, setNow] = useState(() => Date.now());
  const [toast, setToast] = useState<{ message: string; tone: "ok" | "error" } | null>(null);
  const [restartNeeded, setRestartNeeded] = useState(false);
  const toastTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const themeApplied = useRef(false);

  const notify = useCallback((message: string, tone: "ok" | "error" = "ok") => {
    setToast({ message, tone });
    if (toastTimer.current) clearTimeout(toastTimer.current);
    toastTimer.current = setTimeout(() => setToast(null), tone === "error" ? 7000 : 3500);
  }, []);

  const refresh = useCallback(async () => {
    if (!api) return;
    try {
      const [s, d, r, a] = await Promise.all([api.status(), api.devices(), api.terminal_requests(), api.access()]);
      setStatus(s);
      setDevices(d);
      setRequests(r);
      setAccess(a);
      if (!themeApplied.current && isTheme(s.theme)) {
        themeApplied.current = true;
        setTheme(s.theme);
      }
    } catch (err) {
      notify(errorMessage(err), "error");
    }
  }, [api, notify]);

  const refreshTailscale = useCallback(async () => {
    if (!api) return;
    try {
      setTailscale(await api.tailscale());
    } catch (err) {
      notify(errorMessage(err), "error");
    }
  }, [api, notify]);

  const refreshUpdate = useCallback(async () => {
    // O aviso é opcional: uma falha aqui não vira erro na tela.
    if (api) setUpdate(await api.update().catch(() => null));
  }, [api]);

  const run = useCallback(
    async <T,>(action: () => Promise<T>, success?: string): Promise<T | undefined> => {
      try {
        const result = await action();
        if (success) notify(success);
        await refresh();
        return result;
      } catch (err) {
        notify(errorMessage(err), "error");
        return undefined;
      }
    },
    [notify, refresh],
  );

  useEffect(() => {
    let alive = true;
    waitForDesktopApi().then((found) => {
      if (alive) setApi(found);
    });
    return () => {
      alive = false;
    };
  }, []);

  useEffect(() => {
    if (!api) return;
    const tick = () => {
      if (document.visibilityState === "visible") void refresh();
    };
    const first = setTimeout(() => {
      tick();
      void refreshTailscale();
      void refreshUpdate();
    }, 0);
    const fast = setInterval(tick, 3000);
    const slow = setInterval(() => void refreshTailscale(), 20000);
    // O Python consulta o GitHub no máximo uma vez por dia.
    const updates = setInterval(() => void refreshUpdate(), 3600_000);
    const clock = setInterval(() => setNow(Date.now()), 1000);
    const onSection = (e: Event) => {
      const id = (e as CustomEvent<string>).detail;
      if (NAV.some((n) => n.id === id)) setSection(id as SectionId);
    };
    window.addEventListener("paradgma:desktop", onSection);
    document.addEventListener("visibilitychange", tick);
    return () => {
      clearTimeout(first);
      clearInterval(fast);
      clearInterval(slow);
      clearInterval(clock);
      clearInterval(updates);
      window.removeEventListener("paradgma:desktop", onSection);
      document.removeEventListener("visibilitychange", tick);
    };
  }, [api, refresh, refreshTailscale, refreshUpdate]);

  if (api === null) return <OutsidePanel />;
  if (!api || !status) {
    return (
      <div className="grid flex-1 place-items-center text-muted">
        <Spinner className="size-6" />
      </div>
    );
  }

  const ctx: PanelContext = {
    api,
    status,
    tailscale,
    update,
    devices,
    requests,
    access,
    now,
    go: setSection,
    refresh,
    refreshTailscale,
    refreshUpdate,
    run,
    notify,
    restartNeeded,
    setRestartNeeded,
  };

  const badges: Partial<Record<SectionId, number>> = {
    devices: access.requests.length,
    terminal: requests.length,
  };

  return (
    <div className="flex h-dvh flex-col overflow-hidden">
      <header className="shrink-0 border-b border-border bg-surface px-4">
        <nav aria-label="Menu do painel" className="flex justify-center gap-1">
          {NAV.map((item) => (
            <button
              key={item.id}
              type="button"
              onClick={() => setSection(item.id)}
              aria-current={section === item.id ? "page" : undefined}
              className={cn(
                "flex items-center gap-2 border-b-2 px-3.5 py-4 text-sm font-medium whitespace-nowrap transition",
                section === item.id ? "border-accent text-accent" : "border-transparent text-muted hover:text-text",
              )}
            >
              {item.label}
              {!!badges[item.id] && (
                <span className="min-w-5 rounded-full bg-accent px-1.5 text-center text-[11px] font-semibold text-white">
                  {badges[item.id]}
                </span>
              )}
            </button>
          ))}
        </nav>
      </header>

      <main className="relative min-h-0 flex-1 overflow-y-auto">
        <div className="mx-auto flex min-h-full max-w-3xl flex-col px-8 py-8">
          {status.configError && (
            <Banner tone="error">
              <p className="font-medium">O config.toml tem um erro</p>
              <pre className="mt-1 text-xs whitespace-pre-wrap opacity-90">{status.configError}</pre>
              <button type="button" className="mt-2 text-xs font-semibold underline" onClick={() => void api.open_config()}>
                Abrir config.toml
              </button>
            </Banner>
          )}
          {restartNeeded && (
            <Banner tone="warning">
              <div className="flex items-center justify-between gap-4">
                <p>As mudanças valem depois de reiniciar o servidor.</p>
                <button
                  type="button"
                  className="shrink-0 rounded-lg bg-accent px-3 py-1.5 text-xs font-semibold text-white hover:bg-accent-strong"
                  onClick={async () => {
                    await run(() => api.server_restart(), "Reiniciando o servidor…");
                    setRestartNeeded(false);
                  }}
                >
                  Reiniciar agora
                </button>
              </div>
            </Banner>
          )}
          {section === "home" && <HomeSection ctx={ctx} />}
          {section === "server" && <ServerSection ctx={ctx} />}
          {section === "pair" && <PairSection ctx={ctx} />}
          {section === "devices" && <DevicesSection ctx={ctx} />}
          {section === "terminal" && <TerminalSection ctx={ctx} />}
          {section === "settings" && <SettingsSection ctx={ctx} />}
        </div>
        {toast && (
          <div
            role="status"
            className={cn(
              "fixed right-6 bottom-6 max-w-sm rounded-xl px-4 py-3 text-sm font-medium text-white shadow-lg",
              toast.tone === "error" ? "bg-critical" : "bg-[#2a1d14]",
            )}
          >
            {toast.message}
          </div>
        )}
      </main>
    </div>
  );
}

export function Banner({
  tone,
  children,
}: {
  tone: "error" | "warning" | "info";
  children: ReactNode;
}) {
  return (
    <div
      className={cn(
        "mb-5 rounded-2xl border px-4 py-3 text-sm",
        tone === "error" && "border-critical/30 bg-critical/8 text-critical",
        tone === "warning" && "border-warning/30 bg-warning/10 text-text",
        tone === "info" && "border-border bg-surface-2 text-text",
      )}
    >
      {children}
    </div>
  );
}

function OutsidePanel() {
  return (
    <div className="mx-auto flex max-w-sm flex-1 flex-col justify-center px-6 text-center">
      <h1 className="text-xl font-semibold">Painel do PC</h1>
      <p className="mt-2 text-sm text-muted">
        Esta página só funciona dentro do Paradgma no computador (Paradgma.exe). No celular, use o app normalmente.
      </p>
    </div>
  );
}
