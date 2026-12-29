"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import { getScreenSession, leaveScreen, screenFrameUrl, sendScreenChat } from "@/lib/api";
import type { ScreenMessage, ScreenViewer } from "@/lib/types";
import { Icon } from "@/components/ui/Icon";
import { Sheet } from "@/components/ui/Sheet";
import { Spinner, cn } from "@/components/ui/primitives";
import { locale, tr } from "@/lib/i18n";

const FRAME_PAUSE_MS = 400;   // pausa entre um quadro e o próximo
const SESSION_POLL_MS = 1500; // quem está vendo + mensagens novas

/**
 * Tela remota SOMENTE PARA VER: não envia toque, mouse nem teclado ao PC.
 * Enquanto está aberta, o PC mostra um aviso fixo ("sua tela está sendo vista").
 * O chat é entre os aparelhos pareados que estão vendo a tela.
 */
export function RemoteScreenSheet({ open, onClose }: { open: boolean; onClose: () => void }) {
  return (
    <Sheet open={open} onClose={onClose} title={tr("Tela do PC")} icon="monitor" className="sm:max-w-3xl" bodyClassName="px-3 sm:px-5">
      {open && <RemoteScreen />}
    </Sheet>
  );
}

function RemoteScreen() {
  const [frame, setFrame] = useState(0);
  const [loaded, setLoaded] = useState(false);
  const [frameError, setFrameError] = useState(false);
  const [viewers, setViewers] = useState<ScreenViewer[]>([]);
  const [messages, setMessages] = useState<ScreenMessage[]>([]);
  const [text, setText] = useState("");
  const [sending, setSending] = useState(false);
  const [chatError, setChatError] = useState<string | null>(null);
  const lastId = useRef(0);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const screenBox = useRef<HTMLDivElement>(null);
  const chatEnd = useRef<HTMLLIElement>(null);

  const src = screenFrameUrl(frame);

  // Ao sair (fechar o pop-up), avisa o PC.
  useEffect(() => {
    return () => {
      if (timer.current) clearTimeout(timer.current);
      void leaveScreen();
    };
  }, []);

  // Quem está vendo + mensagens novas.
  useEffect(() => {
    let alive = true;
    async function poll() {
      if (document.hidden) return;
      try {
        const s = await getScreenSession(lastId.current);
        if (!alive) return;
        setViewers(s.viewers);
        if (s.messages.length) {
          lastId.current = s.messages[s.messages.length - 1].id;
          setMessages((prev) => [...prev, ...s.messages.filter((m) => !prev.some((p) => p.id === m.id))]);
        }
      } catch {
        // tenta de novo no próximo ciclo
      }
    }
    void poll();
    const t = setInterval(poll, SESSION_POLL_MS);
    return () => {
      alive = false;
      clearInterval(t);
    };
  }, []);

  useEffect(() => {
    chatEnd.current?.scrollIntoView({ block: "nearest" });
  }, [messages.length]);

  // Próximo quadro só depois que o anterior carregou (não acumula pedidos no 4G).
  function nextFrame(delayMs: number) {
    if (timer.current) clearTimeout(timer.current);
    timer.current = setTimeout(() => {
      if (document.hidden) return nextFrame(1000);
      setFrame((f) => f + 1);
    }, delayMs);
  }

  async function send(e: FormEvent) {
    e.preventDefault();
    const value = text.trim();
    if (!value || sending) return;
    setSending(true);
    setChatError(null);
    try {
      const msg = await sendScreenChat(value);
      lastId.current = Math.max(lastId.current, msg.id);
      setMessages((prev) => (prev.some((p) => p.id === msg.id) ? prev : [...prev, msg]));
      setText("");
    } catch (err) {
      setChatError(err instanceof Error ? err.message : tr("Não foi possível enviar."));
    } finally {
      setSending(false);
    }
  }

  function fullscreen() {
    void screenBox.current?.requestFullscreen?.().catch(() => undefined);
  }

  const others = viewers.filter((v) => !v.current);

  return (
    <div className="space-y-3 pb-2">
      <p className="flex items-center gap-2 rounded-xl bg-accent/10 px-3 py-2 text-xs text-text">
        <Icon name="eye" className="size-4 shrink-0 text-accent" />
        <span>
          <span className="font-semibold">{tr("Somente visualização.")}</span>{tr(" Você não controla o PC; enquanto vê, o PC mostra um aviso na tela.")}
        </span>
      </p>

      <div
        ref={screenBox}
        className="relative overflow-hidden rounded-xl border border-border bg-black [&:fullscreen]:grid [&:fullscreen]:place-items-center"
      >
        {src ? (
          <>
            {/* eslint-disable-next-line @next/next/no-img-element -- quadro ao vivo servido pela API */}
            <img
              src={src}
              alt={tr("Tela do PC ao vivo")}
              className={cn("block h-auto w-full object-contain", !loaded && "aspect-video")}
              onLoad={() => {
                setLoaded(true);
                setFrameError(false);
                nextFrame(FRAME_PAUSE_MS);
              }}
              onError={() => {
                setFrameError(true);
                nextFrame(2000);
              }}
            />
            {!loaded && (
              <div className="absolute inset-0 grid place-items-center text-white/80">
                <Spinner className="size-6" />
              </div>
            )}
          </>
        ) : (
          <div className="grid aspect-video place-items-center bg-surface-2 text-sm text-muted">
            {tr("Tela simulada (modo demonstração)")}
          </div>
        )}
        <span className="absolute top-2 left-2 flex items-center gap-1.5 rounded-lg bg-black/75 px-2 py-0.5 text-xs font-semibold text-white">
          <span className={cn("size-1.5 rounded-full", frameError ? "bg-warning" : "bg-accent")} />
          {frameError ? tr("Reconectando") : tr("Ao vivo")}
        </span>
        {src && (
          <button
            type="button"
            onClick={fullscreen}
            aria-label={tr("Tela cheia")}
            className="absolute right-2 bottom-2 grid size-11 place-items-center rounded-xl bg-black/75 text-white"
          >
            <Icon name="expand" className="size-4" />
          </button>
        )}
      </div>

      <section aria-label={tr("Chat")} className="rounded-2xl border border-border bg-surface-2">
        <header className="flex items-center justify-between gap-2 border-b border-border px-3 py-2">
          <h3 className="flex items-center gap-1.5 text-sm font-semibold">
            <Icon name="chat" className="size-4 text-accent" />{tr(" Chat")}
          </h3>
          <span className="truncate text-xs text-muted">
            {others.length === 0
              ? tr("Só você está vendo")
              : tr("Vendo também: {0}", others.map((v) => v.name).join(", "))}
          </span>
        </header>

        <ol className="max-h-48 space-y-2 overflow-y-auto px-3 py-2" aria-live="polite">
          {messages.length === 0 && (
            <li className="py-3 text-center text-xs text-muted">
              {tr("Mensagens aparecem numa janela de chat no PC (quem estiver nele pode responder) e nos aparelhos que estão vendo a tela.")}
            </li>
          )}
          {messages.map((m) => (
            <li key={m.id} className={cn("flex flex-col", m.mine ? "items-end" : "items-start")}>
              {!m.mine && <span className="px-1 text-xs text-muted">{m.deviceName}</span>}
              <p
                className={cn(
                  "max-w-[85%] rounded-2xl px-3 py-1.5 text-sm break-words whitespace-pre-wrap",
                  m.mine ? "bg-accent text-white" : "bg-surface text-text",
                )}
              >
                {m.text}
              </p>
              <time className="px-1 text-xs text-muted" dateTime={m.sentAt}>
                {new Date(m.sentAt).toLocaleTimeString(locale(), { hour: "2-digit", minute: "2-digit" })}
              </time>
            </li>
          ))}
          <li ref={chatEnd} aria-hidden />
        </ol>

        <form onSubmit={send} className="flex items-center gap-2 border-t border-border p-2">
          <input
            value={text}
            onChange={(e) => setText(e.target.value)}
            maxLength={500}
            placeholder={tr("Mensagem…")}
            aria-label={tr("Mensagem")}
            className="min-w-0 flex-1 min-h-11 rounded-xl border border-border bg-surface px-3 text-base outline-none focus:border-accent"
          />
          <button
            type="submit"
            disabled={!text.trim() || sending}
            aria-label={tr("Enviar")}
            className="grid size-11 shrink-0 place-items-center rounded-xl bg-accent text-white disabled:opacity-50"
          >
            {sending ? <Spinner className="size-4" /> : <Icon name="send" className="size-4" />}
          </button>
        </form>
        {chatError && <p className="px-3 pb-2 text-xs text-critical">{chatError}</p>}
      </section>
    </div>
  );
}
