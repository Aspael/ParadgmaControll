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
import { Icon, type IconName } from "@/components/ui/Icon";
import { Logo } from "@/components/ui/Logo";
import { Button, cn, Message, Spinner } from "@/components/ui/primitives";
import { ConnectionCards } from "./ConnectionCards";
import { DevicesSection, HomeSection, PairSection, ServerSection, SettingsSection, TerminalSection } from "./sections";
import { isLanguage, setLanguage, tr } from "@/lib/i18n";
import { useLanguage } from "@/lib/useLanguage";

export type SectionId = "home" | "server" | "pair" | "devices" | "terminal" | "settings";

const NAV: { id: SectionId; label: string; icon: IconName }[] = [
  { id: "home", get label() { return tr("Início"); }, icon: "home" },
  { id: "server", get label() { return tr("Servidor"); }, icon: "server" },
  { id: "pair", get label() { return tr("Conectar celular"); }, icon: "phone" },
  { id: "devices", get label() { return tr("Aparelhos"); }, icon: "shield" },
  { id: "terminal", get label() { return tr("Terminal remoto"); }, icon: "terminal" },
  { id: "settings", get label() { return tr("Configuração"); }, icon: "settings" },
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
  useLanguage();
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
        // A janela do painel não guarda nada no navegador: o idioma também vem do PC.
        if (isLanguage(s.language)) setLanguage(s.language);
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
      // O instalador e a bandeja abrem direto numa seção: /desktop/#server.
      const start = NAV.find((n) => `#${n.id}` === window.location.hash);
      if (start) setSection(start.id);
      window.history.replaceState(null, "", window.location.pathname);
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
    <div className="flex h-dvh overflow-hidden">
      <aside className="flex w-60 shrink-0 flex-col border-r border-border bg-surface">
        <div className="px-5 py-5">
          <Logo />
        </div>
        <nav aria-label={tr("Menu do painel")} className="flex flex-1 flex-col gap-1 px-3">
          {NAV.map((item) => (
            <button
              key={item.id}
              type="button"
              onClick={() => setSection(item.id)}
              aria-current={section === item.id ? "page" : undefined}
              className={cn(
                "flex min-h-11 items-center gap-3 rounded-xl px-3 text-left text-sm font-medium transition-colors",
                section === item.id ? "bg-accent text-white" : "text-muted hover:bg-surface-2 hover:text-text",
              )}
            >
              <Icon name={item.icon} className="size-5 shrink-0" />
              <span className="flex-1">{item.label}</span>
              {!!badges[item.id] && (
                <span
                  className={cn(
                    "min-w-5 rounded-lg px-1.5 text-center text-xs font-semibold",
                    section === item.id ? "bg-white text-black" : "bg-accent text-white",
                  )}
                >
                  {badges[item.id]}
                </span>
              )}
            </button>
          ))}
        </nav>
        <p className="border-t border-border px-5 py-4 text-xs text-muted">{tr("Versão {0}", status.version)}</p>
      </aside>

      <main className="relative min-h-0 flex-1 overflow-y-auto">
        <div className="mx-auto flex min-h-full max-w-4xl flex-col px-8 py-7">
          {status.configError && (
            <Banner tone="error">
              <p className="font-medium">{tr("O config.toml tem um erro")}</p>
              <pre className="mt-1 text-xs whitespace-pre-wrap opacity-90">{status.configError}</pre>
              <button type="button" className="mt-2 text-xs font-semibold underline" onClick={() => void api.open_config()}>
                {tr("Abrir config.toml")}
              </button>
            </Banner>
          )}
          {restartNeeded && (
            <Banner tone="warning">
              <div className="flex items-center justify-between gap-4">
                <p>{tr("As mudanças valem depois de reiniciar o servidor.")}</p>
                <Button
                  icon="refresh"
                  className="shrink-0"
                  onClick={async () => {
                    await run(() => api.server_restart(), tr("Reiniciando o servidor…"));
                    setRestartNeeded(false);
                  }}
                >
                  {tr("Reiniciar agora")}
                </Button>
              </div>
            </Banner>
          )}
          {section === "home" && <HomeSection ctx={ctx} />}
          {section === "server" && (
            <>
              <ServerSection ctx={ctx} />
              <ConnectionCards ctx={ctx} />
            </>
          )}
          {section === "pair" && <PairSection ctx={ctx} />}
          {section === "devices" && <DevicesSection ctx={ctx} />}
          {section === "terminal" && <TerminalSection ctx={ctx} />}
          {section === "settings" && <SettingsSection ctx={ctx} />}
        </div>
        {toast && (
          <div className="fixed right-6 bottom-6 max-w-sm rounded-xl bg-surface">
            <Message tone={toast.tone}>{toast.message}</Message>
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
    <Message tone={tone} className="mb-5 [&:has(button)]:items-center">
      {children}
    </Message>
  );
}

function OutsidePanel() {
  return (
    <div className="mx-auto flex max-w-sm flex-1 flex-col justify-center px-6 text-center">
      <h1 className="text-xl font-semibold">{tr("Painel do PC")}</h1>
      <p className="mt-2 text-sm text-muted">
        {tr("Esta página só funciona dentro do Paradgma no computador (Paradgma.exe). No celular, use o app normalmente.")}
      </p>
    </div>
  );
}
