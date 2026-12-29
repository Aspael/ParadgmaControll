"use client";

import { useEffect, useState } from "react";
import { getSessionBanner } from "@/lib/api";
import type { IntegrationId, SessionBanner as Banner, SessionCapability, SessionState } from "@/lib/types";
import { Skeleton, cn } from "@/components/ui/primitives";
import { locale, tr } from "@/lib/i18n";

const BACKEND: Record<IntegrationId, string> = {
  claude_code: "claude-code",
  codex: "codex",
  opencode: "opencode",
  ollama: "ollama",
};

const STATE: Record<SessionState, { label: string; dot: string }> = {
  idle: { get label() { return tr("Parado, pronto para usar"); }, dot: "bg-ok" },
  ready: { get label() { return tr("Modelo carregado"); }, dot: "bg-ok" },
  streaming: { get label() { return tr("Respondendo"); }, dot: "bg-accent" },
  awaiting_approval: { get label() { return tr("Esperando aprovação no PC"); }, dot: "bg-critical" },
  awaiting_input: { get label() { return tr("Esperando você no PC"); }, dot: "bg-critical" },
  reconnecting: { get label() { return tr("Reconectando"); }, dot: "bg-muted" },
  no_session: { get label() { return tr("Sem sessão"); }, dot: "bg-muted" },
  locked: { get label() { return tr("Protegido por senha"); }, dot: "bg-muted" },
  offline: { get label() { return tr("Sem conexão"); }, dot: "bg-muted" },
  error: { get label() { return tr("Sessão com erro"); }, dot: "bg-critical" },
};

const PERMISSION: Record<string, string> = {
  get ask() { return tr("Pergunta antes"); },
  get accept_edits() { return tr("Aceita edições"); },
  get plan() { return tr("Só planeja"); },
  get auto() { return tr("Automático"); },
  get never() { return tr("Nunca pergunta"); },
  get deny() { return tr("Nega o que perguntaria"); },
  get bypass() { return tr("Faz tudo sem perguntar"); },
};

const SANDBOX: Record<string, string> = {
  get read_only() { return tr("Só leitura"); },
  get workspace_write() { return tr("Escreve na pasta do projeto"); },
  get full_access() { return tr("Sem restrição"); },
  get external() { return tr("Externo"); },
};

const CAPABILITY: Record<SessionCapability["id"], string> = {
  get session() { return tr("sessão"); },
  get model() { return tr("modelo"); },
  get permission() { return tr("permissão"); },
  sandbox: "sandbox",
  get context() { return tr("contexto"); },
  get cost() { return tr("custo"); },
  state: "estado",
  get approval() { return tr("aprovações"); },
};

const tokens = (n: number) =>
  n >= 1_000_000
    ? tr("{0} mi", (n / 1_000_000).toLocaleString(locale(), { maximumFractionDigits: 1 }))
    : n >= 1000
      ? tr("{0} mil", Math.round(n / 1000).toLocaleString(locale()))
      : String(n);

const usd = (n: number) =>
  n.toLocaleString(locale(), { style: "currency", currency: "USD", maximumFractionDigits: n > 0 && n < 0.1 ? 4 : 2 });

function costText(b: Banner): string {
  if (b.cost?.kind === "local") return tr("Sem custo (roda no PC)");
  if (b.cost) return `${usd(b.cost.usd)}${b.cost.kind === "estimated" ? tr(" (estimado)") : ""}`;
  return b.capabilities.find((c) => c.id === "cost")?.note ?? tr("Não informado");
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
          setBanner((b) => (b ? { ...b, state: "reconnecting", note: tr("Sem resposta do PC.") } : b));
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
    <section aria-label={tr("Sessão")} className="overflow-hidden rounded-xl border border-border text-xs">
      <header className="space-y-1 bg-surface-2 p-3">
        <p className="font-mono text-sm font-semibold break-all">
          {BACKEND[id]}
          {banner.model && <span className="text-accent"> / {banner.model}</span>}
        </p>
        <p className="flex items-center gap-2" role="status">
          <span className={cn("size-2 shrink-0 rounded-full", state.dot)} aria-hidden />
          <span className="font-medium">{state.label}</span>
        </p>
        {banner.note && <p className="leading-relaxed text-muted">{banner.note}</p>}
      </header>

      {known.length > 0 && (
        <div className="space-y-3 p-3">
          <dl className="space-y-2">
            {banner.permission && (
              <Row label={tr("Permissão")}>
                {PERMISSION[banner.permission.id] ?? banner.permission.id}
                <span className="block font-mono text-xs font-normal text-muted">{banner.permission.native}</span>
              </Row>
            )}
            {banner.sandbox && (
              <Row label="Sandbox">
                {SANDBOX[banner.sandbox.id] ?? banner.sandbox.native}
                <span className="block text-xs font-normal text-muted">
                  <span className="font-mono">{banner.sandbox.native}</span>{tr(" · rede {0}", banner.sandbox.network ? tr("liberada") : tr("bloqueada"))}
                </span>
              </Row>
            )}
            {context && (
              <div className="space-y-1.5">
                <Row label={tr("Contexto")}>
                  {context.used != null ? tr("{0} de {1} ({2}%)", tokens(context.used), tokens(context.limit), percent) : tr("até {0} tokens", tokens(context.limit))}
                </Row>
                {percent !== null && (
                  <div
                    className="h-1.5 overflow-hidden rounded-full bg-surface-2"
                    role="progressbar"
                    aria-label={tr("Contexto usado")}
                    aria-valuenow={percent}
                    aria-valuemin={0}
                    aria-valuemax={100}
                  >
                    <div className={cn("h-full rounded-full", percent >= 80 ? "bg-critical" : "bg-accent")} style={{ width: `${percent}%` }} />
                  </div>
                )}
              </div>
            )}
            {(banner.sessionId || banner.cost) && <Row label={tr("Custo")}>{costText(banner)}</Row>}
            {banner.tokens && (
              <Row label="Tokens">
                {tr("{0} entrada · {1} cache · {2} saída", tokens(banner.tokens.input), tokens(banner.tokens.cached), tokens(banner.tokens.output))}
              </Row>
            )}
            {banner.extras.map((e) => (
              <Row key={e.label} label={e.label}>
                {e.value}
              </Row>
            ))}
            {banner.sessionId && banner.sessions.length < 2 && (
              <Row label={tr("ID da sessão")}>
                <span className="font-mono text-xs break-all">{banner.sessionId}</span>
              </Row>
            )}
          </dl>

          {banner.sessions.length > 1 && (
            <label className="block space-y-1 text-muted">
              {tr("Sessão ({0} encontradas)", banner.sessions.length)}
              <select
                value={banner.sessionId ?? ""}
                onChange={(e) => setPicked(e.target.value)}
                className="min-h-10 w-full rounded-lg border border-border bg-surface px-2 font-mono text-xs text-text outline-none focus:border-accent"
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
            <p className="text-xs leading-relaxed text-muted">
              {tr("Custo calculado pelo preço de API, sem contar subagentes. Em planos por assinatura, não é uma cobrança.")}
            </p>
          )}

          <details className="text-xs text-muted">
            <summary className="cursor-pointer font-medium">
              {tr("Handshake: {0} de {1} recursos", known.length, banner.capabilities.length)}
            </summary>
            <p className="mt-2 font-mono">
              {banner.protocol}
              {banner.version && ` · v${banner.version}`}
            </p>
            <p className="mt-1">{tr("Informa: {0}.", known.map((c) => CAPABILITY[c.id]).join(", "))}</p>
            {missing.map((c) => (
              <p key={c.id} className="mt-1">
                {tr("Sem {0}: {1}", CAPABILITY[c.id], c.note)}
              </p>
            ))}
          </details>
        </div>
      )}
    </section>
  );
}
