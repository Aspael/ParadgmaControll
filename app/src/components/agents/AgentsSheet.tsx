"use client";

import { useEffect, useState } from "react";
import { getIntegrations, setIntegrationConnected } from "@/lib/api";
import type { Integration, IntegrationId } from "@/lib/types";
import { Icon } from "@/components/ui/Icon";
import { Sheet } from "@/components/ui/Sheet";
import { Badge, Button, Skeleton, Spinner, cn } from "@/components/ui/primitives";

// Lista de harness/ideia.md, "Integração com ambientes de agentes".
const CATALOG: Record<
  IntegrationId,
  { name: string; mark: string; color: string; description: string; how: string }
> = {
  claude_code: {
    name: "Claude Code",
    mark: "C",
    color: "#d97757",
    description: "Agente de programação no terminal.",
    how: "O Claude Code acessa as ferramentas do ParadgmaControll como um servidor MCP.",
  },
  opencode: {
    name: "OpenCode",
    mark: "O",
    color: "#27272a",
    description: "Agente de programação open source no terminal.",
    how: "O OpenCode acessa as ferramentas do ParadgmaControll como um servidor MCP.",
  },
  langgraph: {
    name: "LangGraph",
    mark: "L",
    color: "#1f6f5c",
    description: "Framework para fluxos de agentes em grafo.",
    how: "Seus grafos chamam as ferramentas do ParadgmaControll pelo servidor MCP.",
  },
  python: {
    name: "Agentes em Python",
    mark: "Py",
    color: "#3776ab",
    description: "Seus próprios agentes personalizados.",
    how: "Seu código chama as ferramentas do ParadgmaControll pelo servidor MCP.",
  },
};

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

  useEffect(() => {
    if (!open) return;
    let cancelled = false;
    getIntegrations()
      .then((list) => !cancelled && setItems(list))
      .catch(() => !cancelled && setError("Falha ao carregar as integrações."));
    return () => {
      cancelled = true;
    };
  }, [open]);

  const current = items?.find((i) => i.id === selected) ?? null;

  async function toggle() {
    if (!current) return;
    setBusy(true);
    try {
      await setIntegrationConnected(current.id, !current.connected);
      setItems((list) => list?.map((i) => (i.id === current.id ? { ...i, connected: !i.connected } : i)) ?? null);
      setSelected(null);
    } catch {
      setError("Não foi possível alterar a conexão.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <Sheet open={open} onClose={onClose} title="Agentes">
        <p className="mb-4 text-sm leading-relaxed text-muted">
          Conecte ambientes de agentes ao seu PC. Eles usam as mesmas ferramentas e as mesmas regras de permissão do
          ParadgmaControll: ações sensíveis continuam pedindo confirmação no celular.
        </p>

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
                      {info.name}
                      {it.connected && <Badge className="border-ok/40 text-ok">conectado</Badge>}
                    </p>
                    <p className="text-xs text-muted">{info.description}</p>
                  </div>
                  <Button
                    variant={it.connected ? "outline" : "primary"}
                    className="min-h-9 shrink-0 px-4"
                    onClick={() => setSelected(it.id)}
                  >
                    {it.connected ? "Gerenciar" : "Entrar"}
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
              disabled={busy}
            >
              {busy ? <Spinner /> : current.connected ? "Desconectar" : `Entrar com ${CATALOG[current.id].name}`}
            </Button>
          </div>
        )}
      </Sheet>
    </>
  );
}
