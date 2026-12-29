"use client";

import { useEffect, useMemo, useRef, useState, type FormEvent } from "react";
import { getAccess, getChatOptions, readChat, revertChat, sendChat, stopChat } from "@/lib/api";
import type { AccessStatus, ChatEvent, ChatLevel, ChatOptions, IntegrationId } from "@/lib/types";
import { AccessForm } from "@/components/tools/AccessSheet";
import { Icon } from "@/components/ui/Icon";
import { Sheet } from "@/components/ui/Sheet";
import { ChangesCard, type Changes } from "./ChangesCard";
import { Message, Skeleton, Spinner, cn } from "@/components/ui/primitives";
import { locale, tr } from "@/lib/i18n";

const LEVEL: Record<ChatLevel, string> = {
  get read() { return tr("Só leitura"); },
  get edit() { return tr("Editar arquivos"); },
  get commands() { return tr("Arquivos e comandos"); },
  get full() { return tr("Acesso completo ao PC"); },
};

type Item =
  | { kind: "user" | "assistant" | "error" | "note"; text: string }
  | { kind: "changes"; changes: Changes }
  | { kind: "tool"; id: string; name: string; input: string; ok: boolean | null; output: string };

type View = {
  items: Item[];
  sessionId: string | null;
  model: string | null;
  usage: Extract<ChatEvent, { type: "usage" }> | null;
};

/** Junta os eventos na conversa que aparece na tela. */
function buildView(events: ChatEvent[]): View {
  const view: View = { items: [], sessionId: null, model: null, usage: null };
  const tools = new Map<string, Extract<Item, { kind: "tool" }>>();
  const changes = new Map<number, Changes>();
  let open: Extract<Item, { kind: "user" | "assistant" | "error" | "note" }> | null = null;
  for (const e of events) {
    if (e.type === "message.delta") {
      if (!open) view.items.push((open = { kind: "assistant", text: "" }));
      open.text += e.text;
      continue;
    }
    if (e.type === "usage") {
      view.usage = { ...e, limit: e.limit ?? view.usage?.limit ?? null };
      continue;
    }
    open = null;
    if (e.type === "user.message") view.items.push({ kind: "user", text: e.text });
    else if (e.type === "session.start") {
      view.sessionId = e.sessionId;
      view.model = e.model ?? view.model;
    } else if (e.type === "tool.call") {
      const tool = { kind: "tool" as const, id: e.id, name: e.name, input: e.input, ok: null, output: "" };
      tools.set(e.id, tool);
      view.items.push(tool);
    } else if (e.type === "tool.result") {
      const tool = tools.get(e.id);
      if (tool) Object.assign(tool, { ok: e.ok, output: e.output });
    } else if (e.type === "tool.denied") view.items.push({ kind: "note", text: tr("{0} foi negado: o nível atual não permite.", e.name) });
    else if (e.type === "changes") {
      const item: Changes = { turn: e.turn, total: e.total, commands: e.commands, files: e.files, reverted: [], failed: {} };
      changes.set(e.turn, item);
      view.items.push({ kind: "changes", changes: item });
    } else if (e.type === "changes.reverted") {
      const item = changes.get(e.turn);
      if (item) {
        item.reverted = [...new Set([...item.reverted, ...e.done])];
        item.failed = Object.fromEntries(e.failed.map((f) => [f.index, f.reason]));
      }
    } else if (e.type === "error") view.items.push({ kind: "error", text: e.text });
    else if (e.type === "turn.end" && e.stopped) view.items.push({ kind: "note", text: tr("Resposta interrompida.") });
  }
  return view;
}

const message = (e: unknown, fallback: string) => (e instanceof Error && !(e instanceof TypeError) ? e.message : fallback);

/** Chat com um programa de IA do PC: os eventos chegam no mesmo formato para todos. */
export function ChatSheet({ id, name, onClose }: { id: IntegrationId | null; name: string; onClose: () => void }) {
  return (
    <Sheet open={id !== null} onClose={onClose} title={tr("Chat com {0}", name)} icon="chat" className="sm:max-w-2xl" bodyClassName="px-4">
      {id && <Gate key={id} id={id} name={name} />}
    </Sheet>
  );
}

/** Primeiro o código do PC (se faltar), depois as opções daquele programa. */
function Gate({ id, name }: { id: IntegrationId; name: string }) {
  const [access, setAccess] = useState<AccessStatus | null>(null);
  const [options, setOptions] = useState<ChatOptions | null>(null);
  const [error, setError] = useState<string | null>(null);
  const granted = access?.grantedUntil != null;

  useEffect(() => {
    let alive = true;
    const load = granted ? getChatOptions(id).then((o) => alive && setOptions(o)) : getAccess().then((a) => alive && setAccess(a));
    load.catch((e) => alive && setError(message(e, tr("Não foi possível falar com o PC."))));
    return () => {
      alive = false;
    };
  }, [id, granted]);

  if (error) return <p role="alert" className="pb-4 text-sm text-critical">{error}</p>;
  if (access && !granted) return <AccessForm status={access} onGranted={setAccess} />;
  if (!options) return <Skeleton className="h-64" />;
  if (!options.ready) return <p className="pb-4 text-sm leading-relaxed text-muted">{options.reason}</p>;
  return <Conversation id={id} name={name} options={options} />;
}

function Conversation({ id, name, options }: { id: IntegrationId; name: string; options: ChatOptions }) {
  const [chat, setChat] = useState(options.current?.id ?? null);
  const [events, setEvents] = useState<ChatEvent[]>([]);
  const [busy, setBusy] = useState(options.current?.busy ?? false);
  const [turn, setTurn] = useState(0); // cada envio recomeça a leitura
  const [connected, setConnected] = useState(true);
  // O Ollama não tem modelo padrão: começa no primeiro.
  const [model, setModel] = useState(id === "ollama" ? options.models[0] : "");
  const [level, setLevel] = useState<ChatLevel>("read");
  const [folder, setFolder] = useState(options.current?.folder ?? options.folders[0]);
  const [text, setText] = useState("");
  const [error, setError] = useState<string | null>(null);
  const next = useRef(0);
  const end = useRef<HTMLDivElement>(null);
  const view = useMemo(() => buildView(events), [events]);

  useEffect(() => {
    if (!chat) return;
    const abort = new AbortController();
    async function loop(chatId: string) {
      while (!abort.signal.aborted) {
        try {
          const out = await readChat(id, chatId, next.current, abort.signal);
          if (abort.signal.aborted) return;
          setConnected(true);
          next.current = out.next;
          if (out.events.length) setEvents((all) => [...all, ...out.events]);
          setBusy(out.busy);
          if (!out.busy && out.events.length === 0) return;
        } catch (e) {
          if (abort.signal.aborted) return;
          if (!(e instanceof TypeError)) {
            setBusy(false);
            return setError(message(e, tr("A conversa parou.")));
          }
          setConnected(false); // rede caiu: a resposta segue no PC, tenta de novo
          await new Promise((r) => setTimeout(r, 2000));
        }
      }
    }
    void loop(chat);
    return () => abort.abort();
  }, [id, chat, turn]);

  useEffect(() => {
    end.current?.scrollIntoView({ block: "nearest" });
  }, [events.length]);

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (busy || !text.trim()) return;
    setBusy(true);
    setError(null);
    try {
      const sent = await sendChat(id, { chat, text, model: model || null, level, folder: chat ? null : folder });
      setText("");
      setChat(sent.id);
      setTurn((n) => n + 1);
    } catch (err) {
      setBusy(false);
      setError(message(err, tr("Não foi possível falar com o PC.")));
    }
  }

  async function revert(changes: Changes, files: number[] | null) {
    if (!chat) return;
    setError(null);
    try {
      await revertChat(id, chat, changes.turn, files);
      setTurn((n) => n + 1);
    } catch (err) {
      setError(message(err, tr("Não foi possível falar com o PC.")));
    }
  }

  function restart() {
    setChat(null);
    setEvents([]);
    setError(null);
    next.current = 0;
  }

  const select = "min-h-9 w-full min-w-0 rounded-lg border border-border bg-surface px-2 text-xs text-text outline-none focus:border-accent disabled:opacity-60";
  const session = view.sessionId ?? options.current?.sessionId;

  return (
    <div className="flex h-[70dvh] flex-col gap-3">
      <header className="space-y-2 rounded-xl border border-border p-3 text-xs">
        <div className="flex items-center justify-between gap-2">
          <p className="flex min-w-0 items-center gap-2 font-medium" role="status">
            <span className={cn("size-2 shrink-0 rounded-full", !connected ? "bg-muted" : busy ? "bg-accent" : "bg-ok")} aria-hidden />
            <span className="truncate">
              {!connected ? tr("Reconectando") : busy ? tr("Respondendo") : tr("Conectado")}
              {view.model && <span className="font-mono font-normal text-muted"> · {view.model}</span>}
            </span>
          </p>
          {chat && !busy && (
            <button type="button" onClick={restart} className="-my-1 min-h-9 shrink-0 px-1 text-sm font-semibold text-accent">
              {tr("Nova conversa")}
            </button>
          )}
        </div>
        <div className="grid grid-cols-3 gap-2">
          <label className="text-muted">
            {tr("Modelo")}
            <select value={model} onChange={(e) => setModel(e.target.value)} disabled={busy} className={select}>
              {id !== "ollama" && <option value="">{tr("Padrão")}</option>}
              {options.models.map((m) => (
                <option key={m} value={m}>
                  {m}
                </option>
              ))}
            </select>
          </label>
          <label className="text-muted">
            {tr("Permissão")}
            <select value={level} onChange={(e) => setLevel(e.target.value as ChatLevel)} disabled={busy} className={select}>
              {options.levels.map((l) => (
                <option key={l} value={l}>
                  {LEVEL[l]}
                </option>
              ))}
            </select>
          </label>
          {id !== "ollama" && (
            <label className="text-muted">
              {tr("Pasta")}
              <select value={folder} onChange={(e) => setFolder(e.target.value)} disabled={chat !== null} className={select}>
                {options.folders.map((f) => (
                  <option key={f} value={f}>
                    {f}
                  </option>
                ))}
              </select>
            </label>
          )}
        </div>
        {level === "full" && (
          <p role="status" className="leading-relaxed text-critical">
            {tr("A IA pode ler, alterar e apagar arquivos em qualquer pasta e rodar comandos, sem perguntar antes. O que ela fizer por comandos fora da pasta não dá para reverter.")}
          </p>
        )}
        {chat && session && <p className="truncate font-mono text-xs text-muted">{tr("Sessão {0}", session)}</p>}
      </header>

      <div className="min-h-0 flex-1 space-y-3 overflow-y-auto" aria-live="polite">
        {view.items.length === 0 && (
          <p className="py-6 text-center text-sm leading-relaxed text-muted">
            {id === "ollama"
              ? tr("O modelo roda no seu PC e pode consultar o uso, os processos e os programas dele.")
              : tr("Peça algo sobre os arquivos da pasta escolhida.")}
            {options.commandsLocked && (
              <span className="mt-2 block text-xs">
                {tr("A IA só alcança a pasta escolhida. Para liberar o PC inteiro, ligue Acesso completo da IA no painel do PC, em Configuração.")}
              </span>
            )}
          </p>
        )}
        {view.items.map((item, i) =>
          item.kind === "changes" ? (
            <ChangesCard key={i} changes={item.changes} disabled={busy} onRevert={(files) => revert(item.changes, files)} />
          ) : item.kind === "tool" ? (
            <details key={i} className="rounded-lg bg-surface-2 px-3 py-2 text-xs">
              <summary className="flex cursor-pointer items-center gap-2">
                {item.ok === null && busy ? (
                  <Spinner className="size-3.5 shrink-0" />
                ) : (
                  <Icon name={item.ok ? "check" : "x"} className={cn("size-3.5 shrink-0", item.ok ? "text-ok" : "text-critical")} />
                )}
                <span className="font-mono font-semibold">{item.name}</span>
                <span className="min-w-0 truncate font-mono text-muted">{item.input}</span>
              </summary>
              <pre className="mt-2 max-h-48 overflow-auto font-mono text-xs whitespace-pre-wrap text-muted">
                {item.input}
                {item.output && `\n\n${item.output}`}
              </pre>
            </details>
          ) : item.kind === "note" || item.kind === "error" ? (
            <p key={i} className={cn("text-xs break-words", item.kind === "error" ? "text-critical" : "text-muted")}>
              {item.text}
            </p>
          ) : (
            <div key={i} className={cn(item.kind === "user" && "ml-8 rounded-2xl rounded-br-md bg-accent/12 px-3 py-2")}>
              <p className="text-xs font-semibold text-muted">{item.kind === "user" ? tr("Você") : name}</p>
              <p className="text-sm leading-relaxed break-words whitespace-pre-wrap">{item.text}</p>
            </div>
          ),
        )}
        <div ref={end} />
      </div>

      {error && <Message tone="error">{error}</Message>}
      {view.usage && <Usage usage={view.usage} />}

      <form onSubmit={submit} className="flex items-end gap-2">
        <textarea
          value={text}
          onChange={(e) => setText(e.target.value)}
          rows={2}
          maxLength={8000}
          aria-label={tr("Mensagem")}
          placeholder={tr("Mensagem para {0}", name)}
          className="min-h-12 min-w-0 flex-1 resize-none rounded-xl border border-border bg-surface px-3 py-2 text-base outline-none focus:border-accent"
        />
        {busy && chat ? (
          <button
            type="button"
            onClick={() => void stopChat(id, chat).catch(() => setError(tr("Não foi possível parar.")))}
            aria-label={tr("Parar")}
            className="grid size-12 shrink-0 place-items-center rounded-xl border-2 border-critical text-critical"
          >
            <Icon name="stop" className="size-5" />
          </button>
        ) : (
          <button
            type="submit"
            disabled={busy || !text.trim()}
            aria-label={tr("Enviar")}
            className="grid size-12 shrink-0 place-items-center rounded-xl bg-accent text-white hover:bg-accent-strong disabled:opacity-50"
          >
            <Icon name="send" className="size-5" />
          </button>
        )}
      </form>
    </div>
  );
}

function Usage({ usage }: { usage: NonNullable<View["usage"]> }) {
  const parts: string[] = [];
  if (usage.used) {
    const used = tr("{0} tokens de contexto", usage.used.toLocaleString(locale()));
    parts.push(usage.limit ? `${used} (${Math.round((usage.used / usage.limit) * 100)}%)` : used);
  }
  if (usage.costKind === "local") parts.push(tr("sem custo"));
  else if (usage.cost !== null)
    parts.push(
      `${usage.cost.toLocaleString(locale(), { style: "currency", currency: "USD", maximumFractionDigits: 4 })}${usage.costKind === "estimated" ? tr(" (preço de API)") : ""}`,
    );
  return <p className="text-xs text-muted">{parts.join(" · ")}</p>;
}
