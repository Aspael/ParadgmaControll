"use client";

import { useEffect, useState, type FormEvent } from "react";
import {
  connectIntegration,
  disconnectIntegration,
  getIntegrations,
  startIntegration,
  stopIntegration,
} from "@/lib/api";
import type { Integration, IntegrationId } from "@/lib/types";
import { AntTab } from "@/components/integrations/AntTab";
import { ChatSheet } from "@/components/integrations/ChatSheet";
import { SessionBanner } from "@/components/integrations/SessionBanner";
import { McpTab } from "@/components/integrations/McpTab";
import { NeurixTab } from "@/components/integrations/NeurixTab";
import { Icon } from "@/components/ui/Icon";
import { ConfirmSheet, Sheet } from "@/components/ui/Sheet";
import { Badge, Button, Message, Skeleton, Spinner, Tabs, cn } from "@/components/ui/primitives";
import { tr } from "@/lib/i18n";

// Ícones oficiais de cada projeto em public/integrations/.
const CATALOG: Record<
  IntegrationId,
  // address: endereço padrão do servidor. Sem ele, a integração é só detectada.
  { name: string; logo: string; how: string; setup: string; address?: string }
> = {
  claude_code: {
    name: "Claude Code",
    logo: "/integrations/claude.svg",
    get how() { return tr("O Claude Code acessa as ferramentas do Paradgma como um servidor MCP."); },
    get setup() { return tr("Detectado pelo comando claude e pelas sessões ativas (claude agents)."); },
  },
  codex: {
    name: "Codex",
    logo: "/integrations/codex.svg",
    get how() { return tr("O Codex acessa as ferramentas do Paradgma como um servidor MCP."); },
    get setup() { return tr("No PC, rode: codex app-server --listen ws://127.0.0.1:4500"); },
    address: "ws://127.0.0.1:4500",
  },
  opencode: {
    name: "OpenCode",
    logo: "/integrations/opencode.svg",
    get how() { return tr("O OpenCode acessa as ferramentas do Paradgma como um servidor MCP."); },
    get setup() { return tr("No PC, rode: opencode serve --port 4096"); },
    address: "http://127.0.0.1:4096",
  },
  ollama: {
    name: "Ollama",
    logo: "/integrations/ollama.svg",
    get how() { return tr("O Ollama roda modelos de IA no seu próprio PC, sem depender da nuvem."); },
    get setup() { return tr("Abra o aplicativo do Ollama no PC ou rode: ollama serve"); },
    address: "http://127.0.0.1:11434",
  },
};

/** Uma linha de status: versão, sessões e servidor. */
function statusText(it: Integration): string {
  const parts: string[] = [];
  if (it.installed) parts.push(it.version ? `v${it.version}` : tr("instalado"));
  if (it.id === "claude_code" && it.installed) {
    parts.push(
      it.sessions === 0
        ? tr("nenhuma sessão aberta")
        : `${it.sessions} ${it.sessions === 1 ? tr("sessão") : tr("sessões")}${it.busySessions ? tr(" ({0} trabalhando)", it.busySessions) : ""}`,
    );
  }
  if (it.server) parts.push(it.server.error ? tr("endereço não permitido") : it.server.online ? tr("servidor online") : tr("servidor offline"));
  else if ((it.id === "opencode" || it.id === "ollama") && it.installed) parts.push(tr("servidor parado"));
  return parts.length ? parts.join(" · ") : tr("Não encontrado no PC");
}

function detected(it: Integration): boolean {
  return it.installed || it.server?.online === true;
}

function StatusDot({ it }: { it: Integration }) {
  const color = it.running || it.server?.online ? "bg-ok" : detected(it) ? "bg-muted" : "bg-border";
  const label = it.running || it.server?.online ? tr("ativo") : detected(it) ? tr("detectado") : tr("não encontrado");
  return <span className={cn("size-2 shrink-0 rounded-full", color)} title={label} aria-label={label} />;
}

function Mark({ id, size = "md" }: { id: IntegrationId; size?: "md" | "lg" }) {
  return (
    <span
      className={cn(
        "grid shrink-0 place-items-center overflow-hidden border border-border bg-white",
        size === "lg" ? "size-16 rounded-2xl" : "size-11 rounded-xl",
      )}
      aria-hidden
    >
      {/* eslint-disable-next-line @next/next/no-img-element -- SVG local, sem otimização */}
      <img src={CATALOG[id].logo} alt="" className={id === "opencode" || id === "codex" ? "size-full" : "size-3/5"} />
    </span>
  );
}

/** Iniciar/parar o servidor no PC, sempre com confirmação. */
function ServerControl({ item, onChange }: { item: Integration; onChange: (item: Integration) => void }) {
  const { name } = CATALOG[item.id];
  const [asking, setAsking] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const stopping = item.canStop;

  async function confirm() {
    setBusy(true);
    setError(null);
    try {
      onChange(await (stopping ? stopIntegration(item.id) : startIntegration(item.id)));
    } catch (err) {
      setError(err instanceof Error ? err.message : tr("Não foi possível falar com o PC."));
    } finally {
      setBusy(false);
      setAsking(false);
    }
  }

  if (item.start === "disabled") {
    return (
      <div className="space-y-2">
        <Button className="w-full" disabled>
          {tr("Iniciar servidor")}
        </Button>
        <p className="text-xs leading-relaxed text-muted">
          {tr("Falta liberar no PC: ligue ")}<b className="text-text">{tr("Iniciar servidores pelo celular")}</b>{tr(" no painel do Paradgma, em Configuração, ou use ")}<span className="font-mono text-text">allow_start = true</span>{tr(" em ")}
          <span className="font-mono text-text">[agents]</span>{tr(" no config.toml. Depois, toque em atualizar na lista.")}
        </p>
      </div>
    );
  }
  if (item.start === "address") {
    return <p className="text-xs leading-relaxed text-muted">{tr("Para iniciar o servidor daqui, desconecte o endereço salvo.")}</p>;
  }
  if (item.start !== "ready" && !stopping) return null;

  return (
    <div className="space-y-2">
      <Button
        variant={stopping ? "outline" : "primary"}
        icon={stopping ? "stop" : "play"}
        className={cn("w-full", stopping && "text-critical")}
        onClick={() => setAsking(true)}
        disabled={busy}
      >
        {busy ? <Spinner /> : stopping ? tr("Parar servidor") : tr("Iniciar servidor")}
      </Button>
      {error && <p role="alert" className="text-sm break-words text-critical">{error}</p>}
      <ConfirmSheet
        open={asking}
        title={stopping ? tr("Parar o {0}?", name) : tr("Iniciar o {0}?", name)}
        danger={stopping}
        busy={busy}
        confirmLabel={stopping ? tr("Sim, parar") : tr("Sim, iniciar")}
        onCancel={() => setAsking(false)}
        onConfirm={confirm}
        message={
          stopping
            ? tr("O servidor será encerrado no PC. O que estiver em andamento nele é interrompido.")
            : tr("O servidor abre no seu PC, só em 127.0.0.1, e continua aberto até você parar.")
        }
      />
    </div>
  );
}

/** Endereço do servidor: a API testa e guarda no config.toml do PC. */
function AddressForm({ item, onChange }: { item: Integration; onChange: (item: Integration) => void }) {
  const { name, address = "" } = CATALOG[item.id];
  const [url, setUrl] = useState(item.server?.url ?? address);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function run(action: () => Promise<Integration>) {
    setBusy(true);
    setError(null);
    try {
      onChange(await action());
    } catch (err) {
      setError(err instanceof Error ? err.message : tr("Não foi possível alterar a conexão."));
    } finally {
      setBusy(false);
    }
  }

  function submit(e: FormEvent) {
    e.preventDefault();
    void run(() => connectIntegration(item.id, url.trim()));
  }

  const saved = item.connected && url.trim() === item.server?.url;
  return (
    <form onSubmit={submit} className="space-y-3">
      <label className="block space-y-1.5 text-sm font-medium">
        <span className="block">{tr("Endereço do servidor")}</span>
        <input
          value={url}
          onChange={(e) => setUrl(e.target.value)}
          inputMode="url"
          autoCapitalize="none"
          autoCorrect="off"
          spellCheck={false}
          maxLength={300}
          placeholder={address}
          className="w-full rounded-xl border border-border bg-surface px-4 py-3 font-mono text-base outline-none focus:border-accent"
        />
      </label>
      {error && <p role="alert" className="text-sm break-words text-critical">{error}</p>}
      {!saved && (
        <Button type="submit" variant={item.start === "ready" || item.start === "disabled" ? "outline" : "primary"} className="w-full" disabled={busy || !url.trim()}>
          {busy ? <Spinner /> : item.connected ? tr("Salvar endereço") : tr("Conectar ao {0}", name)}
        </Button>
      )}
      {item.connected && (
        <Button
          type="button"
          variant="outline"
          className="w-full text-critical"
          disabled={busy}
          onClick={() => run(() => disconnectIntegration(item.id))}
        >
          {busy && saved ? <Spinner /> : tr("Desconectar")}
        </Button>
      )}
    </form>
  );
}

const TABS = [
  { id: "programs", get label() { return tr("Programas"); }, icon: "plug" },
  { id: "neurix", label: "Neurix", icon: "coin" },
  { id: "ant", label: "Ant", icon: "users" },
  { id: "mcp", label: "MCP", icon: "tools" },
] as const;

/** Pop-up "Integrações": programas de IA do PC e as abas Neurix, Ant e MCP. */
export function IntegrationsSheet({ open, onClose }: { open: boolean; onClose: () => void }) {
  const [items, setItems] = useState<Integration[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [selected, setSelected] = useState<IntegrationId | null>(null);
  const [chatting, setChatting] = useState<IntegrationId | null>(null);
  const [refreshing, setRefreshing] = useState(false);
  const [tab, setTab] = useState<(typeof TABS)[number]["id"]>("programs");

  useEffect(() => {
    if (!open) return;
    let cancelled = false;
    getIntegrations()
      .then((list) => !cancelled && setItems(list))
      .catch(() => !cancelled && setError(tr("Falha ao detectar as integrações.")));
    return () => {
      cancelled = true;
    };
  }, [open]);

  async function refresh() {
    setRefreshing(true);
    setError(null);
    try {
      setItems(await getIntegrations(true));
    } catch {
      setError(tr("Falha ao detectar as integrações."));
    } finally {
      setRefreshing(false);
    }
  }

  const current = items?.find((i) => i.id === selected) ?? null;

  function update(item: Integration) {
    setItems((list) => list?.map((i) => (i.id === item.id ? item : i)) ?? null);
  }

  return (
    <>
      <Sheet open={open} onClose={onClose} title={tr("Integrações")} icon="plug">
        <div className="mb-4">
          <Tabs label={tr("Integrações")} tabs={TABS} value={tab} onChange={setTab} />
        </div>

        {tab === "neurix" && (
          <div role="tabpanel" aria-label="Neurix">
            <NeurixTab />
          </div>
        )}

        {tab === "ant" && (
          <div role="tabpanel" aria-label="Ant">
            <AntTab />
          </div>
        )}

        {tab === "mcp" && (
          <div role="tabpanel" aria-label="MCP">
            <McpTab />
          </div>
        )}

        <div role="tabpanel" aria-label={tr("Programas")} hidden={tab !== "programs"}>
          <div className="mb-4 flex items-start gap-3">
            <p className="flex-1 text-sm leading-relaxed text-muted">
              {tr("Programas de IA do seu PC que funcionam com o Paradgma, com as mesmas regras de permissão.")}
            </p>
            <button
              type="button"
              onClick={refresh}
              disabled={refreshing || !items}
              aria-label={tr("Detectar de novo")}
              className="grid size-11 shrink-0 place-items-center rounded-xl border border-border text-muted hover:border-accent hover:text-accent disabled:opacity-50"
            >
              {refreshing ? <Spinner className="size-4" /> : <Icon name="refresh" className="size-4" />}
            </button>
          </div>

          {error && <Message tone="error" className="mb-3">{error}</Message>}

          {!items && !error && (
            <div className="space-y-2">
              {Array.from({ length: 4 }, (_, i) => (
                <Skeleton key={i} className="h-16" />
              ))}
            </div>
          )}

          {items && (
            <ul className="divide-y divide-border">
              {items.map((it) => {
                const info = CATALOG[it.id];
                return (
                  <li key={it.id} className="flex items-center gap-3 py-3">
                    <Mark id={it.id} />
                    <div className="min-w-0 flex-1">
                      <p className="flex items-center gap-2 text-base font-semibold">
                        <StatusDot it={it} />
                        {info.name}
                        {it.connected && <Badge className="border-ok/40 text-ok">{tr("conectado")}</Badge>}
                      </p>
                      <p className={cn("truncate text-xs", detected(it) ? "text-muted" : "text-muted/70")}>
                        {statusText(it)}
                      </p>
                    </div>
                    <Button
                      variant={it.connected || it.running || !info.address ? "outline" : "primary"}
                      className="min-h-9 shrink-0 px-4"
                      onClick={() => setSelected(it.id)}
                    >
                      {it.connected || it.canStop
                        ? tr("Gerenciar")
                        : !info.address || it.running
                          ? tr("Ver")
                          : it.start
                            ? tr("Iniciar")
                            : tr("Conectar")}
                    </Button>
                  </li>
                );
              })}
            </ul>
          )}
        </div>
      </Sheet>

      <Sheet open={current !== null} onClose={() => setSelected(null)} title={current ? CATALOG[current.id].name : ""} icon="plug">
        {current && (
          <div className="space-y-4">
            <div className="flex items-center gap-4">
              <Mark id={current.id} size="lg" />
              <p className="text-sm leading-relaxed text-muted">{CATALOG[current.id].how}</p>
            </div>
            <div className="space-y-1.5 rounded-xl border border-border p-3 text-xs">
              <p className="flex items-center gap-2 font-semibold">
                <StatusDot it={current} /> {statusText(current)}
              </p>
              {current.server && (
                <p className="break-all text-muted">
                  {tr("Servidor: ")}<span className="font-mono">{current.server.url}</span>
                  {current.server.error && <span className="block text-critical">{current.server.error}</span>}
                </p>
              )}
              <p className="leading-relaxed text-muted">{CATALOG[current.id].setup}</p>
            </div>
            <Button icon="chat" className="w-full" onClick={() => setChatting(current.id)}>
              {tr("Conversar")}
            </Button>
            {(current.connected || current.running || (current.id === "claude_code" && current.installed)) && (
              <SessionBanner key={`session-${current.id}-${current.server?.url ?? ""}`} id={current.id} />
            )}
            <ul className="space-y-2 rounded-xl bg-surface-2 p-3 text-xs leading-relaxed text-muted">
              <li className="flex gap-2">
                <Icon name="shield" className="mt-0.5 size-3.5 shrink-0 text-accent" />
                {tr("No chat, a IA começa em só leitura e só mexe nas pastas liberadas no PC, a menos que você ligue o acesso completo nele.")}
              </li>
              <li className="flex gap-2">
                <Icon name="check" className="mt-0.5 size-3.5 shrink-0 text-accent" />
                {tr("O que o nível escolhido não permite é negado, sem perguntar.")}
              </li>
              <li className="flex gap-2">
                <Icon name="history" className="mt-0.5 size-3.5 shrink-0 text-accent" />
                {tr("O histórico registra cada conversa, sem guardar o texto.")}
              </li>
            </ul>
            <ServerControl key={`server-${current.id}`} item={current} onChange={update} />
            {/* Servidor local já detectado: não precisa de endereço. */}
            {CATALOG[current.id].address && (current.connected || !current.running) && (
              <AddressForm key={current.id} item={current} onChange={update} />
            )}
          </div>
        )}
      </Sheet>

      <ChatSheet id={chatting} name={chatting ? CATALOG[chatting].name : ""} onClose={() => setChatting(null)} />
    </>
  );
}
