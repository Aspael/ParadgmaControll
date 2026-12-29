"use client";

import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import { getServerDemoMode, isDemoMode, subscribeDemoMode } from "@/lib/mode";
import { refreshPush, registerWorker, watchNotices, type Notice } from "@/lib/notices";
import { tr } from "@/lib/i18n";
import { useLanguage } from "@/lib/useLanguage";
import { Decide, SessionSheet } from "@/components/integrations/SessionSheet";
import { Icon } from "@/components/ui/Icon";

const SHOWN_FOR = 8000; // um pedido de aprovação fica até a pessoa responder ou fechar
const MAX = 3;

/** Avisos com o app aberto. Também abre o painel do plano quando a pessoa toca numa notificação. */
export function NoticeCenter() {
  const language = useLanguage();
  const demo = useSyncExternalStore(subscribeDemoMode, isDemoMode, getServerDemoMode);
  const [notices, setNotices] = useState<Notice[]>([]);
  const [session, setSession] = useState<string | null>(null);
  const seen = useRef(new Set<number>());

  const drop = (id: number) => setNotices((all) => all.filter((n) => n.id !== id));

  useEffect(() => {
    if (demo) return;
    const timers = new Set<ReturnType<typeof setTimeout>>();
    // O mesmo aviso pode chegar pelo SSE e pelo push.
    const receive = (notice: Notice) => {
      if (seen.current.has(notice.id)) return;
      seen.current.add(notice.id);
      setNotices((all) => [notice, ...all.filter((n) => n.plan === null || n.plan !== notice.plan || n.task !== notice.task)].slice(0, MAX));
      if (notice.kind !== "approval") timers.add(setTimeout(() => drop(notice.id), SHOWN_FOR));
    };
    const onMessage = (e: MessageEvent<{ type: string; notice?: Notice; session?: string | null }>) => {
      if (e.data?.type === "notice" && e.data.notice) receive(e.data.notice);
      if (e.data?.type === "open" && e.data.session) setSession(e.data.session);
    };
    registerWorker();
    void refreshPush().catch(() => undefined);
    const worker = "serviceWorker" in navigator ? navigator.serviceWorker : null;
    worker?.addEventListener("message", onMessage);
    const stop = watchNotices(receive);
    return () => {
      stop();
      worker?.removeEventListener("message", onMessage);
      timers.forEach(clearTimeout);
    };
  }, [demo, language]);

  // Toque numa notificação com o app fechado: abre em /?session=<plano>.
  useEffect(() => {
    const id = new URLSearchParams(window.location.search).get("session");
    if (!id || !/^[0-9a-f]{8}$/.test(id)) return;
    window.history.replaceState(null, "", window.location.pathname);
    void Promise.resolve().then(() => setSession(id));
  }, []);

  return (
    <>
      <div aria-live="polite" className="pointer-events-none fixed inset-x-0 top-[calc(env(safe-area-inset-top)+4rem)] z-30 mx-auto max-w-md space-y-2 px-4">
        {notices.map((n) => (
          <section key={n.id} className="pointer-events-auto rounded-xl border border-border bg-surface p-3 shadow-lg">
            <div className="flex items-start gap-2.5">
              <Icon name={n.kind === "approval" || n.kind === "failed" ? "alert" : "info"} className="mt-0.5 size-5 shrink-0 text-accent" />
              <button
                type="button"
                disabled={!n.plan}
                onClick={() => {
                  setSession(n.plan);
                  drop(n.id);
                }}
                className="min-w-0 flex-1 text-left text-sm"
              >
                <span className="block font-semibold break-words">{n.title}</span>
                <span className="line-clamp-3 break-words text-muted">{n.body}</span>
              </button>
              <button type="button" onClick={() => drop(n.id)} aria-label={tr("Fechar")} className="-mt-2 -mr-2 grid size-11 shrink-0 place-items-center text-muted hover:text-text">
                <Icon name="x" className="size-4" />
              </button>
            </div>
            {n.kind === "approval" && n.plan && n.task !== null && (
              <div className="mt-3">
                <Decide plan={n.plan} task={n.task} onDone={() => drop(n.id)} />
              </div>
            )}
          </section>
        ))}
      </div>
      <SessionSheet id={session} onClose={() => setSession(null)} />
    </>
  );
}
