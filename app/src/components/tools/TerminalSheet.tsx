"use client";

import "@xterm/xterm/css/xterm.css";
import { useEffect, useRef, useState, type FormEvent, type ReactNode } from "react";
import type { Terminal } from "@xterm/xterm";
import type { FitAddon } from "@xterm/addon-fit";
import {
  TerminalApiError,
  closeTerminal,
  getTerminalStatus,
  openTerminal,
  readTerminal,
  requestTerminal,
  resizeTerminal,
  sendTerminalInput,
} from "@/lib/api";
import type { TerminalStatus } from "@/lib/types";
import { Icon } from "@/components/ui/Icon";
import { Sheet } from "@/components/ui/Sheet";
import { Spinner, cn } from "@/components/ui/primitives";

/**
 * Terminal remoto: o cmd do PC no celular.
 * 1. "Pedir acesso" avisa o PC.  2. No PC, o painel (Terminal remoto › Gerar senha) ou
 *    `paradgma remote terminal authorize` mostra a senha.
 * 3. Digitada a senha, abre o terminal. A sessão vale enquanto este pop-up estiver aberto.
 */
export function TerminalSheet({ open, onClose }: { open: boolean; onClose: () => void }) {
  return (
    <Sheet open={open} onClose={onClose} title="Terminal remoto" className="sm:max-w-3xl" bodyClassName="px-3 sm:px-5">
      {open && <RemoteTerminal />}
    </Sheet>
  );
}

type Stage =
  | { kind: "loading" }
  | { kind: "disabled" }
  | { kind: "intro" }
  | { kind: "code" }
  | { kind: "open"; token: string }
  | { kind: "ended"; reason: string };

function RemoteTerminal() {
  const [status, setStatus] = useState<TerminalStatus | null>(null);
  const [stage, setStage] = useState<Stage>({ kind: "loading" });
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [code, setCode] = useState("");

  useEffect(() => {
    getTerminalStatus()
      .then((s) => {
        setStatus(s);
        setStage(!s.enabled ? { kind: "disabled" } : s.pending ? { kind: "code" } : { kind: "intro" });
      })
      .catch((e: Error) => {
        setError(e.message);
        setStage({ kind: "intro" });
      });
  }, []);

  async function ask() {
    setBusy(true);
    setError(null);
    try {
      await requestTerminal();
      setCode("");
      setStage({ kind: "code" });
    } catch (e) {
      setError(e instanceof Error ? e.message : "Não foi possível pedir acesso.");
    } finally {
      setBusy(false);
    }
  }

  async function enter(e: FormEvent) {
    e.preventDefault();
    if (busy) return;
    setBusy(true);
    setError(null);
    try {
      // Tamanho inicial aproximado; o terminal se ajusta ao abrir.
      const opened = await openTerminal(code, 60, 20);
      setStage({ kind: "open", token: opened.token });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Não foi possível abrir o terminal.");
    } finally {
      setBusy(false);
    }
  }

  const shell = status?.shell ?? "cmd";

  if (stage.kind === "loading") {
    return (
      <div className="grid place-items-center py-10">
        <Spinner className="size-6" />
      </div>
    );
  }

  if (stage.kind === "open") {
    return <TerminalView token={stage.token} onEnded={(reason) => setStage({ kind: "ended", reason })} />;
  }

  return (
    <div className="space-y-4 pb-2">
      {stage.kind === "disabled" && (
        <Notice tone="muted">
          <p className="font-semibold text-text">O terminal remoto está desativado neste PC.</p>
          <p className="mt-1">
            Ele vem desligado porque dá controle total do PC. Para usar, o dono do PC coloca no{" "}
            <code className="font-mono text-text">api/config.toml</code>:
          </p>
          <pre className="mt-2 rounded-lg bg-surface px-3 py-2 font-mono text-xs text-text">{"[terminal]\nenabled = true"}</pre>
          <p className="mt-2">e reinicia o Paradgma.</p>
        </Notice>
      )}

      {stage.kind === "ended" && (
        <Notice tone="muted">
          <p className="font-semibold text-text">Terminal encerrado.</p>
          <p className="mt-1">{stage.reason}</p>
        </Notice>
      )}

      {(stage.kind === "intro" || stage.kind === "ended") && (
        <>
          <Notice tone="warn">
            Abre o <span className="font-semibold">{shell}</span> do PC aqui no celular: os comandos rodam de verdade no
            PC. Para liberar, alguém no PC precisa gerar uma senha. Enquanto o terminal estiver aberto, o PC mostra um
            aviso na tela.
          </Notice>
          <button
            type="button"
            onClick={ask}
            disabled={busy}
            className="flex min-h-11 w-full items-center justify-center gap-2 rounded-xl bg-accent text-sm font-semibold text-white hover:bg-accent-strong disabled:opacity-60"
          >
            {busy ? <Spinner className="size-4" /> : <Icon name="terminal" className="size-4" />}
            Pedir acesso ao terminal
          </button>
        </>
      )}

      {stage.kind === "code" && (
        <form onSubmit={enter} className="space-y-3">
          <Notice tone="accent">
            <p className="font-semibold text-text">Pedido enviado ao PC.</p>
            <p className="mt-1">
              No PC, abra o Paradgma (ícone na bandeja) › Terminal remoto › Gerar senha, ou rode o comando abaixo.
              Depois digite aqui a senha que aparecer:
            </p>
            <pre className="mt-2 overflow-x-auto rounded-lg bg-surface px-3 py-2 font-mono text-xs text-text">
              paradgma remote terminal authorize
            </pre>
            <p className="mt-2 text-xs">
              A senha vale {status?.codeMinutes ?? 5} minutos, só uma vez e só neste aparelho.
            </p>
          </Notice>
          <label className="block text-xs font-medium text-muted" htmlFor="terminal-code">
            Senha do terminal
          </label>
          <input
            id="terminal-code"
            value={code}
            onChange={(e) => setCode(e.target.value.toUpperCase())}
            autoComplete="off"
            autoCapitalize="characters"
            spellCheck={false}
            maxLength={9}
            placeholder="ABCD 1234"
            className="min-h-12 w-full rounded-xl border border-border bg-surface px-3 text-center font-mono text-lg tracking-[0.3em] outline-none placeholder:text-muted/60 focus:border-accent"
          />
          <div className="grid grid-cols-2 gap-2">
            <button
              type="button"
              onClick={ask}
              disabled={busy}
              className="min-h-11 rounded-xl border border-border text-sm font-medium hover:bg-surface-2 disabled:opacity-60"
            >
              Pedir de novo
            </button>
            <button
              type="submit"
              disabled={busy || code.replace(/\s/g, "").length < 8}
              className="flex min-h-11 items-center justify-center gap-2 rounded-xl bg-accent text-sm font-semibold text-white hover:bg-accent-strong disabled:opacity-50"
            >
              {busy && <Spinner className="size-4" />}
              Abrir terminal
            </button>
          </div>
        </form>
      )}

      {error && <p className="rounded-xl bg-critical/10 px-3 py-2 text-sm text-critical">{error}</p>}
    </div>
  );
}

function Notice({ tone, children }: { tone: "warn" | "accent" | "muted"; children: ReactNode }) {
  return (
    <div
      className={cn(
        "rounded-xl px-3 py-2.5 text-sm text-muted",
        tone === "warn" && "border border-critical/30 bg-critical/10",
        tone === "accent" && "bg-accent/10",
        tone === "muted" && "bg-surface-2",
      )}
    >
      {children}
    </div>
  );
}

// Teclas que o teclado do celular não tem.
const KEYS: { label: string; data: string; aria: string }[] = [
  { label: "Esc", data: "\x1b", aria: "Esc" },
  { label: "Tab", data: "\t", aria: "Tab" },
  { label: "Ctrl+C", data: "\x03", aria: "Ctrl+C (interromper)" },
  { label: "↑", data: "\x1b[A", aria: "Seta para cima" },
  { label: "↓", data: "\x1b[B", aria: "Seta para baixo" },
  { label: "←", data: "\x1b[D", aria: "Seta para a esquerda" },
  { label: "→", data: "\x1b[C", aria: "Seta para a direita" },
];

// Fechamento adiado: no desenvolvimento o React monta a tela duas vezes seguidas
// (StrictMode); a 2ª montagem cancela o fechamento pedido pela 1ª.
const closeTimers = new Map<string, ReturnType<typeof setTimeout>>();

function TerminalView({ token, onEnded }: { token: string; onEnded: (reason: string) => void }) {
  const box = useRef<HTMLDivElement>(null);
  const term = useRef<Terminal | null>(null);
  // Envia teclas ao PC (definido quando o terminal abre; usado também pelas teclas especiais).
  const typeRef = useRef<(data: string) => void>(() => undefined);
  // Sempre a versão mais nova do callback, sem reabrir o terminal quando o pai renderiza.
  const onEndedRef = useRef(onEnded);
  useEffect(() => {
    onEndedRef.current = onEnded;
  });
  const [ready, setReady] = useState(false);

  useEffect(() => {
    clearTimeout(closeTimers.get(token));
    closeTimers.delete(token);
    const abort = new AbortController();
    let ended = false;
    let pending = "";
    let sending = false;
    let observer: ResizeObserver | null = null;

    function finish(reason: string) {
      if (ended) return;
      ended = true;
      onEndedRef.current(reason);
    }

    // Envia o que foi digitado em lotes, um pedido por vez, na ordem.
    async function flush() {
      if (sending || !pending || ended) return;
      sending = true;
      const data = pending.slice(0, 4096);
      pending = pending.slice(data.length);
      try {
        await sendTerminalInput(token, data);
      } catch (e) {
        if (e instanceof TerminalApiError && (e.status === 401 || e.status === 410)) finish(e.message);
      } finally {
        sending = false;
        if (pending) void flush();
      }
    }

    // Fechar a aba ou o navegador também encerra a sessão.
    const onPageHide = () => void closeTerminal(token);
    window.addEventListener("pagehide", onPageHide);

    typeRef.current = (data: string) => {
      pending += data;
      void flush();
    };

    (async () => {
      const [{ Terminal }, { FitAddon }] = await Promise.all([import("@xterm/xterm"), import("@xterm/addon-fit")]);
      if (abort.signal.aborted || !box.current) return;
      const t = new Terminal({
        cursorBlink: true,
        fontFamily: "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace",
        fontSize: 13,
        scrollback: 3000,
        theme: { background: "#0c0c0c", foreground: "#e6e6e6", cursor: "#f97316" },
      });
      const fit: FitAddon = new FitAddon();
      t.loadAddon(fit);
      t.open(box.current);
      term.current = t;
      t.onData((data) => typeRef.current(data));
      const sync = () => {
        fit.fit();
        void resizeTerminal(token, t.cols, t.rows);
      };
      sync();
      observer = new ResizeObserver(sync);
      observer.observe(box.current);
      setReady(true);
      t.focus();

      // Saída do PC: long-polling (cada pedido espera até 20 s por novidade).
      let after = 0;
      while (!abort.signal.aborted && !ended) {
        try {
          const out = await readTerminal(token, after, abort.signal);
          if (out.data) t.write(out.data);
          after = out.next;
          if (out.closed) {
            finish(out.reason ?? "Sessão encerrada.");
            break;
          }
        } catch (e) {
          if (abort.signal.aborted) break;
          if (e instanceof TerminalApiError && (e.status === 401 || e.status === 403 || e.status === 410)) {
            finish(e.message);
            break;
          }
          await new Promise((r) => setTimeout(r, 1500)); // rede instável: tenta de novo
        }
      }
    })();

    return () => {
      abort.abort();
      observer?.disconnect();
      term.current?.dispose();
      term.current = null;
      typeRef.current = () => undefined;
      window.removeEventListener("pagehide", onPageHide);
      // Fechar o pop-up encerra a sessão no PC.
      if (!ended) {
        ended = true;
        closeTimers.set(
          token,
          setTimeout(() => {
            closeTimers.delete(token);
            void closeTerminal(token);
          }, 300),
        );
      }
    };
  }, [token]);

  return (
    <div className="space-y-2 pb-2">
      <p className="flex items-center gap-2 rounded-xl bg-critical/10 px-3 py-2 text-xs text-text">
        <Icon name="alert" className="size-4 shrink-0 text-critical" />
        <span>
          Os comandos rodam <span className="font-semibold">de verdade</span> no PC. Fechar este pop-up encerra o
          terminal.
        </span>
      </p>
      <div
        className="relative h-[52dvh] min-h-64 overflow-hidden rounded-xl border border-border bg-[#0c0c0c] p-1.5"
        onClick={() => term.current?.focus()}
      >
        <div ref={box} className="size-full" />
        {!ready && (
          <div className="absolute inset-0 grid place-items-center">
            <Spinner className="size-6 text-white" />
          </div>
        )}
      </div>
      <div className="flex gap-1.5 overflow-x-auto pb-1" role="toolbar" aria-label="Teclas especiais">
        {KEYS.map((k) => (
          <button
            key={k.label}
            type="button"
            aria-label={k.aria}
            onClick={() => {
              typeRef.current(k.data);
              term.current?.focus();
            }}
            className="min-h-9 shrink-0 rounded-lg border border-border bg-surface-2 px-3 font-mono text-xs font-semibold active:scale-95"
          >
            {k.label}
          </button>
        ))}
      </div>
    </div>
  );
}
