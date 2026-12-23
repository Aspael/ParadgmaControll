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
} from "@/lib/desktop";
import { setTheme, THEMES, type ThemeId } from "@/lib/theme";
import { Icon, type IconName } from "@/components/ui/Icon";
import { cn, Spinner } from "@/components/ui/primitives";
import { DevicesSection, HomeSection, PairSection, SettingsSection, TerminalSection } from "./sections";

export type SectionId = "home" | "pair" | "devices" | "terminal" | "settings";

const NAV: { id: SectionId; label: string; icon: IconName }[] = [
  { id: "home", label: "Início", icon: "home" },
  { id: "pair", label: "Conectar celular", icon: "plug" },
  { id: "devices", label: "Aparelhos", icon: "shield" },
  { id: "terminal", label: "Terminal remoto", icon: "terminal" },
  { id: "settings", label: "Configuração", icon: "settings" },
];

export type PanelContext = {
  api: DesktopApi;
  status: DesktopStatus;
  tailscale: TailscaleInfo | null;
  devices: PairedDevice[];
  requests: TerminalRequest[];
  access: AccessInfo;
  now: number;
  go: (id: SectionId) => void;
  refresh: () => Promise<void>;
  refreshTailscale: () => Promise<void>;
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
  const [devices, setDevices] = useState<PairedDevice[]>([]);
  const [requests, setRequests] = useState<TerminalRequest[]>([]);
  const [access, setAccess] = useState<AccessInfo>({ requests: [], grants: [] });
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
    }, 0);
    const fast = setInterval(tick, 3000);
    const slow = setInterval(() => void refreshTailscale(), 20000);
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
      window.removeEventListener("paradgma:desktop", onSection);
      document.removeEventListener("visibilitychange", tick);
    };
  }, [api, refresh, refreshTailscale]);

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
    devices,
    requests,
    access,
    now,
    go: setSection,
    refresh,
    refreshTailscale,
    run,
    notify,
    restartNeeded,
    setRestartNeeded,
  };

  const badges: Partial<Record<SectionId, number>> = {
    devices: access.requests.length || devices.length,
    terminal: requests.length,
  };

  return (
    <div className="flex h-dvh overflow-hidden">
      <aside className="flex w-60 shrink-0 flex-col border-r border-border bg-surface px-3 py-5">
        <div className="mb-6 flex items-center gap-2.5 px-2">
          <span className="grid size-9 place-items-center rounded-xl bg-gradient-to-br from-[#f97316] to-[#c2410c] text-lg font-black text-white">
            P
          </span>
          <div>
            <p className="text-base leading-tight font-bold">Paradgma</p>
            <p className="text-[11px] text-muted">Painel do PC · v{status.version}</p>
          </div>
        </div>
        <nav className="space-y-1">
          {NAV.map((item) => (
            <button
              key={item.id}
              type="button"
              onClick={() => setSection(item.id)}
              className={cn(
                "flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-left text-sm font-medium transition",
                section === item.id ? "bg-accent/12 text-accent" : "text-muted hover:bg-surface-2 hover:text-text",
              )}
            >
              <Icon name={item.icon} className="size-4.5" />
              <span className="flex-1">{item.label}</span>
              {!!badges[item.id] && (
                <span
                  className={cn(
                    "min-w-5 rounded-full px-1.5 text-center text-[11px] font-semibold",
                    item.id === "terminal" || (item.id === "devices" && access.requests.length > 0)
                      ? "bg-accent text-white" : "bg-surface-2 text-muted",
                  )}
                >
                  {badges[item.id]}
                </span>
              )}
            </button>
          ))}
        </nav>
        <div className="mt-auto">
          <ServerPill state={status.server.state} port={status.server.port} />
        </div>
      </aside>

      <main className="relative flex-1 overflow-y-auto">
        <div className="mx-auto max-w-3xl px-8 py-8">
          {status.configError && (
            <Banner tone="error" icon="alert">
              <p className="font-medium">O config.toml tem um erro</p>
              <pre className="mt-1 text-xs whitespace-pre-wrap opacity-90">{status.configError}</pre>
              <button type="button" className="mt-2 text-xs font-semibold underline" onClick={() => void api.open_config()}>
                Abrir config.toml
              </button>
            </Banner>
          )}
          {restartNeeded && (
            <Banner tone="warning" icon="refresh">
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

const STATE_TEXT: Record<string, { label: string; dot: string }> = {
  running: { label: "Servidor rodando", dot: "bg-ok" },
  external: { label: "Rodando (fora do painel)", dot: "bg-ok" },
  starting: { label: "Iniciando…", dot: "bg-warning animate-pulse" },
  stopped: { label: "Servidor parado", dot: "bg-critical" },
};

export function ServerPill({ state, port }: { state: string; port: number | null }) {
  const info = STATE_TEXT[state] ?? STATE_TEXT.stopped;
  return (
    <div className="flex items-center gap-2.5 rounded-xl bg-surface-2 px-3 py-2.5">
      <span className={cn("size-2.5 rounded-full", info.dot)} />
      <div className="min-w-0">
        <p className="text-xs font-semibold">{info.label}</p>
        {port && <p className="text-[11px] text-muted">127.0.0.1:{port}</p>}
      </div>
    </div>
  );
}

export function Banner({
  tone,
  icon,
  children,
}: {
  tone: "error" | "warning" | "info";
  icon: IconName;
  children: ReactNode;
}) {
  return (
    <div
      className={cn(
        "mb-5 flex gap-3 rounded-2xl border px-4 py-3 text-sm",
        tone === "error" && "border-critical/30 bg-critical/8 text-critical",
        tone === "warning" && "border-warning/30 bg-warning/10 text-text",
        tone === "info" && "border-border bg-surface-2 text-text",
      )}
    >
      <Icon name={icon} className="mt-0.5 size-4 shrink-0" />
      <div className="min-w-0 flex-1">{children}</div>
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
