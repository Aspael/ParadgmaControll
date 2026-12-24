// Tipos compartilhados com a API do Paradgma (ver docs/pt/arquitetura.md).

export type AlertLevel = "ok" | "warning" | "critical";

export type MetricKey = "cpu" | "ram" | "disk" | "temperature" | "battery";

export interface MetricAlert {
  metric: MetricKey;
  level: Exclude<AlertLevel, "ok">;
  /** Texto gerado pelo CÓDIGO a partir das regras, nunca pela IA. */
  message: string;
  /** Ação sugerida pelo código (botão), opcional. */
  action?: { label: string; href: string };
}

export interface Dashboard {
  hostname: string;
  cpuPercent: number;
  ramPercent: number;
  ramUsedGb: number;
  ramTotalGb: number;
  diskPercent: number;
  diskFreeGb: number;
  /** null quando o hardware não expõe o sensor. */
  temperatureC: number | null;
  /** null em desktops sem bateria. */
  batteryPercent: number | null;
  batteryCharging: boolean | null;
  alerts: MetricAlert[];
  updatedAt: string;
}

export interface Insight {
  /** Texto curto escrito pela IA (sem ferramentas). Exibir sempre como texto puro. */
  text: string;
  generatedAt: string;
}

export const APP_CATEGORIES = [
  "browser",
  "code_editor",
  "music",
  "video",
  "communication",
  "game",
  "office",
  "other",
] as const;

export type AppCategory = (typeof APP_CATEGORIES)[number];

export interface InstalledApp {
  id: string;
  displayName: string;
  publisher: string | null;
  category: AppCategory;
  categorySource: "local" | "ai" | "user";
  running: boolean;
  /** Ícone extraído do executável pelo back-end (PNG). null → ícone gerado na interface. */
  iconUrl: string | null;
}

export interface ProcessInfo {
  pid: number;
  name: string;
  cpuPercent: number;
  memoryMb: number;
  /** Processo do sistema ou do próprio Paradgma: não pode ser parado. */
  protected: boolean;
}

export type RiskLevel = "read" | "low" | "medium" | "high" | "critical";

export interface Confirmation {
  id: string;
  tool: string;
  risk: RiskLevel;
  /** Resumo gerado pelo CÓDIGO com a ação e os argumentos reais. */
  summary: string;
  /** Aviso extra, ex.: desligar encerra o acesso remoto. */
  warning?: string;
  expiresAt: string;
}

export type TaskEvent =
  | { type: "task.started"; request: string }
  | { type: "plan.created"; steps: string[] }
  | { type: "tool.requested"; tool: string; risk: RiskLevel }
  | { type: "confirmation.needed"; confirmation: Confirmation }
  | { type: "confirmation.result"; confirmationId: string; approved: boolean }
  | { type: "tool.completed"; tool: string; resultSummary: string }
  | { type: "tool.failed"; tool: string; error: string }
  | { type: "message"; text: string }
  | { type: "task.completed"; result: string }
  | { type: "task.failed"; error: string }
  | { type: "task.cancelled" };

export interface TaskSummary {
  id: string;
  request: string;
  status: "running" | "completed" | "failed" | "cancelled";
  result: string | null;
  createdAt: string;
}

export interface Device {
  id: string;
  name: string;
  lastSeenAt: string;
  current: boolean;
}

export type IntegrationId = "claude_code" | "codex" | "opencode" | "ollama";

export interface IntegrationServer {
  url: string;
  online: boolean;
  /** Ex.: endereço fora do PC/tailnet (não é testado). */
  error: string | null;
}

/** Detectado automaticamente no PC (só leitura). */
export interface Integration {
  id: IntegrationId;
  /** Há um endereço de servidor guardado no config.toml. */
  connected: boolean;
  installed: boolean;
  version: string | null;
  /** Claude Code: há sessões ativas. OpenCode/Ollama: servidor rodando. */
  running: boolean;
  sessions: number;
  busySessions: number;
  server: IntegrationServer | null;
  /** Iniciar pelo celular: pronto, falta liberar no PC ou há um endereço salvo. */
  start: "ready" | "disabled" | "address" | null;
  /** O servidor foi iniciado pelo Paradgma. */
  canStop: boolean;
}

export type SessionState =
  | "idle"
  | "ready"
  | "streaming"
  | "awaiting_approval"
  | "awaiting_input"
  | "reconnecting"
  | "no_session"
  | "locked"
  | "offline"
  | "error";

/** Recurso pedido no handshake; ok = false quando o programa não informa. */
export interface SessionCapability {
  id: "session" | "model" | "permission" | "sandbox" | "context" | "cost" | "state" | "approval";
  ok: boolean;
  note: string | null;
}

/** Mesmo formato para todos os programas; cada adaptador da API preenche o que o seu informa. */
export interface SessionBanner {
  id: IntegrationId;
  protocol: string;
  version: string | null;
  state: SessionState;
  sessionId: string | null;
  sessions: { id: string; state: SessionState }[];
  model: string | null;
  /** native = o nome que o próprio programa usa. */
  permission: { id: string; native: string } | null;
  sandbox: { id: string; native: string; network: boolean } | null;
  context: { used: number | null; limit: number } | null;
  cost: { usd: number; kind: "reported" | "estimated" | "local" } | null;
  tokens: { input: number; cached: number; output: number } | null;
  /** Só daquele programa: regras e hooks, agente, quantização... */
  extras: { label: string; value: string }[];
  note: string | null;
  capabilities: SessionCapability[];
  pollSeconds: number;
}

export type ChangedFile = { path: string; kind: "created" | "modified" | "deleted"; can: boolean };

/** Evento do chat, igual para todos os programas (a API traduz a saída de cada um). */
export type ChatEvent =
  | { type: "user.message"; text: string }
  | { type: "session.start"; sessionId: string | null; model: string | null; tools: string[] }
  | { type: "message.delta"; text: string }
  | { type: "message.end" }
  | { type: "tool.call"; id: string; name: string; input: string }
  | { type: "tool.result"; id: string; ok: boolean; output: string }
  | { type: "tool.denied"; name: string }
  | { type: "usage"; used: number | null; limit: number | null; cost: number | null; costKind: string | null }
  /** Arquivos que a resposta mudou; commands = comandos também rodaram (fora da pasta não são vistos). */
  | { type: "changes"; turn: number; total: number; commands: boolean; files: ChangedFile[] }
  | { type: "changes.reverted"; turn: number; done: number[]; failed: { index: number; reason: string }[] }
  | { type: "error"; text: string }
  | { type: "turn.end"; ok: boolean; stopped: boolean };

/** read = só lê; edit = altera arquivos da pasta; commands = também roda comandos; full = o PC inteiro. */
export type ChatLevel = "read" | "edit" | "commands" | "full";

export interface ChatOptions {
  ready: boolean;
  reason: string | null;
  models: string[];
  levels: ChatLevel[];
  folders: string[];
  /** Este programa aceita comandos e acesso completo, mas os dois estão desligados no PC. */
  commandsLocked: boolean;
  current: { id: string; sessionId: string | null; folder: string | null; busy: boolean } | null;
}

/** Neurix (npm aspael-neurix), rodando no PC. */
export interface NeurixStatus {
  available: boolean;
  version: string | null;
  reason: string | null;
}

export interface NeurixCost {
  id: string;
  name: string;
  inputTokens: number;
  /** false = estimativa (o provedor não publica o tokenizer). */
  exact: boolean;
  fits: boolean;
  /** brl = null quando não há cotação do dólar. */
  total: { usd: number; brl: number | null };
}

export interface NeurixOptimized {
  originalTokens: number;
  optimizedTokens: number;
  savedPct: number;
  text: string;
  issues: { kind: string; tokensSaved: number; applied: boolean }[];
}

export interface NeurixHardware {
  cpu: string | null;
  ramGb: number | null;
  gpus: { name: string | null; vramGb: number | null; integrated: boolean }[];
  bestModel: string | null;
  installedModels: string[];
}

export interface VolumeState {
  /** 0–100 */
  level: number;
  muted: boolean;
}

export interface ScreenViewer {
  id: string;
  name: string;
  /** true = este aparelho */
  current: boolean;
}

export interface ScreenMessage {
  id: number;
  deviceName: string;
  /** Texto puro (sempre exibido como texto, nunca como HTML). */
  text: string;
  sentAt: string;
  mine: boolean;
}

export interface ScreenSession {
  viewers: ScreenViewer[];
  messages: ScreenMessage[];
}

export interface Screenshot {
  /** URL da imagem servida pela API (mesma origem). null na demonstração. */
  url: string | null;
  takenAt: string;
}

// --- Terminal remoto (desligado por padrão; liberado por senha gerada no PC) ---

/** Pareamento por tempo que libera ver tela, captura e desligamento neste aparelho. */
export interface AccessStatus {
  /** ISO 8601; null = precisa do código do PC. */
  grantedUntil: string | null;
  pending: boolean;
  hours: number;
  codeMinutes: number;
}

export interface ShutdownSchedule {
  /** ISO 8601; null = nada agendado. */
  at: string | null;
  /** true = o Windows já está nos segundos finais (ainda dá para cancelar). */
  warning: boolean;
}

export interface TerminalStatus {
  /** false = o dono do PC não ativou [terminal] enabled no config.toml. */
  enabled: boolean;
  shell: "cmd" | "powershell";
  sessionMinutes: number;
  idleMinutes: number;
  codeMinutes: number;
  /** Este aparelho já pediu acesso e espera a senha. */
  pending: boolean;
}

export interface TerminalOpened {
  /** Token da sessão: só na memória da página, nunca salvo. */
  token: string;
  shell: string;
  sessionMinutes: number;
  idleMinutes: number;
}

export interface TerminalOutput {
  data: string;
  next: number;
  closed: boolean;
  reason?: string | null;
}
