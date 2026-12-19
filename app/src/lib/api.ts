// Cliente da API do ParadgmaControll.
// Modo demonstração (Ajustes) usa dados simulados; desligado, chama o FastAPI na mesma origem.
// O padrão vem de NEXT_PUBLIC_API_MODE (ver src/lib/mode.ts).

import { isDemoMode } from "./mode";
import {
  mockApps,
  mockDashboard,
  mockDevices,
  mockHistory,
  mockInsight,
  mockIntegrations,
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
  ProcessInfo,
  Screenshot,
  TaskEvent,
  TaskSummary,
  VolumeState,
} from "./types";


const delay = (ms = 350) => new Promise<void>((r) => setTimeout(r, ms));

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, {
    credentials: "same-origin",
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  if (!res.ok) throw new Error(`Erro ${res.status} em ${path}`);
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
    if (mockProcesses.find((p) => p.pid === pid)?.protected) throw new Error("Processo protegido.");
    return;
  }
  return request(`/api/processes/${pid}/stop`, { method: "POST" });
}

export async function getHistory(): Promise<TaskSummary[]> {
  if (isDemoMode()) return delay().then(() => mockHistory);
  return request("/api/tasks");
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
    if (code.trim().length < 8) throw new Error("Código inválido ou expirado.");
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
// Integrações com ambientes de agentes (OpenCode, Claude Code, LangGraph, Python).
// Previstas para a v0.4: o ParadgmaControll expõe suas ferramentas como servidor MCP
// e o Permission Engine continua valendo para qualquer agente conectado.

export async function getIntegrations(): Promise<Integration[]> {
  if (isDemoMode()) {
    await delay();
    return Object.entries(mockIntegrations).map(([id, connected]) => ({ id: id as IntegrationId, connected }));
  }
  return request("/api/integrations");
}

export async function setIntegrationConnected(id: IntegrationId, connected: boolean): Promise<void> {
  if (isDemoMode()) {
    await delay(700);
    mockIntegrations[id] = connected;
    return;
  }
  return request(`/api/integrations/${id}/${connected ? "connect" : "disconnect"}`, { method: "POST" });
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
