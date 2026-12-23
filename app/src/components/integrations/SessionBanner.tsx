"use client";

import { useEffect, useState } from "react";
import { getSessionBanner } from "@/lib/api";
import type { IntegrationId, SessionBanner as Banner, SessionCapability, SessionState } from "@/lib/types";
import { Skeleton, cn } from "@/components/ui/primitives";

const BACKEND: Record<IntegrationId, string> = {
  claude_code: "claude-code",
  codex: "codex",
  opencode: "opencode",
  ollama: "ollama",
};

const STATE: Record<SessionState, { label: string; dot: string; pulse?: boolean }> = {
  idle: { label: "Parado, pronto para usar", dot: "bg-ok" },
  ready: { label: "Modelo carregado", dot: "bg-ok" },
  streaming: { label: "Respondendo", dot: "bg-accent", pulse: true },
  awaiting_approval: { label: "Esperando aprovação no PC", dot: "bg-critical", pulse: true },
  awaiting_input: { label: "Esperando você no PC", dot: "bg-critical", pulse: true },
  reconnecting: { label: "Reconectando", dot: "bg-muted", pulse: true },
  no_session: { label: "Sem sessão", dot: "bg-muted" },
  locked: { label: "Protegido por senha", dot: "bg-muted" },
  offline: { label: "Sem conexão", dot: "bg-muted" },
  error: { label: "Sessão com erro", dot: "bg-critical" },
};

const PERMISSION: Record<string, string> = {
  ask: "Pergunta antes",
  accept_edits: "Aceita edições",
  plan: "Só planeja",
  auto: "Automático",
  never: "Nunca pergunta",
  deny: "Nega o que perguntaria",
  bypass: "Faz tudo sem perguntar",
};

const SANDBOX: Record<string, string> = {
  read_only: "Só leitura",
  workspace_write: "Escreve na pasta do projeto",
  full_access: "Sem restrição",
  external: "Externo",
};

const CAPABILITY: Record<SessionCapability["id"], string> = {
  session: "sessão",
  model: "modelo",
  permission: "permissão",
  sandbox: "sandbox",
  context: "contexto",
  cost: "custo",
  state: "estado",
  approval: "aprovações",
};

const tokens = (n: number) =>
  n >= 1_000_000
    ? `${(n / 1_000_000).toLocaleString("pt-BR", { maximumFractionDigits: 1 })} mi`
    : n >= 1000
      ? `${Math.round(n / 1000).toLocaleString("pt-BR")} mil`
      : String(n);

const usd = (n: number) =>
  n.toLocaleString("pt-BR", { style: "currency", currency: "USD", maximumFractionDigits: n > 0 && n < 0.1 ? 4 : 2 });

function costText(b: Banner): string {
  if (b.cost?.kind === "local") return "Sem custo (roda no PC)";
  if (b.cost) return `${usd(b.cost.usd)}${b.cost.kind === "estimated" ? " (estimado)" : ""}`;
  return b.capabilities.find((c) => c.id === "cost")?.note ?? "Não informado";
}

function Row({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="flex items-baseline justify-between gap-4">
      <dt className="shrink-0 text-muted">{label}</dt>
      <dd className="min-w-0 text-right font-medium break-words">{children}</dd>
    </div>
  );
}

/** Banner da sessão: o que o programa informou no handshake, atualizado enquanto está na tela. */
export function SessionBanner({ id }: { id: IntegrationId }) {
  const [banner, setBanner] = useState<Banner | null>(null);
  const [picked, setPicked] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    let timer: ReturnType<typeof setTimeout>;
    async function poll() {
      let wait = 5;
      if (!document.hidden) {
        try {
          const next = await getSessionBanner(id, picked);
          if (!alive) return;
          setBanner(next);
          wait = next.pollSeconds;
        } catch {
          // O celular perdeu o PC: mantém o último banner e tenta de novo.
          if (!alive) return;
          setBanner((b) => (b ? { ...b, state: "reconnecting", note: "Sem resposta do PC." } : b));
          wait = 3;
        }
      }
      if (alive) timer = setTimeout(poll, wait * 1000);
    }
    void poll();
    return () => {
      alive = false;
      clearTimeout(timer);
    };
  }, [id, picked]);

  if (!banner) return <Skeleton className="h-44" />;

  const state = STATE[banner.state];
  const known = banner.capabilities.filter((c) => c.ok);
  const missing = banner.capabilities.filter((c) => !c.ok && c.note);
  const context = banner.context;
  const percent = context?.used != null ? Math.min(100, Math.round((context.used / context.limit) * 100)) : null;

  return (
    <section aria-label="Sessão" className="overflow-hidden rounded-xl border border-border text-xs">
      <header className="space-y-1 bg-surface-2 p-3">
        <p className="font-mono text-sm font-semibold break-all">
          {BACKEND[id]}
          {banner.model && <span className="text-accent"> / {banner.model}</span>}
        </p>
        <p className="flex items-center gap-2" role="status">
          <span className={cn("size-2 shrink-0 rounded-full", state.dot, state.pulse && "animate-pulse")} aria-hidden />
          <span className="font-medium">{state.label}</span>
        </p>
        {banner.note && <p className="leading-relaxed text-muted">{banner.note}</p>}
      </header>

      {known.length > 0 && (
        <div className="space-y-3 p-3">
          <dl className="space-y-2">
            {banner.permission && (
              <Row label="Permissão">
                {PERMISSION[banner.permission.id] ?? banner.permission.id}
                <span className="block font-mono text-[11px] font-normal text-muted">{banner.permission.native}</span>
              </Row>
            )}
            {banner.sandbox && (
              <Row label="Sandbox">
                {SANDBOX[banner.sandbox.id] ?? banner.sandbox.native}
                <span className="block text-[11px] font-normal text-muted">
                  <span className="font-mono">{banner.sandbox.native}</span> · rede {banner.sandbox.network ? "liberada" : "bloqueada"}
                </span>
              </Row>
            )}
            {context && (
              <div className="space-y-1.5">
                <Row label="Contexto">
                  {context.used != null ? `${tokens(context.used)} de ${tokens(context.limit)} (${percent}%)` : `até ${tokens(context.limit)}`}
                </Row>
                {percent !== null && (
                  <div
                    className="h-1.5 overflow-hidden rounded-full bg-surface-2"
                    role="progressbar"
                    aria-label="Contexto usado"
                    aria-valuenow={percent}
                    aria-valuemin={0}
                    aria-valuemax={100}
                  >
                    <div className={cn("h-full rounded-full", percent >= 80 ? "bg-critical" : "bg-accent")} style={{ width: `${percent}%` }} />
                  </div>
                )}
              </div>
            )}
            {(banner.sessionId || banner.cost) && <Row label="Custo">{costText(banner)}</Row>}
            {banner.tokens && (
              <Row label="Tokens">
                {tokens(banner.tokens.input)} entrada · {tokens(banner.tokens.cached)} cache · {tokens(banner.tokens.output)} saída
              </Row>
            )}
            {banner.extras.map((e) => (
              <Row key={e.label} label={e.label}>
                {e.value}
              </Row>
            ))}
            {banner.sessionId && banner.sessions.length < 2 && (
              <Row label="ID da sessão">
                <span className="font-mono text-[11px] break-all">{banner.sessionId}</span>
              </Row>
            )}
          </dl>

          {banner.sessions.length > 1 && (
            <label className="block space-y-1 text-muted">
              Sessão ({banner.sessions.length} encontradas)
              <select
                value={banner.sessionId ?? ""}
                onChange={(e) => setPicked(e.target.value)}
                className="min-h-10 w-full rounded-lg border border-border bg-surface px-2 font-mono text-[11px] text-text outline-none focus:border-accent"
              >
                {banner.sessions.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.id} · {STATE[s.state].label}
                  </option>
                ))}
              </select>
            </label>
          )}

          {banner.cost?.kind === "estimated" && (
            <p className="text-[11px] leading-relaxed text-muted">
              Custo calculado pelo preço de API, sem contar subagentes. Em planos por assinatura, não é uma cobrança.
            </p>
          )}

          <details className="text-[11px] text-muted">
            <summary className="cursor-pointer font-medium">
              Handshake: {known.length} de {banner.capabilities.length} recursos
            </summary>
            <p className="mt-2 font-mono">
              {banner.protocol}
              {banner.version && ` · v${banner.version}`}
            </p>
            <p className="mt-1">Informa: {known.map((c) => CAPABILITY[c.id]).join(", ")}.</p>
            {missing.map((c) => (
              <p key={c.id} className="mt-1">
                Sem {CAPABILITY[c.id]}: {c.note}
              </p>
            ))}
          </details>
        </div>
      )}
    </section>
  );
}
