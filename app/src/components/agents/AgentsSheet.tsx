"use client";

import { useEffect, useState } from "react";
import { getIntegrations, setIntegrationConnected } from "@/lib/api";
import type { Integration, IntegrationId } from "@/lib/types";
import { Icon } from "@/components/ui/Icon";
import { Sheet } from "@/components/ui/Sheet";
import { Badge, Button, Skeleton, Spinner, cn } from "@/components/ui/primitives";

// Lista de docs/pt/ideia.md, "Integração com ambientes de agentes".
const CATALOG: Record<
  IntegrationId,
  { name: string; mark: string; color: string; description: string; how: string; setup: string }
> = {
  claude_code: {
    name: "Claude Code",
    mark: "C",
    color: "#d97757",
    description: "Agente de programação no terminal.",
    how: "O Claude Code acessa as ferramentas do ParadgmaControll como um servidor MCP.",
    setup: "Detectado pelo comando claude e pelas sessões ativas (claude agents).",
  },
  opencode: {
    name: "OpenCode",
    mark: "O",
    color: "#27272a",
    description: "Agente de programação open source no terminal.",
    how: "O OpenCode acessa as ferramentas do ParadgmaControll como um servidor MCP.",
    setup:
      "Servidor no PC: opencode service start. Servidor remoto: coloque o endereço de opencode --server em [agents] opencode_url no api/config.toml.",
  },
  langgraph: {
    name: "LangGraph",
    mark: "L",
    color: "#1f6f5c",
    description: "Framework para fluxos de agentes em grafo.",
    how: "Seus grafos chamam as ferramentas do ParadgmaControll pelo servidor MCP.",
    setup: "Rode langgraph dev e coloque o endereço em [agents] langgraph_url no api/config.toml.",
  },
  python: {
    name: "Agentes em Python",
    mark: "Py",
    color: "#3776ab",
    description: "Seus próprios agentes personalizados.",
    how: "Seu código chama as ferramentas do ParadgmaControll pelo servidor MCP.",
    setup: "Não precisa de detecção: seu código se conecta pelo servidor MCP (v0.4).",
  },
};

/** Uma linha de status: versão, sessões e servidor. */
function statusText(it: Integration): string {
  if (it.id === "python") return CATALOG.python.description;
  const parts: string[] = [];
  if (it.installed) parts.push(it.version ? `v${it.version}` : "instalado");
  if (it.id === "claude_code" && it.installed) {
    parts.push(
      it.sessions === 0
        ? "nenhuma sessão aberta"
        : `${it.sessions} ${it.sessions === 1 ? "sessão" : "sessões"}${it.busySessions ? ` (${it.busySessions} trabalhando)` : ""}`,
    );
  }
  if (it.server) parts.push(it.server.error ? "endereço não permitido" : it.server.online ? "servidor online" : "servidor offline");
  else if (it.id === "opencode" && it.installed) parts.push("servidor parado");
  return parts.length ? parts.join(" · ") : "Não encontrado no PC";
}

function detected(it: Integration): boolean {
  return it.installed || it.server?.online === true;
}

function StatusDot({ it }: { it: Integration }) {
  if (it.id === "python") return null;
  const color = it.running || it.server?.online ? "bg-ok" : detected(it) ? "bg-muted" : "bg-border";
  const label = it.running || it.server?.online ? "ativo" : detected(it) ? "detectado" : "não encontrado";
  return <span className={cn("size-2 shrink-0 rounded-full", color)} title={label} aria-label={label} />;
}

function Mark({ id, size = "md" }: { id: IntegrationId; size?: "md" | "lg" }) {
  const item = CATALOG[id];
  return (
    <span
      className={cn(
        "grid shrink-0 place-items-center font-bold text-white shadow-sm",
        size === "lg" ? "size-16 rounded-2xl text-xl" : "size-11 rounded-xl text-sm",
      )}
      style={{ background: item.color }}
      aria-hidden
    >
      {item.mark}
    </span>
  );
}

/** Pop-up "Agentes": entrar no OpenCode, Claude Code, LangGraph e agentes Python. */
export function AgentsSheet({ open, onClose }: { open: boolean; onClose: () => void }) {
  const [items, setItems] = useState<Integration[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [selected, setSelected] = useState<IntegrationId | null>(null);
  const [busy, setBusy] = useState(false);
  const [refreshing, setRefreshing] = useState(false);

  useEffect(() => {
    if (!open) return;
    let cancelled = false;
    getIntegrations()
      .then((list) => !cancelled && setItems(list))
      .catch(() => !cancelled && setError("Falha ao detectar os agentes."));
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
      setError("Falha ao detectar os agentes.");
    } finally {
      setRefreshing(false);
    }
  }

  const current = items?.find((i) => i.id === selected) ?? null;

  async function toggle() {
    if (!current) return;
    setBusy(true);
    try {
      await setIntegrationConnected(current.id, !current.connected);
      setItems((list) => list?.map((i) => (i.id === current.id ? { ...i, connected: !i.connected } : i)) ?? null);
      setSelected(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Não foi possível alterar a conexão.");
      setSelected(null);
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <Sheet open={open} onClose={onClose} title="Agentes">
        <div className="mb-4 flex items-start gap-3">
          <p className="flex-1 text-sm leading-relaxed text-muted">
            Agentes detectados automaticamente no seu PC. Eles usam as mesmas ferramentas e regras de permissão do
            ParadgmaControll.
          </p>
          <button
            type="button"
            onClick={refresh}
            disabled={refreshing || !items}
            aria-label="Detectar de novo"
            className="grid size-9 shrink-0 place-items-center rounded-full bg-surface-2 text-muted hover:text-text disabled:opacity-50"
          >
            {refreshing ? <Spinner className="size-4" /> : <Icon name="refresh" className="size-4" />}
          </button>
        </div>

        {error && <p className="mb-3 text-sm text-critical">{error}</p>}

        {!items && !error && (
          <div className="space-y-2">
            {Array.from({ length: 4 }, (_, i) => (
              <Skeleton key={i} className="h-16" />
            ))}
          </div>
        )}

        {items && (
          <ul className="space-y-2">
            {items.map((it) => {
              const info = CATALOG[it.id];
              return (
                <li key={it.id} className="flex items-center gap-3 rounded-xl bg-surface-2 p-3">
                  <Mark id={it.id} />
                  <div className="min-w-0 flex-1">
                    <p className="flex items-center gap-2 text-sm font-medium">
                      <StatusDot it={it} />
                      {info.name}
                      {it.connected && <Badge className="border-ok/40 text-ok">conectado</Badge>}
                    </p>
                    <p className={cn("truncate text-xs", detected(it) || it.id === "python" ? "text-muted" : "text-muted/70")}>
                      {statusText(it)}
                    </p>
                  </div>
                  <Button
                    variant={it.connected ? "outline" : "primary"}
                    className="min-h-9 shrink-0 px-4"
                    onClick={() => setSelected(it.id)}
                  >
                    {it.connected ? "Gerenciar" : detected(it) || it.id === "python" ? "Entrar" : "Ver"}
                  </Button>
                </li>
              );
            })}
          </ul>
        )}

        <p className="mt-4 text-[11px] leading-snug text-muted">
          Integrações opcionais, previstas para a v0.4. Não são necessárias para controlar o PC pelo celular.
        </p>
      </Sheet>

      <Sheet open={current !== null} onClose={() => setSelected(null)} title={current ? CATALOG[current.id].name : ""}>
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
                  Servidor: <span className="font-mono">{current.server.url}</span>
                  {current.server.error && <span className="block text-critical">{current.server.error}</span>}
                </p>
              )}
              <p className="leading-relaxed text-muted">{CATALOG[current.id].setup}</p>
            </div>
            <ul className="space-y-2 rounded-xl bg-surface-2 p-3 text-xs leading-relaxed text-muted">
              <li className="flex gap-2">
                <Icon name="shield" className="mt-0.5 size-3.5 shrink-0 text-accent" />
                Sem terminal livre: o agente só usa as ferramentas do ParadgmaControll.
              </li>
              <li className="flex gap-2">
                <Icon name="check" className="mt-0.5 size-3.5 shrink-0 text-accent" />
                Ações de risco médio ou alto pedem sua confirmação aqui no celular.
              </li>
              <li className="flex gap-2">
                <Icon name="history" className="mt-0.5 size-3.5 shrink-0 text-accent" />
                Tudo que o agente fizer fica no histórico.
              </li>
            </ul>
            <Button
              variant={current.connected ? "outline" : "primary"}
              className={cn("w-full", current.connected && "text-critical")}
              onClick={toggle}
              disabled={busy || (!current.connected && !detected(current) && current.id !== "python")}
            >
              {busy ? (
                <Spinner />
              ) : current.connected ? (
                "Desconectar"
              ) : detected(current) || current.id === "python" ? (
                `Entrar com ${CATALOG[current.id].name}`
              ) : (
                "Não encontrado no PC"
              )}
            </Button>
          </div>
        )}
      </Sheet>
    </>
  );
}
