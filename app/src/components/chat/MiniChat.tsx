"use client";

import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { startTask, type TaskHandle } from "@/lib/api";
import { cleanAiText } from "@/lib/sanitize";
import type { Confirmation, TaskEvent } from "@/lib/types";
import { Icon } from "@/components/ui/Icon";
import { Button, Spinner, cn } from "@/components/ui/primitives";
import { ConfirmationCard, type ConfirmationState } from "./ConfirmationCard";
import { tr } from "@/lib/i18n";

const MAX_REQUEST = 4000;

const TOOL_LABELS: Record<string, string> = {
  get system_info() { return tr("Consultando informações do sistema"); },
  get resource_usage() { return tr("Medindo uso de CPU, RAM e disco"); },
  get disk_space() { return tr("Verificando espaço em disco"); },
  get battery_status() { return tr("Verificando a bateria"); },
  get network_status() { return tr("Verificando a rede"); },
  get list_processes() { return tr("Listando processos"); },
  get list_apps() { return tr("Listando aplicativos"); },
  get open_app() { return tr("Abrindo aplicativo"); },
  get close_app() { return tr("Fechando aplicativo"); },
  get open_url() { return tr("Abrindo no navegador"); },
  get web_search() { return tr("Pesquisando no navegador"); },
  get search_files() { return tr("Procurando arquivos"); },
  get largest_files() { return tr("Procurando os maiores arquivos"); },
  get screenshot() { return tr("Capturando a tela"); },
  get find_project() { return tr("Procurando projeto"); },
  get set_volume() { return tr("Ajustando o volume"); },
  get lock_pc() { return tr("Bloqueando o PC"); },
  get suspend_pc() { return tr("Suspendendo o PC"); },
  get shutdown_pc() { return tr("Desligando o PC"); },
};

type Item =
  | { id: number; kind: "user"; text: string }
  | { id: number; kind: "assistant"; text: string }
  | { id: number; kind: "step"; tool: string; status: "running" | "done" | "failed" }
  | { id: number; kind: "confirmation"; confirmation: Confirmation; state: ConfirmationState }
  | { id: number; kind: "notice"; text: string; tone: "muted" | "error" };

// Omit distributivo: preserva cada variante da união.
type WithoutId<T> = T extends unknown ? Omit<T, "id"> : never;
type NewItem = WithoutId<Item>;

const examples = () => [tr("Quanto de RAM estou usando?"), tr("Por que o PC está lento?"), tr("Abaixe o volume")];

export function MiniChat({
  draft,
  onDraftChange,
  inputRef,
  onBusyChange,
  onConfirmationNeeded,
  onConfirmationsResolved,
}: {
  draft: string;
  onDraftChange: (value: string) => void;
  inputRef: React.RefObject<HTMLTextAreaElement | null>;
  onBusyChange?: (busy: boolean) => void;
  onConfirmationNeeded?: () => void;
  onConfirmationsResolved?: () => void;
}) {
  const [items, setItems] = useState<Item[]>([]);
  const [running, setRunning] = useState(false);
  const handleRef = useRef<TaskHandle | null>(null);
  const nextId = useRef(0);
  const listRef = useRef<HTMLDivElement>(null);

  const hasPending = items.some((it) => it.kind === "confirmation" && it.state === "pending");

  useEffect(() => {
    onBusyChange?.(running);
  }, [running, onBusyChange]);

  useEffect(() => {
    if (!hasPending) onConfirmationsResolved?.();
  }, [hasPending, onConfirmationsResolved]);

  const push = useCallback((item: NewItem) => {
    const id = nextId.current++;
    setItems((prev) => [...prev, { ...item, id } as Item]);
  }, []);

  useEffect(() => {
    listRef.current?.scrollTo({ top: listRef.current.scrollHeight, behavior: "smooth" });
  }, [items]);

  const onEvent = useCallback(
    (e: TaskEvent) => {
      switch (e.type) {
        case "tool.requested":
          push({ kind: "step", tool: e.tool, status: "running" });
          break;
        case "tool.completed":
        case "tool.failed":
          setItems((prev) => {
            const copy = [...prev];
            for (let i = copy.length - 1; i >= 0; i--) {
              const it = copy[i];
              if (it.kind === "step" && it.tool === e.tool && it.status === "running") {
                copy[i] = { ...it, status: e.type === "tool.completed" ? "done" : "failed" };
                break;
              }
            }
            return copy;
          });
          break;
        case "confirmation.needed":
          push({ kind: "confirmation", confirmation: e.confirmation, state: "pending" });
          onConfirmationNeeded?.();
          break;
        case "confirmation.result":
          setItems((prev) =>
            prev.map((it) =>
              it.kind === "confirmation" && it.confirmation.id === e.confirmationId && it.state === "pending"
                ? { ...it, state: e.approved ? "approved" : "denied" }
                : it,
            ),
          );
          break;
        case "message":
          push({ kind: "assistant", text: e.text });
          break;
        case "task.failed":
          push({ kind: "notice", text: tr("Falhou: {0}", e.error), tone: "error" });
          setRunning(false);
          break;
        case "task.cancelled":
          push({ kind: "notice", text: tr("Tarefa cancelada."), tone: "muted" });
          setRunning(false);
          break;
        case "task.completed":
          setRunning(false);
          break;
      }
    },
    [push, onConfirmationNeeded],
  );

  function submit(e?: FormEvent) {
    e?.preventDefault();
    const text = draft.trim();
    if (!text || running) return;
    push({ kind: "user", text });
    onDraftChange("");
    setRunning(true);
    handleRef.current = startTask(text, onEvent);
  }

  const decide = useCallback((confirmationId: string, approved: boolean) => {
    setItems((prev) =>
      prev.map((it) =>
        it.kind === "confirmation" && it.confirmation.id === confirmationId && it.state === "pending"
          ? { ...it, state: approved ? "approved" : "denied" }
          : it,
      ),
    );
    void handleRef.current?.decide(confirmationId, approved);
  }, []);

  return (
    <>
      {running && (
        <div className="mb-2 flex items-center justify-between rounded-xl bg-surface-2 px-3 py-2 text-xs text-muted">
          <span className="flex items-center gap-2">
            <Spinner className="size-3" />{tr(" Executando no PC…")}
          </span>
          <Button variant="ghost" className="min-h-7 px-2 text-xs" onClick={() => handleRef.current?.cancel()}>
            <Icon name="stop" className="size-3.5" />{tr(" Cancelar")}
          </Button>
        </div>
      )}
      <div ref={listRef} className="min-h-0 flex-1 space-y-2 overflow-y-auto py-1" aria-live="polite">
        {items.length === 0 && (
          <div className="py-2">
            <p className="mb-3 text-sm text-muted">{tr("Peça algo ao seu PC. Exemplos:")}</p>
            <div className="flex flex-wrap gap-1.5">
              {examples().map((ex) => (
                <button
                  key={ex}
                  type="button"
                  onClick={() => onDraftChange(ex)}
                  className="min-h-10 rounded-xl border border-border px-3 text-left text-sm hover:border-accent hover:text-accent"
                >
                  {ex}
                </button>
              ))}
            </div>
          </div>
        )}

        {items.map((it) => {
          switch (it.kind) {
            case "user":
              return (
                <p key={it.id} className="ml-auto w-fit max-w-[85%] rounded-2xl rounded-br-md bg-accent px-3 py-2 text-sm text-white">
                  {it.text}
                </p>
              );
            case "assistant":
              return (
                <p key={it.id} className="w-fit max-w-[85%] rounded-2xl rounded-bl-md bg-surface-2 px-3 py-2 text-sm whitespace-pre-line">
                  {cleanAiText(it.text)}
                </p>
              );
            case "step":
              return (
                <p key={it.id} className="flex items-center gap-2 px-1 text-xs text-muted">
                  {it.status === "running" ? (
                    <Spinner className="size-3" />
                  ) : (
                    <Icon name={it.status === "done" ? "check" : "x"} className={cn("size-3.5", it.status === "done" ? "text-ok" : "text-critical")} />
                  )}
                  {TOOL_LABELS[it.tool] ?? it.tool}
                </p>
              );
            case "confirmation":
              return (
                <ConfirmationCard
                  key={it.id}
                  confirmation={it.confirmation}
                  state={it.state}
                  onDecide={(approved) => decide(it.confirmation.id, approved)}
                />
              );
            case "notice":
              return (
                <p key={it.id} className={cn("px-1 text-xs", it.tone === "error" ? "text-critical" : "text-muted")}>
                  {it.text}
                </p>
              );
          }
        })}
      </div>

      <form onSubmit={submit} className="mt-3 flex items-end gap-2">
        <label htmlFor="chat-input" className="sr-only">
          {tr("Pedido")}
        </label>
        <textarea
          id="chat-input"
          ref={inputRef}
          value={draft}
          onChange={(e) => onDraftChange(e.target.value.slice(0, MAX_REQUEST))}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              submit();
            }
          }}
          rows={1}
          placeholder={running ? tr("Aguardando a tarefa atual…") : tr("Digite um pedido…")}
          disabled={running}
          className="max-h-32 min-h-11 flex-1 resize-none rounded-xl border border-border bg-surface px-3 py-2.5 text-base outline-none placeholder:text-muted focus:border-accent disabled:opacity-60"
        />
        <Button type="submit" className="size-11 shrink-0 px-0" disabled={running || !draft.trim()} aria-label={tr("Enviar pedido")}>
          <Icon name="send" className="size-4" />
        </Button>
      </form>
    </>
  );
}
