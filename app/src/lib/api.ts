// Cliente da API do Paradgma.
// Modo demonstração (Ajustes) usa dados simulados; desligado, chama o FastAPI na mesma origem.
// O padrão vem de NEXT_PUBLIC_API_MODE (ver src/lib/mode.ts).

import { tr } from "./i18n";
import { isDemoMode } from "./mode";
import {
  mockApps,
  mockDashboard,
  mockDevices,
  mockHistory,
  mockInsight,
  mockIntegrations,
  mockSessionBanner,
  mockNeurix,
  mockProcesses,
  mockVolume,
  runMockTask,
} from "./mock";
import type {
  Dashboard,
  Device,
  InstalledApp,
  Insight,
  Integration,
  IntegrationId,
  NeurixCost,
  NeurixHardware,
  NeurixOptimized,
  NeurixStatus,
  ProcessInfo,
  ScreenMessage,
  ScreenSession,
  Screenshot,
  SessionBanner,
  ChatEvent,
  ChatLevel,
  ChatOptions,
  ShutdownSchedule,
  AccessStatus,
  TaskEvent,
  TerminalOpened,
  TerminalOutput,
  TerminalStatus,
  TaskSummary,
  VolumeState,
} from "./types";


const delay = (ms = 350) => new Promise<void>((r) => setTimeout(r, ms));

export async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, {
    credentials: "same-origin",
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  if (res.status === 401 && typeof window !== "undefined" && !window.location.pathname.startsWith("/pair")) {
    // Aparelho ainda não pareado (ou sessão expirada): vai para o pareamento.
    // Navegação completa de propósito: fora de componente (sem useRouter) e limpa o estado.
    // eslint-disable-next-line @next/next/no-location-assign-relative-destination
    window.location.assign("/pair/");
  }
  if (!res.ok) {
    // A API responde {"detail": "mensagem em português"}; mostra como texto puro.
    let message = tr("Erro {0}", res.status);
    try {
      const body = (await res.json()) as { detail?: unknown };
      if (typeof body.detail === "string") message = body.detail;
    } catch {
      // resposta sem JSON
    }
    throw new Error(message);
  }
  return res.status === 204 ? (undefined as T) : ((await res.json()) as T);
}

export async function getDashboard(): Promise<Dashboard> {
  if (isDemoMode()) return delay().then(mockDashboard);
  return request("/api/dashboard");
}

export async function getInsight(dashboard: Dashboard): Promise<Insight> {
  if (isDemoMode()) return delay(900).then(() => mockInsight(dashboard));
  return request("/api/dashboard/insight");
}

export async function getApps(): Promise<InstalledApp[]> {
  if (isDemoMode()) return delay().then(() => mockApps);
  return request("/api/apps");
}

export async function openApp(id: string): Promise<void> {
  if (isDemoMode()) return delay(500);
  return request(`/api/apps/${encodeURIComponent(id)}/open`, { method: "POST" });
}

export async function getProcesses(): Promise<ProcessInfo[]> {
  if (isDemoMode()) return delay().then(() => mockProcesses.map((p) => ({ ...p })));
  return request("/api/processes");
}

/** Parar um processo: ação direta do usuário, sempre depois do pop-up "Deseja realmente parar?". */
export async function stopProcess(pid: number): Promise<void> {
  if (isDemoMode()) {
    await delay(700);
    if (mockProcesses.find((p) => p.pid === pid)?.protected) throw new Error(tr("Processo protegido."));
    return;
  }
  return request(`/api/processes/${pid}/stop`, { method: "POST" });
}

export async function getHistory(): Promise<TaskSummary[]> {
  if (isDemoMode()) return delay().then(() => mockHistory);
  return request("/api/tasks");
}

/** A versão do PC e, se houver, a mais nova publicada. */
export async function getUpdate(): Promise<{ current: string; latest: string | null } | null> {
  return isDemoMode() ? null : request("/api/update");
}

export async function getDevices(): Promise<Device[]> {
  if (isDemoMode()) return delay().then(() => mockDevices);
  return request("/api/devices");
}

export async function revokeDevice(id: string): Promise<void> {
  if (isDemoMode()) return delay();
  return request(`/api/devices/${encodeURIComponent(id)}`, { method: "DELETE" });
}

export async function pair(code: string): Promise<void> {
  if (isDemoMode()) {
    await delay(600);
    if (code.trim().length < 8) throw new Error(tr("Código inválido ou expirado."));
    return;
  }
  return request("/api/pair", { method: "POST", body: JSON.stringify({ code }) });
}

// ---------------------------------------------------------------------------
// Tarefas (mini conversa)

export interface TaskHandle {
  decide(confirmationId: string, approved: boolean): Promise<void>;
  cancel(): Promise<void>;
}

export function startTask(text: string, onEvent: (e: TaskEvent) => void): TaskHandle {
  return isDemoMode() ? startMockTask(text, onEvent) : startLiveTask(text, onEvent);
}

function startMockTask(text: string, onEvent: (e: TaskEvent) => void): TaskHandle {
  const controller = new AbortController();
  const pending = new Map<string, (approved: boolean) => void>();
  void runMockTask(
    text,
    onEvent,
    (id) => new Promise<boolean>((resolve) => pending.set(id, resolve)),
    controller.signal,
  );
  return {
    async decide(id, approved) {
      pending.get(id)?.(approved);
      pending.delete(id);
    },
    async cancel() {
      controller.abort();
      // Libera uma confirmação pendente como negada.
      pending.forEach((resolve) => resolve(false));
      pending.clear();
    },
  };
}

function startLiveTask(text: string, onEvent: (e: TaskEvent) => void): TaskHandle {
  let taskId: string | null = null;
  let source: EventSource | null = null;

  const ready = request<{ id: string }>("/api/tasks", {
    method: "POST",
    body: JSON.stringify({ request: text }),
  }).then(({ id }) => {
    taskId = id;
    // EventSource reconecta sozinho e envia Last-Event-ID.
    source = new EventSource(`/api/tasks/${encodeURIComponent(id)}/events`, {
      withCredentials: true,
    });
    source.onmessage = (msg) => {
      const event = JSON.parse(msg.data) as TaskEvent;
      onEvent(event);
      if (["task.completed", "task.failed", "task.cancelled"].includes(event.type)) {
        source?.close();
      }
    };
  });
  ready.catch((err) => onEvent({ type: "task.failed", error: String(err) }));

  return {
    async decide(confirmationId, approved) {
      await ready;
      await request(
        `/api/tasks/${taskId}/confirmations/${encodeURIComponent(confirmationId)}`,
        { method: "POST", body: JSON.stringify({ approved }) },
      );
    },
    async cancel() {
      await ready;
      await request(`/api/tasks/${taskId}/cancel`, { method: "POST" });
    },
  };
}

// ---------------------------------------------------------------------------
// Integrações (Claude Code, Codex, OpenCode e Ollama).
// O Paradgma expõe suas ferramentas como servidor MCP
// e o Permission Engine continua valendo para qualquer integração conectada.

const INTEGRATION_IDS: IntegrationId[] = ["claude_code", "codex", "opencode", "ollama"];

/** Integrações detectadas no PC. `refresh` ignora o cache de 15 s da API. */
export async function getIntegrations(refresh = false): Promise<Integration[]> {
  if (isDemoMode()) {
    await delay();
    return mockIntegrations.map((i) => ({ ...i }));
  }
  const found = await request<Integration[]>(`/api/integrations${refresh ? "?refresh=true" : ""}`);
  // Só as integrações da tela, nesta ordem (a API também conhece outras).
  return INTEGRATION_IDS.flatMap((id) => found.filter((i) => i.id === id));
}

/** Testa o endereço do servidor e guarda no config.toml do PC. Devolve o estado atualizado. */
/** Handshake com o programa no PC e o banner da sessão. */
export async function getSessionBanner(id: IntegrationId, session: string | null): Promise<SessionBanner> {
  if (isDemoMode()) return delay(400).then(() => mockSessionBanner(id));
  return request(`/api/integrations/${id}/session${session ? `?session=${encodeURIComponent(session)}` : ""}`);
}

// --- Ligar computador ---

/** fixed: definido no config.toml do PC, o celular não muda. */
export type WakeDevice = { url: string | null; fixed: boolean };

let demoWakeUrl: string | null = null;
// Cópia no celular: o botão continua funcionando se o PC desligar com o app aberto.
const WAKE_KEY = "paradgma-wake-url";

function rememberWake(device: WakeDevice): WakeDevice {
  const { url } = device;
  if (url) localStorage.setItem(WAKE_KEY, url);
  else localStorage.removeItem(WAKE_KEY);
  return device;
}

export async function getWakeUrl(): Promise<WakeDevice> {
  if (isDemoMode()) return delay().then(() => ({ url: demoWakeUrl, fixed: false }));
  try {
    // Com o PC desligado o pedido pode ficar preso: 4 s bastam.
    return rememberWake(await request<WakeDevice>("/api/wake", { signal: AbortSignal.timeout(4000) }));
  } catch (e) {
    const saved = localStorage.getItem(WAKE_KEY);
    if (saved) return { url: saved, fixed: false };
    throw e;
  }
}

export async function saveWakeUrl(url: string): Promise<WakeDevice> {
  if (isDemoMode()) return delay().then(() => ({ url: (demoWakeUrl = url), fixed: false }));
  return rememberWake(await request<WakeDevice>("/api/wake", { method: "PUT", body: JSON.stringify({ url }) }));
}

export async function removeWakeUrl(): Promise<WakeDevice> {
  if (isDemoMode()) return delay().then(() => ({ url: (demoWakeUrl = null), fixed: false }));
  await request("/api/wake", { method: "DELETE" });
  return rememberWake({ url: null, fixed: false });
}

// --- Chat com os programas de IA ---

const demoChanges = (turn: number): ChatEvent => ({
  type: "changes", turn, total: 2, commands: false,
  files: [{ path: "notas.txt", kind: "modified", can: true }, { path: "lista.txt", kind: "created", can: true }],
});
const demoAiChat = { id: null as string | null, events: [] as ChatEvent[], busy: false };

export async function getChatOptions(id: IntegrationId): Promise<ChatOptions> {
  if (isDemoMode()) {
    await delay(300);
    demoAiChat.id = null;
    demoAiChat.events = [];
    return {
      ready: true, reason: null, models: id === "ollama" ? ["qwen3:4b"] : ["modelo-a", "modelo-b"],
      levels: id === "ollama" ? ["read"] : ["read", "edit"], folders: ["vazia", tr("Documentos")],
      commandsLocked: id !== "ollama", current: null,
    };
  }
  return request(`/api/integrations/${id}/chat`);
}

export async function sendChat(
  id: IntegrationId,
  body: { chat: string | null; text: string; model: string | null; level: ChatLevel; folder: string | null },
): Promise<{ id: string }> {
  if (isDemoMode()) {
    demoAiChat.id ??= "demo";
    demoAiChat.busy = true;
    const steps: ChatEvent[] = [
      { type: "user.message", text: body.text },
      { type: "session.start", sessionId: "demonstracao", model: body.model ?? "modelo-a", tools: ["Read"] },
      { type: "tool.call", id: String(demoAiChat.events.length), name: "Read", input: "notas.txt" },
      { type: "tool.result", id: String(demoAiChat.events.length), ok: true, output: tr("Exemplo de arquivo.") },
      ...tr("Modo demonstração: nada foi enviado ao PC.").split(/(?<= )/).map((text): ChatEvent => ({ type: "message.delta", text })),
      { type: "message.end" },
      { type: "usage", used: 12_000, limit: 200_000, cost: 0.01, costKind: "estimated" },
      ...(body.level === "read" ? [] : [demoChanges(demoAiChat.events.filter((e) => e.type === "changes").length)]),
      { type: "turn.end", ok: true, stopped: false },
    ];
    void (async () => {
      for (const step of steps) {
        demoAiChat.events.push(step);
        await delay(120);
      }
      demoAiChat.busy = false;
    })();
    return { id: demoAiChat.id };
  }
  return request(`/api/integrations/${id}/chat/messages`, { method: "POST", body: JSON.stringify(body) });
}

export async function readChat(
  id: IntegrationId,
  chat: string,
  after: number,
  signal: AbortSignal,
): Promise<{ events: ChatEvent[]; next: number; busy: boolean }> {
  if (isDemoMode()) {
    await delay(150);
    return { events: demoAiChat.events.slice(after), next: demoAiChat.events.length, busy: demoAiChat.busy };
  }
  return request(`/api/integrations/${id}/chat/events?chat=${encodeURIComponent(chat)}&after=${after}`, { signal });
}

export async function stopChat(id: IntegrationId, chat: string): Promise<void> {
  if (isDemoMode()) return;
  return request(`/api/integrations/${id}/chat/stop`, { method: "POST", body: JSON.stringify({ chat }) });
}

/** files = posições na lista do evento "changes"; null = todos. O resultado chega como evento. */
export async function revertChat(id: IntegrationId, chat: string, turn: number, files: number[] | null): Promise<void> {
  if (isDemoMode()) {
    demoAiChat.events.push({ type: "changes.reverted", turn, done: files ?? [0, 1], failed: [] });
    return;
  }
  await request(`/api/integrations/${id}/chat/revert`, { method: "POST", body: JSON.stringify({ chat, turn, files }) });
}

export async function connectIntegration(id: IntegrationId, url: string): Promise<Integration> {
  if (isDemoMode()) return demoIntegration(id, { connected: true, running: true, server: { url, online: true, error: null } });
  return request(`/api/integrations/${id}/connect`, { method: "POST", body: JSON.stringify({ url }) });
}

export async function disconnectIntegration(id: IntegrationId): Promise<Integration> {
  if (isDemoMode()) return demoIntegration(id, { connected: false, running: false, server: null });
  return request(`/api/integrations/${id}/disconnect`, { method: "POST" });
}

/** Inicia o servidor no PC (comando fixo na API). Sempre depois do pop-up de confirmação. */
export async function startIntegration(id: IntegrationId): Promise<Integration> {
  if (isDemoMode()) {
    const url = id === "ollama" ? "http://127.0.0.1:11434" : "http://127.0.0.1:4096";
    return demoIntegration(id, { running: true, start: null, canStop: true, server: { url, online: true, error: null } });
  }
  return request(`/api/integrations/${id}/start`, { method: "POST" });
}

export async function stopIntegration(id: IntegrationId): Promise<Integration> {
  if (isDemoMode()) return demoIntegration(id, { running: false, start: "ready", canStop: false, server: null });
  return request(`/api/integrations/${id}/stop`, { method: "POST" });
}

async function demoIntegration(id: IntegrationId, change: Partial<Integration>): Promise<Integration> {
  await delay(700);
  const item = mockIntegrations.find((i) => i.id === id);
  if (!item) throw new Error(tr("Integração não encontrada."));
  return { ...Object.assign(item, change) };
}

// ---------------------------------------------------------------------------
// Neurix: tokens, custo e hardware (o pacote roda no PC, chamado pela API).

export async function getNeurixStatus(): Promise<NeurixStatus> {
  if (isDemoMode()) return delay().then(() => mockNeurix.status);
  return request("/api/neurix");
}

export async function getNeurixCost(text: string, outputTokens: number, calls: number): Promise<NeurixCost[]> {
  if (isDemoMode()) return delay(900).then(() => mockNeurix.cost);
  return request("/api/neurix/cost", { method: "POST", body: JSON.stringify({ text, outputTokens, calls }) });
}

export async function optimizeWithNeurix(text: string): Promise<NeurixOptimized> {
  if (isDemoMode()) return delay(900).then(() => mockNeurix.optimized);
  return request("/api/neurix/optimize", { method: "POST", body: JSON.stringify({ text }) });
}

export async function getNeurixHardware(): Promise<NeurixHardware> {
  if (isDemoMode()) return delay(900).then(() => mockNeurix.hardware);
  return request("/api/neurix/hardware");
}

// ---------------------------------------------------------------------------
// Ferramentas de controle do PC (botões diretos, sem IA).
// Risco baixo (volume, bloquear) executa direto; suspender, desligar e
// captura de tela só são chamados depois do pop-up de confirmação.

export async function getVolume(): Promise<VolumeState> {
  if (isDemoMode()) return delay(250).then(() => ({ ...mockVolume }));
  return request("/api/volume");
}

export async function setVolume(state: Partial<VolumeState>): Promise<VolumeState> {
  if (isDemoMode()) {
    await delay(150);
    if (state.level !== undefined) mockVolume.level = Math.max(0, Math.min(100, Math.round(state.level)));
    if (state.muted !== undefined) mockVolume.muted = state.muted;
    return { ...mockVolume };
  }
  return request("/api/volume", { method: "PUT", body: JSON.stringify(state) });
}

export async function lockPc(): Promise<void> {
  if (isDemoMode()) return delay(500);
  return request("/api/power/lock", { method: "POST" });
}

export async function suspendPc(): Promise<void> {
  if (isDemoMode()) return delay(700);
  return request("/api/power/suspend", { method: "POST" });
}

/** Agenda o desligamento com 60 s de atraso. */
export async function shutdownPc(): Promise<void> {
  if (isDemoMode()) return delay(700);
  return request("/api/power/shutdown", { method: "POST" });
}

export async function cancelShutdown(): Promise<void> {
  if (isDemoMode()) return delay(400);
  return request("/api/power/shutdown/cancel", { method: "POST" });
}

export async function takeScreenshot(): Promise<Screenshot> {
  if (isDemoMode()) return delay(900).then(() => ({ url: null, takenAt: new Date().toISOString() }));
  return request("/api/screenshot", { method: "POST" });
}

// --- Pareamento por tempo (ver tela, captura, desligar, agendar) ---

const demoAccess: AccessStatus = { grantedUntil: null, pending: false, hours: 24, codeMinutes: 5 };
let demoSchedule: ShutdownSchedule = { at: null, warning: false };

export async function getAccess(): Promise<AccessStatus> {
  if (isDemoMode()) return delay(200).then(() => ({ ...demoAccess }));
  return request("/api/access");
}

export async function requestAccess(): Promise<void> {
  if (isDemoMode()) {
    demoAccess.pending = true;
    return delay(400);
  }
  return request("/api/access/request", { method: "POST" });
}

export async function redeemAccess(code: string): Promise<AccessStatus> {
  if (isDemoMode()) {
    await delay(500);
    demoAccess.grantedUntil = new Date(Date.now() + demoAccess.hours * 3600_000).toISOString();
    demoAccess.pending = false;
    return { ...demoAccess };
  }
  return request("/api/access/redeem", { method: "POST", body: JSON.stringify({ code }) });
}

// --- Desligamento agendado (dia e hora exatos) ---

export async function getShutdownSchedule(): Promise<ShutdownSchedule> {
  if (isDemoMode()) return delay(200).then(() => demoSchedule);
  return request("/api/power/schedule");
}

export async function scheduleShutdown(at: Date): Promise<ShutdownSchedule> {
  if (isDemoMode()) {
    demoSchedule = { at: at.toISOString(), warning: false };
    return delay(400).then(() => demoSchedule);
  }
  return request("/api/power/schedule", { method: "PUT", body: JSON.stringify({ at: at.toISOString() }) });
}

export async function cancelShutdownSchedule(): Promise<ShutdownSchedule> {
  demoSchedule = { at: null, warning: false };
  if (isDemoMode()) await delay(400);
  else await request("/api/power/schedule", { method: "DELETE" });
  return { at: null, warning: false };
}

// --- Tela remota (somente visualização) + chat entre os aparelhos que estão vendo ---

/** URL do próximo quadro da tela; null na demonstração. `n` evita o cache. */
export function screenFrameUrl(n: number): string | null {
  return isDemoMode() ? null : `/api/screen/frame.jpg?n=${n}`;
}

// Demonstração: um "notebook" também está vendo e responde.
const demoChat: ScreenMessage[] = [];
let demoId = 0;
function demoMessage(deviceName: string, text: string, mine: boolean): ScreenMessage {
  const m = { id: ++demoId, deviceName, text, sentAt: new Date().toISOString(), mine };
  demoChat.push(m);
  return m;
}

export async function getScreenSession(after: number): Promise<ScreenSession> {
  if (isDemoMode()) {
    await delay(150);
    return {
      viewers: [
        { id: "me", name: tr("Este aparelho"), current: true },
        { id: "nb", name: "Notebook (Firefox Windows)", current: false },
      ],
      messages: demoChat.filter((m) => m.id > after),
    };
  }
  return request(`/api/screen/session?after=${after}`);
}

export async function sendScreenChat(text: string): Promise<ScreenMessage> {
  if (isDemoMode()) {
    await delay(200);
    const mine = demoMessage(tr("Este aparelho"), text.trim(), true);
    setTimeout(() => demoMessage(tr("PC (MEU-PC)"), tr("Recebido aqui no PC!"), false), 1500);
    return mine;
  }
  return request("/api/screen/chat", { method: "POST", body: JSON.stringify({ text }) });
}

/** Avisa que este aparelho saiu (o aviso no PC some quando ninguém mais está vendo). */
export async function leaveScreen(): Promise<void> {
  if (isDemoMode()) return;
  await request("/api/screen/leave", { method: "POST", keepalive: true }).catch(() => undefined);
}

// --- Terminal remoto ---
// O celular pede acesso; no PC, `paradgma remote terminal authorize` mostra a senha.
// As rotas usam o token da sessão (X-Terminal-Token), que só existe na memória da página.
// Um 401 aqui quer dizer "sessão do terminal encerrada", não "aparelho não pareado":
// por isso não usam request(), que leva ao pareamento.

async function terminalRequest<T>(path: string, init: RequestInit = {}, token?: string): Promise<T> {
  const res = await fetch(path, {
    credentials: "same-origin",
    ...init,
    headers: { "Content-Type": "application/json", ...(token ? { "X-Terminal-Token": token } : {}) },
  });
  if (!res.ok) {
    let message = tr("Erro {0}", res.status);
    try {
      const body = (await res.json()) as { detail?: unknown };
      if (typeof body.detail === "string") message = body.detail;
    } catch {
      // resposta sem JSON
    }
    throw new TerminalApiError(res.status, message);
  }
  return res.status === 204 ? (undefined as T) : ((await res.json()) as T);
}

export class TerminalApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}

// Demonstração: um "cmd" de mentira que só repete o que é digitado. Nada é executado.
const demoTerm = { buf: "", line: "", waiters: [] as (() => void)[], closed: null as string | null };
const DEMO_PROMPT = "C:\\Users\\voce>";
function demoEmit(text: string) {
  demoTerm.buf += text;
  demoTerm.waiters.splice(0).forEach((w) => w());
}

export async function getTerminalStatus(): Promise<TerminalStatus> {
  if (isDemoMode()) {
    await delay(200);
    return { enabled: true, shell: "cmd", sessionMinutes: 30, idleMinutes: 10, codeMinutes: 5, pending: false };
  }
  return terminalRequest("/api/terminal/status");
}

export async function requestTerminal(): Promise<void> {
  if (isDemoMode()) return delay(400);
  return terminalRequest("/api/terminal/request", { method: "POST" });
}

export async function openTerminal(code: string, cols: number, rows: number): Promise<TerminalOpened> {
  if (isDemoMode()) {
    await delay(600);
    if (code.replace(/[^a-z0-9]/gi, "").length !== 8) throw new TerminalApiError(403, tr("Senha inválida ou expirada. Gere outra no PC."));
    demoTerm.buf = "";
    demoTerm.line = "";
    demoTerm.closed = null;
    demoEmit(
      tr("Microsoft Windows [versão 10.0]\r\n(c) Microsoft Corporation. Todos os direitos reservados.\r\n\r\n") +
        tr("\u001b[33mModo demonstração: nada é executado no PC.\u001b[0m\r\n\r\n") +
        DEMO_PROMPT,
    );
    return { token: "demo", shell: "cmd", sessionMinutes: 30, idleMinutes: 10 };
  }
  return terminalRequest("/api/terminal/open", { method: "POST", body: JSON.stringify({ code, cols, rows }) });
}

export async function readTerminal(token: string, after: number, signal?: AbortSignal): Promise<TerminalOutput> {
  if (isDemoMode()) {
    if (demoTerm.buf.length <= after && !demoTerm.closed) {
      await new Promise<void>((resolve) => {
        const t = setTimeout(resolve, 20000);
        demoTerm.waiters.push(() => {
          clearTimeout(t);
          resolve();
        });
        signal?.addEventListener("abort", () => resolve());
      });
    }
    return { data: demoTerm.buf.slice(after), next: demoTerm.buf.length, closed: !!demoTerm.closed, reason: demoTerm.closed };
  }
  return terminalRequest(`/api/terminal/output?after=${after}&wait=20`, { signal }, token);
}

export async function sendTerminalInput(token: string, data: string): Promise<void> {
  if (isDemoMode()) {
    for (const ch of data) {
      if (ch === "\r") {
        const cmd = demoTerm.line.trim();
        demoTerm.line = "";
        demoEmit("\r\n" + (cmd ? tr("'{0}' não foi executado (modo demonstração).\r\n", cmd) : "") + "\r\n" + DEMO_PROMPT);
      } else if (ch === "\x7f") {
        if (demoTerm.line) {
          demoTerm.line = demoTerm.line.slice(0, -1);
          demoEmit("\b \b");
        }
      } else if (ch === "\x03") {
        demoTerm.line = "";
        demoEmit("^C\r\n\r\n" + DEMO_PROMPT);
      } else if (ch >= " ") {
        demoTerm.line += ch;
        demoEmit(ch);
      }
    }
    return;
  }
  return terminalRequest("/api/terminal/input", { method: "POST", body: JSON.stringify({ data }) }, token);
}

export async function resizeTerminal(token: string, cols: number, rows: number): Promise<void> {
  if (isDemoMode()) return;
  await terminalRequest("/api/terminal/resize", { method: "POST", body: JSON.stringify({ cols, rows }) }, token).catch(
    () => undefined,
  );
}

/** Encerra a sessão (ao fechar a tela do terminal). */
export async function closeTerminal(token: string): Promise<void> {
  if (isDemoMode()) {
    demoTerm.closed = tr("Sessão encerrada no celular.");
    demoEmit("");
    return;
  }
  await terminalRequest("/api/terminal/close", { method: "POST", keepalive: true }, token).catch(() => undefined);
}
