import { tr } from "./i18n";
// Ponte do painel do PC (Paradgma.exe / `paradgma desktop`).
// As ações são funções Python expostas só para a janela do painel pelo pywebview
// (window.pywebview.api). No celular ou num navegador comum, elas não existem.

export type ServerState = "stopped" | "starting" | "running" | "external";

export type DesktopStatus = {
  version: string;
  frozen: boolean;
  configPath: string;
  configError: string | null;
  dataDir: string;
  server: { state: ServerState; port: number | null; messages: string[] };
  mode: "tailscale" | "vps" | "local" | "lan" | null;
  ai: { provider: "" | "openai" | "anthropic"; keyVar: string | null; keyConfigured: boolean };
  terminal: { enabled: boolean; shell: "cmd" | "powershell"; codeMinutes: number };
  agents: { allowStart: boolean; allowFull: boolean };
  pairingMinutes: number;
  autostart: { supported: boolean; enabled: boolean };
  theme: string;
  language: string;
  updateCheck: boolean;
};

/** Versão mais nova publicada no GitHub. */
export type UpdateInfo = { version: string; url: string };

export type TailscaleInfo = {
  mode: string;
  installed: boolean | null;
  running?: boolean;
  ready: boolean;
  serving?: boolean;
  url: string | null;
  phoneUrl: string | null;
  problems: string[];
  warnings: string[];
};

export type PairingCode = {
  code: string;
  expiresAt: string;
  minutes: number;
  url: string | null;
  link: string | null;
  qr: string | null;
};

export type PairedDevice = { id: string; name: string; lastSeenAt: string };

export type TerminalRequest = { deviceId: string; deviceName: string; requestedAt: string };

/** Como o celular chega ao PC e os avisos do ntfy. O token nunca volta para a tela. */
export type ConnectionInfo = {
  mode: "tailscale" | "vps" | "local" | "lan";
  vpsUrl: string;
  vpnIp: string;
  vpnGateway: string;
  firewallCommand: string;
  ntfyUrl: string;
  ntfyToken: boolean;
};

/** Aparelhos que pediram para ver tela, capturar e desligar, e os já liberados. */
export type AccessInfo = {
  requests: TerminalRequest[];
  grants: { deviceId: string; expiresAt: string }[];
  /** Celular principal: liberado sem código e sem prazo. */
  primary: string | null;
};

export type AccessCode = { code: string; expiresAt: string; hours: number; deviceName: string };

export type TerminalCode = {
  code: string;
  expiresAt: string;
  minutes: number;
  deviceName: string;
  shell: string;
};

export type EditableOption = "ai.provider" | "terminal.enabled" | "terminal.shell" | "agents.allow_start" | "agents.allow_full";

export type DesktopApi = {
  status(): Promise<DesktopStatus>;
  update(): Promise<UpdateInfo | null>;
  set_update_check(on: boolean): Promise<void>;
  tailscale(): Promise<TailscaleInfo>;
  tailscale_up(): Promise<TailscaleInfo>;
  tailscale_down(): Promise<TailscaleInfo>;
  connection(): Promise<ConnectionInfo>;
  set_connection(mode: "tailscale" | "vps", url: string, vpnIp: string, vpnGateway: string): Promise<{ restartNeeded: boolean }>;
  save_ntfy(url: string, token: string): Promise<{ restartNeeded: boolean }>;
  ntfy_test(): Promise<void>;
  pair(): Promise<PairingCode>;
  devices(): Promise<PairedDevice[]>;
  revoke(id: string): Promise<PairedDevice[]>;
  access(): Promise<AccessInfo>;
  access_authorize(id: string): Promise<AccessCode>;
  access_revoke(id: string): Promise<void>;
  set_primary(id: string, on: boolean): Promise<void>;
  terminal_requests(): Promise<TerminalRequest[]>;
  terminal_authorize(id: string): Promise<TerminalCode>;
  terminal_close_all(): Promise<void>;
  set_option(key: EditableOption, value: string | boolean): Promise<{ restartNeeded: boolean }>;
  save_ai_key(provider: string, key: string): Promise<{ restartNeeded: boolean }>;
  set_autostart(on: boolean): Promise<boolean>;
  set_theme(theme: string): Promise<void>;
  set_language(language: string): Promise<void>;
  server_start(): Promise<ServerState>;
  server_stop(): Promise<ServerState>;
  server_restart(): Promise<ServerState>;
  open_config(): Promise<void>;
  open_folder(which: "data" | "logs" | "config"): Promise<void>;
  open_url(url: string): Promise<void>;
  quit(): Promise<void>;
};

declare global {
  interface Window {
    pywebview?: { api: DesktopApi };
  }
}

/** Espera a ponte do pywebview (some segundos no máximo). null fora do painel do PC. */
export function waitForDesktopApi(timeoutMs = 4000): Promise<DesktopApi | null> {
  return new Promise((resolve) => {
    if (window.pywebview?.api) return resolve(window.pywebview.api);
    const done = () => {
      window.removeEventListener("pywebviewready", done);
      clearTimeout(timer);
      resolve(window.pywebview?.api ?? null);
    };
    const timer = setTimeout(done, timeoutMs);
    window.addEventListener("pywebviewready", done);
  });
}

/** Mensagem legível de um erro vindo do Python (PanelError) ou do JavaScript. */
export function errorMessage(err: unknown): string {
  if (err && typeof err === "object" && "message" in err && typeof err.message === "string") return err.message;
  return String(err || tr("Algo deu errado."));
}

export function formatCode(code: string) {
  return `${code.slice(0, 4)} ${code.slice(4)}`;
}

export function secondsLeft(iso: string, nowMs: number) {
  return Math.max(0, Math.round((new Date(iso).getTime() - nowMs) / 1000));
}

export function formatCountdown(seconds: number) {
  const m = Math.floor(seconds / 60);
  const s = seconds % 60;
  return `${m}:${String(s).padStart(2, "0")}`;
}

export function timeAgo(iso: string, nowMs: number) {
  const seconds = Math.max(0, Math.round((nowMs - new Date(iso).getTime()) / 1000));
  if (seconds < 60) return tr("agora");
  const minutes = Math.floor(seconds / 60);
  if (minutes < 60) return tr("há {0} min", minutes);
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return tr("há {0} h", hours);
  const days = Math.floor(hours / 24);
  return tr("há {0} {1}", days, days === 1 ? tr("dia") : tr("dias"));
}
