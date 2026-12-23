"use client";

import { useEffect, useState } from "react";
import { getIntegrations, setIntegrationConnected } from "@/lib/api";
import type { Integration, IntegrationId } from "@/lib/types";
import { Icon } from "@/components/ui/Icon";
import { Sheet } from "@/components/ui/Sheet";
import { Badge, Button, Skeleton, Spinner, cn } from "@/components/ui/primitives";

// Ícones oficiais de cada projeto em public/integrations/.
const CATALOG: Record<IntegrationId, { name: string; logo: string; how: string; setup: string }> = {
  claude_code: {
    name: "Claude Code",
    logo: "/integrations/claude.svg",
    how: "O Claude Code acessa as ferramentas do Paradgma como um servidor MCP.",
    setup: "Detectado pelo comando claude e pelas sessões ativas (claude agents).",
  },
  codex: {
    name: "Codex",
    logo: "/integrations/codex.svg",
    how: "O Codex acessa as ferramentas do Paradgma como um servidor MCP.",
    setup: "Instale o Codex CLI no PC e entre na sua conta com codex login.",
  },
  opencode: {
    name: "OpenCode",
    logo: "/integrations/opencode.svg",
    how: "O OpenCode acessa as ferramentas do Paradgma como um servidor MCP.",
    setup:
      "Servidor no PC: opencode service start. Servidor remoto: coloque o endereço de opencode --server em [agents] opencode_url no api/config.toml.",
  },
  ollama: {
    name: "Ollama",
    logo: "/integrations/ollama.svg",
    how: "O Ollama roda modelos de IA no seu próprio PC, sem depender da nuvem.",
    setup: "Abra o aplicativo do Ollama no PC ou rode ollama serve.",
  },
};

/** Uma linha de status: versão, sessões e servidor. */
function statusText(it: Integration): string {
  if (it.unsupported) return "Em breve";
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
  else if ((it.id === "opencode" || it.id === "ollama") && it.installed) parts.push("servidor parado");
  return parts.length ? parts.join(" · ") : "Não encontrado no PC";
}

function detected(it: Integration): boolean {
  return it.installed || it.server?.online === true;
}

function StatusDot({ it }: { it: Integration }) {
  if (it.unsupported) return null;
  const color = it.running || it.server?.online ? "bg-ok" : detected(it) ? "bg-muted" : "bg-border";
  const label = it.running || it.server?.online ? "ativo" : detected(it) ? "detectado" : "não encontrado";
  return <span className={cn("size-2 shrink-0 rounded-full", color)} title={label} aria-label={label} />;
}

function Mark({ id, size = "md" }: { id: IntegrationId; size?: "md" | "lg" }) {
  return (
    <span
      className={cn(
        "grid shrink-0 place-items-center overflow-hidden border border-border bg-white shadow-sm",
        size === "lg" ? "size-16 rounded-2xl" : "size-11 rounded-xl",
      )}
      aria-hidden
    >
      {/* eslint-disable-next-line @next/next/no-img-element -- SVG local, sem otimização */}
      <img src={CATALOG[id].logo} alt="" className={id === "opencode" || id === "codex" ? "size-full" : "size-3/5"} />
    </span>
  );
}

/** Pop-up "Integrações": Claude Code, Codex, OpenCode e Ollama. */
export function IntegrationsSheet({ open, onClose }: { open: boolean; onClose: () => void }) {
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
      .catch(() => !cancelled && setError("Falha ao detectar as integrações."));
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
      setError("Falha ao detectar as integrações.");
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
    } catch {
      setError(`Ainda não é possível conectar o ${CATALOG[current.id].name}.`);
      setSelected(null);
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <Sheet open={open} onClose={onClose} title="Integrações">
        <div className="mb-4 flex items-start gap-3">
          <p className="flex-1 text-sm leading-relaxed text-muted">
            Programas de IA do seu PC que funcionam com o Paradgma, com as mesmas regras de permissão.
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
                    <p className={cn("truncate text-xs", detected(it) ? "text-muted" : "text-muted/70")}>
                      {statusText(it)}
                    </p>
                  </div>
                  <Button
                    variant={it.connected ? "outline" : "primary"}
                    className="min-h-9 shrink-0 px-4"
                    onClick={() => setSelected(it.id)}
                  >
                    {it.connected ? "Gerenciar" : detected(it) ? "Entrar" : "Ver"}
                  </Button>
                </li>
              );
            })}
          </ul>
        )}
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
                Sem terminal livre: a integração só usa as ferramentas do Paradgma.
              </li>
              <li className="flex gap-2">
                <Icon name="check" className="mt-0.5 size-3.5 shrink-0 text-accent" />
                Ações de risco médio ou alto pedem sua confirmação aqui no celular.
              </li>
              <li className="flex gap-2">
                <Icon name="history" className="mt-0.5 size-3.5 shrink-0 text-accent" />
                Tudo que a integração fizer fica no histórico.
              </li>
            </ul>
            <Button
              variant={current.connected ? "outline" : "primary"}
              className={cn("w-full", current.connected && "text-critical")}
              onClick={toggle}
              disabled={busy || (!current.connected && !detected(current))}
            >
              {busy ? (
                <Spinner />
              ) : current.connected ? (
                "Desconectar"
              ) : detected(current) ? (
                `Entrar com ${CATALOG[current.id].name}`
              ) : current.unsupported ? (
                "Em breve"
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
