"use client";

import { useEffect, useState } from "react";
import { cancelShutdown, getAccess, getShutdownSchedule, lockPc, shutdownPc, suspendPc, takeScreenshot } from "@/lib/api";
import type { AccessStatus, Screenshot, ShutdownSchedule } from "@/lib/types";
import { Icon, type IconName } from "@/components/ui/Icon";
import { ConfirmSheet, Sheet } from "@/components/ui/Sheet";
import { Button, Heading, Message, Spinner, cn } from "@/components/ui/primitives";
import { AccessSheet } from "./AccessSheet";
import { RemoteScreenSheet } from "./RemoteScreenSheet";
import { ScheduleSheet, formatSchedule } from "./ScheduleSheet";
import { TerminalSheet } from "./TerminalSheet";
import { VolumeSheet } from "./VolumeSheet";
import { WakeInfoSheet } from "./WakeInfoSheet";
import { WakeSheet } from "./WakeSheet";
import { locale, tr } from "@/lib/i18n";

// Ferramentas de controle do PC (docs/pt/mvp.md, "Controles básicos do PC").
type ToolId = "volume" | "lock" | "screen" | "screenshot" | "terminal" | "suspend" | "shutdown" | "schedule" | "wake";
type ConfirmId = "suspend" | "shutdown" | "screenshot" | "screen";
type PairedTool = "screen" | "screenshot" | "shutdown" | "schedule";

const TOOLS: { id: ToolId | "apps"; label: string; icon: IconName }[] = [
  { id: "volume", get label() { return tr("Volume"); }, icon: "volume" },
  { id: "lock", get label() { return tr("Bloquear"); }, icon: "lock" },
  { id: "screen", get label() { return tr("Ver tela"); }, icon: "monitor" },
  { id: "screenshot", get label() { return tr("Captura"); }, icon: "camera" },
  { id: "terminal", get label() { return tr("Terminal"); }, icon: "terminal" },
  { id: "apps", get label() { return tr("Programas"); }, icon: "apps" },
];

const POWER: { id: ToolId; label: string; icon: IconName }[] = [
  { id: "suspend", get label() { return tr("Suspender"); }, icon: "moon" },
  { id: "shutdown", get label() { return tr("Desligar"); }, icon: "power" },
  { id: "schedule", get label() { return tr("Agendar desligamento"); }, icon: "clock" },
  { id: "wake", get label() { return tr("Ligar computador"); }, icon: "plug" },
];

const SHUTDOWN_DELAY = 60;

const TILE =
  "flex h-full items-center gap-2 rounded-xl border border-border bg-surface text-sm font-medium transition-colors hover:border-accent disabled:opacity-60";

type Notice = { text: string; ok: boolean } | null;

/** Ferramentas e energia, direto na tela inicial. */
export function ToolsPanel({ onApps }: { onApps: () => void }) {
  const [volumeOpen, setVolumeOpen] = useState(false);
  const [confirm, setConfirm] = useState<ConfirmId | null>(null);
  const [screenOpen, setScreenOpen] = useState(false);
  const [terminalOpen, setTerminalOpen] = useState(false);
  const [busy, setBusy] = useState<ToolId | null>(null);
  const [notice, setNotice] = useState<Notice>(null);
  const [shot, setShot] = useState<Screenshot | null>(null);
  const [access, setAccess] = useState<{ tool: PairedTool; status: AccessStatus } | null>(null);
  const [wakeOpen, setWakeOpen] = useState(false);
  const [wakeInfoOpen, setWakeInfoOpen] = useState(false);
  const [scheduleOpen, setScheduleOpen] = useState(false);
  const [schedule, setSchedule] = useState<ShutdownSchedule>({ at: null, warning: false });
  const [shutdownAt, setShutdownAt] = useState<number | null>(null);
  // Só é usado depois de agendar o desligamento (setNow com a hora real).
  const [now, setNow] = useState(0);

  // Contagem regressiva do desligamento agendado.
  useEffect(() => {
    if (shutdownAt === null) return;
    const t = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(t);
  }, [shutdownAt]);
  const secondsLeft = shutdownAt === null ? 0 : Math.max(0, Math.ceil((shutdownAt - now) / 1000));

  // Desligamento agendado (pode ter sido marcado por outro aparelho).
  useEffect(() => {
    let alive = true;
    getShutdownSchedule()
      .then((s) => alive && setSchedule(s))
      .catch(() => {});
    return () => {
      alive = false;
    };
  }, []);

  async function run(id: ToolId, action: () => Promise<void>, success: string) {
    setBusy(id);
    setNotice(null);
    try {
      await action();
      setNotice({ text: success, ok: true });
    } catch (e) {
      setNotice({ text: apiMessage(e, tr("Não foi possível executar no PC.")), ok: false });
    } finally {
      setBusy(null);
    }
  }

  function onTool(id: ToolId) {
    if (id === "volume") return setVolumeOpen(true);
    // O próprio pop-up do terminal pede a permissão (senha gerada no PC).
    if (id === "terminal") return setTerminalOpen(true);
    if (id === "wake") return setWakeOpen(true);
    // Risco baixo: executa direto.
    if (id === "lock") return void run("lock", lockPc, tr("PC bloqueado."));
    // Risco médio/alto: pop-up de confirmação antes.
    if (id === "suspend") return setConfirm(id);
    void openPaired(id);
  }

  /** Ver tela, Captura e desligamento: só em aparelho pareado com o código do PC. */
  async function openPaired(id: PairedTool) {
    setBusy(id);
    setNotice(null);
    try {
      const status = await getAccess();
      if (status.grantedUntil) proceed(id);
      else setAccess({ tool: id, status });
    } catch (e) {
      setNotice({ text: apiMessage(e, tr("Não foi possível falar com o PC.")), ok: false });
    } finally {
      setBusy(null);
    }
  }

  function proceed(id: PairedTool) {
    if (id === "schedule") setScheduleOpen(true);
    else setConfirm(id);
  }

  async function onConfirm() {
    const id = confirm;
    setConfirm(null);
    if (id === "screen") {
      setScreenOpen(true);
    } else if (id === "suspend") {
      await run("suspend", suspendPc, tr("PC suspenso. O acesso remoto foi encerrado."));
    } else if (id === "shutdown") {
      await run(
        "shutdown",
        async () => {
          await shutdownPc();
          setNow(Date.now());
          setShutdownAt(Date.now() + SHUTDOWN_DELAY * 1000);
        },
        tr("Desligamento agendado para daqui a {0} segundos.", SHUTDOWN_DELAY),
      );
    } else if (id === "screenshot") {
      setBusy("screenshot");
      setNotice(null);
      try {
        setShot(await takeScreenshot());
      } catch (e) {
        setNotice({ text: apiMessage(e, tr("Não foi possível capturar a tela.")), ok: false });
      } finally {
        setBusy(null);
      }
    }
  }

  async function onCancelShutdown() {
    await run("shutdown", cancelShutdown, tr("Desligamento cancelado."));
    setShutdownAt(null);
  }

  return (
    <>
      <div className="space-y-6">
        {(notice || (shutdownAt !== null && secondsLeft > 0)) && (
          <div className="space-y-2">
            {notice && <Message tone={notice.ok ? "ok" : "error"}>{notice.text}</Message>}
            {shutdownAt !== null && secondsLeft > 0 && (
              <div className="flex items-center justify-between gap-3 rounded-xl border border-critical/50 bg-critical/10 py-1.5 pr-1.5 pl-3 text-sm">
                <span className="flex items-center gap-2.5">
                  <Icon name="power" className="size-4 text-critical" />
                  <span>
                    {tr("Desligando em ")}<b className="tabular-nums">{secondsLeft}s</b>
                  </span>
                </span>
                <Button variant="outline" onClick={onCancelShutdown}>
                  {tr("Cancelar")}
                </Button>
              </div>
            )}
          </div>
        )}

        <section className="space-y-2" aria-label={tr("Ferramentas")}>
          <Heading icon="tools">{tr("Ferramentas")}</Heading>
          <ul className="grid grid-cols-3 gap-2">
            {TOOLS.map((t) => (
              <li key={t.id}>
                <button
                  type="button"
                  onClick={() => (t.id === "apps" ? onApps() : onTool(t.id))}
                  disabled={busy !== null}
                  className={cn(TILE, "min-h-22 w-full flex-col justify-center")}
                >
                  {busy === t.id ? <Spinner className="size-6 text-accent" /> : <Icon name={t.icon} className="size-6 text-accent" />}
                  {t.label}
                </button>
              </li>
            ))}
          </ul>
        </section>

        <section className="space-y-2" aria-label={tr("Energia")}>
          <Heading icon="power">{tr("Energia")}</Heading>
          {schedule.at && (
            <Message tone="info">
              {tr("Desligamento agendado: ")}<b>{formatSchedule(schedule.at)}</b>
            </Message>
          )}
          <ul className="grid grid-cols-2 gap-2">
            {POWER.map((t) => (
              <li key={t.id} className="relative">
                <button
                  type="button"
                  onClick={() => onTool(t.id)}
                  disabled={busy !== null}
                  className={cn(TILE, "min-h-14 w-full px-3 text-left", t.id === "wake" && "pr-11")}
                >
                  {busy === t.id ? <Spinner className="size-5 text-accent" /> : <Icon name={t.icon} className="size-5 shrink-0 text-accent" />}
                  <span className="leading-tight">{t.label}</span>
                </button>
                {t.id === "wake" && (
                  <button
                    type="button"
                    onClick={() => setWakeInfoOpen(true)}
                    aria-label={tr("Como funciona o Ligar computador")}
                    className="absolute inset-y-0 right-0 grid w-11 place-items-center rounded-xl text-muted hover:text-accent"
                  >
                    <Icon name="info" className="size-5" />
                  </button>
                )}
              </li>
            ))}
          </ul>
        </section>
      </div>

      <VolumeSheet open={volumeOpen} onClose={() => setVolumeOpen(false)} />

      <RemoteScreenSheet open={screenOpen} onClose={() => setScreenOpen(false)} />

      <WakeSheet open={wakeOpen} onClose={() => setWakeOpen(false)} onInfo={() => setWakeInfoOpen(true)} />

      <WakeInfoSheet open={wakeInfoOpen} onClose={() => setWakeInfoOpen(false)} />

      <TerminalSheet open={terminalOpen} onClose={() => setTerminalOpen(false)} />

      <AccessSheet
        status={access?.status ?? null}
        onClose={() => setAccess(null)}
        onGranted={(status) => {
          const tool = access?.tool;
          setAccess(null);
          setNotice({ text: tr("Aparelho pareado com o PC por {0} horas.", status.hours), ok: true });
          if (tool) proceed(tool);
        }}
      />

      <ScheduleSheet open={scheduleOpen} current={schedule} onClose={() => setScheduleOpen(false)} onChange={setSchedule} />

      <ConfirmSheet
        open={confirm === "screen"}
        title={tr("Ver a tela do PC?")}
        confirmLabel={tr("Sim, ver a tela")}
        onCancel={() => setConfirm(null)}
        onConfirm={onConfirm}
        message={
          <>
            {tr("Você vai ")}<span className="font-medium">{tr("apenas visualizar")}</span>{tr(" a tela remotamente: não dá para clicar nem digitar no PC. Enquanto você estiver vendo, o PC mostra um aviso na tela. Pelo chat você conversa com quem está no PC (abre uma janela de chat nele) e com outros aparelhos que estiverem vendo.")}
          </>
        }
      />
      <ConfirmSheet
        open={confirm === "screenshot"}
        title={tr("Capturar a tela?")}
        confirmLabel={tr("Sim, capturar")}
        onCancel={() => setConfirm(null)}
        onConfirm={onConfirm}
        message={tr("A tela atual do PC será capturada e enviada para este aparelho. Ela não é enviada para a IA.")}
      />
      <ConfirmSheet
        open={confirm === "suspend"}
        title={tr("Deseja realmente suspender?")}
        danger
        confirmLabel={tr("Sim, suspender")}
        onCancel={() => setConfirm(null)}
        onConfirm={onConfirm}
        message={
          <>
            {tr("O PC será colocado em suspensão. ")}
            <span className="font-medium text-critical">{tr("O acesso remoto será encerrado")}</span>{tr(" até alguém acordar o PC.")}
          </>
        }
      />
      <ConfirmSheet
        open={confirm === "shutdown"}
        title={tr("Deseja realmente desligar?")}
        danger
        confirmLabel={tr("Sim, desligar")}
        onCancel={() => setConfirm(null)}
        onConfirm={onConfirm}
        message={
          <>
            {tr("O PC será desligado em {0} segundos (dá para cancelar nesse tempo). ", SHUTDOWN_DELAY)}
            <span className="font-medium text-critical">{tr("O acesso remoto será encerrado")}</span>{tr(" e o PC só volta quando alguém ligá-lo.")}
          </>
        }
      />

      <Sheet open={shot !== null} onClose={() => setShot(null)} title={tr("Captura de tela")} icon="camera">
        {shot && (
          <div className="space-y-2 pb-2">
            {shot.url ? (
              // eslint-disable-next-line @next/next/no-img-element -- imagem gerada pelo PC, servida pela API
              <img src={shot.url} alt={tr("Captura da tela do PC")} className="w-full rounded-xl border border-border" />
            ) : (
              <div className="grid aspect-video place-items-center rounded-xl border border-dashed border-border bg-surface-2 text-sm text-muted">
                {tr("Captura simulada (modo demonstração)")}
              </div>
            )}
            <div className="flex items-center justify-between gap-3">
              <p className="text-xs text-muted">{new Date(shot.takenAt).toLocaleString(locale())}</p>
              {shot.url && (
                <a
                  href={shot.url}
                  download={screenshotFileName(shot.takenAt)}
                  className="flex items-center gap-1.5 min-h-11 rounded-xl bg-accent px-4 text-sm font-semibold text-white hover:bg-accent-strong"
                >
                  <Icon name="download" className="size-4" />{tr(" Baixar")}
                </a>
              )}
            </div>
            <p className="text-xs text-muted">{tr("A captura fica disponível por 10 minutos.")}</p>
          </div>
        )}
      </Sheet>
    </>
  );
}

/** Mensagem da API em português; falha de rede (TypeError) usa o texto padrão. */
function apiMessage(e: unknown, fallback: string): string {
  return e instanceof Error && !(e instanceof TypeError) ? e.message : fallback;
}

/** paradgma-captura-2026-12-19-14-30-05.png */
function screenshotFileName(takenAt: string): string {
  const d = new Date(takenAt);
  const p = (n: number) => String(n).padStart(2, "0");
  return `paradgma-captura-${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}-${p(d.getHours())}-${p(d.getMinutes())}-${p(d.getSeconds())}.png`;
}
