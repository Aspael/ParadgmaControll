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

// --- Modo Ant (plano com orquestrador, workers e tarefas) ---

export type AntExecutorId = "ollama" | "anthropic" | "openai" | "claude_code" | "codex" | "opencode";
export type AntLevel = "read" | "edit" | "commands" | "full";

export interface AntExecutor {
  id: AntExecutorId;
  name: string;
  /** agent = create_agent do LangChain; cli = programa de IA instalado no PC. */
  kind: "agent" | "cli";
  ready: boolean;
  reason: string | null;
  models: string[];
}

export interface AntOptions {
  executors: AntExecutor[];
  folders: string[];
  levels: AntLevel[];
  /** Os MCPs ligados. commands: só nos níveis com comandos. */
  mcps: { id: string; name: string; commands: boolean }[];
  maxTasks: number;
}

export interface McpServer {
  id: string;
  name: string;
  /** Para que serve. */
  about: string;
  /** own: feito pelo Paradgma; ready: já vem na lista; custom: acrescentado pela pessoa. */
  kind: "own" | "ready" | "custom";
  state: "on" | "off" | "checking";
  /** Por que o último teste falhou. */
  error: string | null;
  /** O que falta no PC para usar. */
  missing: string | null;
  commands: boolean;
  /** O comando ou o endereço. */
  run: string;
  /** Só os nomes das variáveis do Windows. */
  env: string[];
  tools: { name: string; description: string }[];
}

export interface McpList {
  servers: McpServer[];
  canAdd: boolean;
  neurix: { available: boolean; reason: string | null };
}

export interface McpInput {
  name: string;
  about: string;
  command: string;
  url: string;
  env: string[];
}

export interface AntAgent {
  executor: AntExecutorId;
  model: string;
}

export interface AntWorker extends AntAgent {
  name: string;
  role: string;
  area: string;
  /** Só começa depois que estes workers encerrarem. */
  after: string[];
  /** Quais MCPs ele usa; null = todos os ligados. */
  mcps: string[] | null;
}

export interface AntTaskInput {
  title: string;
  worker: string;
  depends: number[];
  /** Pedir aprovação antes de executar. */
  approval?: boolean;
}

export interface AntPlanInput {
  name: string;
  objective: string;
  libraries: string[];
  /** Links e notas que já entram publicados no quadro. */
  references: string[];
  orchestrator: AntAgent | null;
  workers: AntWorker[];
  tasks: AntTaskInput[];
  /** Vazio = pasta própria do plano. */
  folder: string;
  level: AntLevel;
  /** Limite por sessão; null = sem limite. */
  budgetUsd: number | null;
  /** Quantas vezes o plano inteiro roda. */
  repeat: number;
  /** HH:MM no relógio do PC. Vazio = sem horário para terminar. */
  endTime: string;
}

/** O que dá para mudar num plano parado. */
export type AntPlanChange = Partial<Pick<AntPlanInput, "level" | "repeat" | "endTime">>;

export type AntStatus = "draft" | "running" | "done" | "failed" | "stopped" | "budget" | "time";

export interface AntSummary {
  id: string;
  name: string;
  status: AntStatus;
  createdAt: string;
  repeat: number;
  round: number;
  total: number;
  done: number;
}

export type AntEntryKind = "dado" | "padrao" | "conclusao" | "decisao" | "referencia" | "resultado";

/** Uma publicação no quadro compartilhado. */
export interface AntEntry {
  number: number;
  kind: AntEntryKind;
  author: string;
  /** null = publicado pela pessoa, no formulário. */
  task: number | null;
  title: string;
  content: string;
  basedOn: number[];
  createdAt: string;
}

export type AntTaskStatus = "pending" | "running" | "approval" | "blocked" | "failed" | "done";

/** Uma tentativa de uma tarefa. */
export interface AntRun {
  id: number;
  number: number;
  /** Conta de novo a cada rodada. */
  attempt: number;
  round: number;
  session: number;
  worker: string;
  executor: AntExecutorId;
  model: string;
  status: "running" | "done" | "failed" | "blocked" | "stopped" | "abandoned";
  text: string;
  inputTokens: number;
  outputTokens: number;
  /** null = modelo sem preço conhecido, ou ainda sem gasto informado. */
  costUsd: number | null;
  startedAt: string;
  finishedAt: string | null;
}

export interface AntEvent {
  id: number;
  kind: "log" | "task.update" | "approval.request" | "session.update";
  task: number | null;
  status: string | null;
  text: string;
  createdAt: string;
}

export type SessionColumn = "livre" | "executando" | "aprovacao" | "bloqueado" | "feito";

export interface SessionTask {
  number: number;
  title: string;
  worker: string;
  column: SessionColumn;
  /** Por que está bloqueada. Ex.: "precisa de T1". */
  reason: string;
  attempts: number;
  costUsd: number | null;
}

/** GET /api/sessions/{id}/painel */
export interface SessionPanel {
  id: string;
  name: string;
  status: AntStatus;
  session: number;
  repeat: number;
  round: number;
  endTime: string;
  endsAt: string | null;
  lastEvent: number;
  progress: { done: number; total: number; percent: number };
  cost: { sessionUsd: number; totalUsd: number; budgetUsd: number | null; unpriced: boolean };
  tokens: { input: number; output: number };
  runs: number;
  columns: Record<SessionColumn, number>;
  tasks: SessionTask[];
  agents: {
    worker: string;
    agent: string;
    model: string;
    task: number | null;
    state: SessionColumn | "parado";
    doing: string;
    runs: number;
    costUsd: number | null;
  }[];
  models: {
    agent: string;
    model: string;
    runs: number;
    running: boolean;
    inputTokens: number;
    outputTokens: number;
    costUsd: number | null;
    unpriced: boolean;
  }[];
  /** Estimativa do Neurix para o que falta; null = ainda não calculada. */
  neurix: { estimateUsd: number | null };
}

export interface AntPlan extends Omit<AntPlanInput, "tasks" | "references"> {
  id: string;
  status: AntStatus;
  session: number;
  /** A rodada atual, de 1 a repeat. */
  round: number;
  /** Quando a sessão atual para, ou quando pararia se começasse agora. */
  endsAt: string | null;
  tasks: (AntTaskInput & { number: number; status: AntTaskStatus; reason: string })[];
  runs: AntRun[];
  entries: AntEntry[];
  events: AntEvent[];
  spentUsd: number;
  totalUsd: number;
  /** Alguma tarefa da sessão rodou num modelo sem preço conhecido. */
  unpriced: boolean;
  boardFolder: string;
  /** Níveis liberados no PC agora. */
  levels: AntLevel[];
}

export interface AntEstimate {
  tasks: {
    number: number;
    /** Quantas vezes ela ainda vai rodar. O custo da linha é de uma vez; o total já multiplica. */
    times: number;
    worker: string;
    agent: string;
    /** O modelo usado na conta. Vazio = o padrão do programa, que não se sabe qual é. */
    model: string;
    usd: number | null;
    brl: number | null;
    basis: "neurix" | "session" | "local" | "unknown";
    inputTokens: number | null;
    outputTokens: number | null;
    /** US$ por 1 milhão de tokens. */
    inputPrice: number | null;
    outputPrice: number | null;
  }[];
  usd: number;
  brl: number | null;
  unknown: number;
  neurix: boolean;
  calls: number;
  outputTokens: number;
  /** Modelo da simulação; null = o de cada worker. */
  simulated: string | null;
  usdBrl: number | null;
  quotedAt: string | null;
  models: { id: string; name: string; inputPrice: number; outputPrice: number }[];
}

/** null = o padrão do Paradgma. */
export interface AntEstimateParams {
  calls: number | null;
  outputTokens: number | null;
  model: string | null;
}
