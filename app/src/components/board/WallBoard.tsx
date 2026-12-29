"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { getAccess } from "@/lib/api";
import { getActiveSession, listAntPlans, usd } from "@/lib/ant";
import type { AccessStatus, SessionPanel, SessionTask } from "@/lib/types";
import { STATUS } from "@/components/integrations/AntTab";
import { ErrorText, reason } from "@/components/integrations/antUi";
import { COLUMNS, Decide, useSession } from "@/components/integrations/SessionSheet";
import { NoticeCenter } from "@/components/layout/NoticeCenter";
import { AccessForm } from "@/components/tools/AccessSheet";
import { Icon, type IconName } from "@/components/ui/Icon";
import { Badge, Empty, Meter, Skeleton, cn } from "@/components/ui/primitives";
import { locale, tr } from "@/lib/i18n";
import { useLanguage } from "@/lib/useLanguage";
import { useFullscreen, useWakeLock } from "@/lib/wall";

const EVERY = 8000;

/** Quadro para deixar num tablet ou monitor de parede: 5 linhas, uma por estado, com a tela sempre acesa. */
export function WallBoard() {
  useLanguage();
  const router = useRouter();
  const awake = useWakeLock();
  const [full, toggleFull] = useFullscreen();
  const [access, setAccess] = useState<AccessStatus | null>(null);
  const [plan, setPlan] = useState<string | null | undefined>(undefined);
  const [error, setError] = useState<string | null>(null);
  const granted = access !== null && access.grantedUntil !== null;

  useEffect(() => {
    let alive = true;
    getAccess()
      .then((a) => alive && setAccess(a))
      .catch((e) => alive && setError(reason(e)));
    return () => {
      alive = false;
    };
  }, []);

  // Segue sozinho o plano em execução. Sem nenhum, fica no último que apareceu.
  useEffect(() => {
    if (!granted) return;
    let alive = true;
    const load = async () => {
      try {
        const active = (await getActiveSession())?.id;
        const last = active ?? (await listAntPlans())[0]?.id ?? null;
        if (!alive) return;
        setPlan((current) => active ?? current ?? last);
        setError(null);
      } catch (e) {
        if (alive) setError(reason(e));
      }
    };
    void load();
    const timer = setInterval(load, EVERY);
    return () => {
      alive = false;
      clearInterval(timer);
    };
  }, [granted]);

  const buttons = (
    <div className="flex shrink-0 items-center">
      <Action icon="expand" label={full ? tr("Sair da tela cheia") : tr("Tela cheia")} onClick={toggleFull} />
      <Action icon="x" label={tr("Fechar o quadro")} onClick={() => router.push("/")} />
    </div>
  );

  return (
    <div className="flex h-dvh flex-col overflow-hidden pt-[env(safe-area-inset-top)] pr-[env(safe-area-inset-right)] pb-[env(safe-area-inset-bottom)] pl-[env(safe-area-inset-left)]">
      {granted && plan ? (
        <Board key={plan} id={plan} awake={awake} buttons={buttons} />
      ) : (
        <>
          <div className="flex justify-end border-b border-border bg-surface px-3 py-1.5">{buttons}</div>
          <div className="mx-auto w-full max-w-xl flex-1 overflow-y-auto p-5">
            {error && <ErrorText>{error}</ErrorText>}
            {!error && !access && <Skeleton className="h-64" />}
            {access && !granted && <AccessForm status={access} onGranted={setAccess} />}
            {granted && plan === undefined && !error && <Skeleton className="h-64" />}
            {granted && plan === null && <Empty icon="board">{tr("Nenhum plano ainda. Crie um em Integrações › Ant e ele aparece aqui.")}</Empty>}
          </div>
        </>
      )}
      <NoticeCenter />
    </div>
  );
}

function Action({ icon, label, onClick }: { icon: IconName; label: string; onClick: () => void }) {
  return (
    <button type="button" onClick={onClick} aria-label={label} title={label} className="grid size-11 place-items-center rounded-xl text-muted hover:bg-surface-2 hover:text-text">
      <Icon name={icon} className="size-5" />
    </button>
  );
}

function Board({ id, awake, buttons }: { id: string; awake: boolean; buttons: React.ReactNode }) {
  const { panel, live, error } = useSession(id);
  return (
    <>
      <header className="flex items-center gap-4 border-b border-border bg-surface py-1.5 pr-3 pl-4">
        <div className="min-w-0 flex-1 space-y-1">
          <div className="flex items-center gap-2.5">
            <h1 className="truncate text-lg font-bold tracking-tight lg:text-2xl">{panel?.name ?? " "}</h1>
            {panel && <Badge className={cn("shrink-0", STATUS[panel.status].className)}>{STATUS[panel.status].label}</Badge>}
          </div>
          {panel && <Meter value={panel.progress.percent} label={tr("Progresso")} />}
        </div>
        {panel && <Numbers panel={panel} />}
        <div className="hidden text-right text-xs text-muted sm:block" role="status">
          <Clock />
          <p className="flex items-center justify-end gap-1.5">
            <span className={cn("size-1.5 rounded-full", live ? "bg-ok" : "bg-warning")} aria-hidden />
            {live ? tr("Ao vivo") : tr("Reconectando")}
          </p>
          <p>{awake ? tr("Tela sempre acesa") : tr("A tela pode apagar")}</p>
        </div>
        {buttons}
      </header>
      {error && <div className="p-3"><ErrorText>{error}</ErrorText></div>}
      {!panel && !error && <Skeleton className="m-4 flex-1" />}
      {panel && (
        <div className="grid min-h-0 flex-1 grid-cols-1 grid-rows-5 divide-y divide-border">
          {COLUMNS.map((c) => {
            const mine = panel.tasks.filter((t) => t.column === c.id);
            return (
              <section key={c.id} aria-label={c.label} className={cn("flex min-h-0 flex-col sm:flex-row", c.id === "aprovacao" && mine.length > 0 && "bg-warning/10")}>
                <h2 className="flex shrink-0 items-center gap-2 px-4 pt-1.5 text-sm font-semibold sm:w-44 sm:border-r sm:border-border sm:pt-0 lg:w-56 lg:text-lg">
                  <span className={cn("size-2.5 shrink-0 rounded-full", c.dot)} aria-hidden />
                  <span className="min-w-0 flex-1">{c.label}</span>
                  <span className="text-xl font-bold tabular-nums lg:text-3xl">{mine.length}</span>
                </h2>
                <div className="flex min-h-0 min-w-0 flex-1 gap-2 overflow-x-auto p-2">
                  {mine.map((t) => (
                    <Card key={t.number} plan={id} task={t} />
                  ))}
                </div>
              </section>
            );
          })}
        </div>
      )}
    </>
  );
}

function Numbers({ panel }: { panel: SessionPanel }) {
  return (
    <dl className="flex shrink-0 gap-4 text-right">
      <div>
        <dt className="text-xs text-muted">{tr("Progresso")}</dt>
        <dd className="text-lg font-bold tabular-nums lg:text-2xl">{panel.progress.done}/{panel.progress.total}</dd>
      </div>
      <div className="hidden md:block">
        <dt className="text-xs text-muted">{tr("Custo da sessão")}</dt>
        <dd className="text-lg font-bold tabular-nums lg:text-2xl">{usd(panel.cost.sessionUsd)}</dd>
      </div>
    </dl>
  );
}

function Card({ plan, task }: { plan: string; task: SessionTask }) {
  return (
    <article className="flex w-60 shrink-0 flex-col gap-1 overflow-y-auto rounded-xl border border-border bg-surface p-2.5 text-xs lg:w-80 lg:text-sm">
      <p className={cn("text-sm font-medium break-words lg:text-base", task.column === "aprovacao" ? "line-clamp-2" : "line-clamp-3")}>{task.title}</p>
      <p className="text-muted">
        T{task.number} · {task.worker}
      </p>
      {task.reason && <p className="line-clamp-2 break-words text-critical">{task.reason}</p>}
      {task.column === "aprovacao" && <Decide plan={plan} task={task.number} />}
    </article>
  );
}

function Clock() {
  const [now, setNow] = useState<Date | null>(null);
  useEffect(() => {
    const tick = () => setNow(new Date());
    const first = setTimeout(tick);
    const timer = setInterval(tick, 5000);
    return () => {
      clearTimeout(first);
      clearInterval(timer);
    };
  }, []);
  return <p className="text-lg font-bold text-text tabular-nums lg:text-2xl">{now?.toLocaleTimeString(locale(), { hour: "2-digit", minute: "2-digit" }) ?? "--:--"}</p>;
}
