"use client";

import { useState, type ReactNode } from "react";
import {
  formatCode,
  formatCountdown,
  secondsLeft,
  timeAgo,
  type AccessCode,
  type PairingCode,
  type TailscaleInfo,
  type TerminalCode,
} from "@/lib/desktop";
import { setTheme, THEMES } from "@/lib/theme";
import { Icon, type IconName } from "@/components/ui/Icon";
import { Button, cn, Spinner } from "@/components/ui/primitives";
import { ChangelogSheet } from "@/components/settings/ChangelogSheet";
import { ConfirmSheet, Sheet } from "@/components/ui/Sheet";
import { Switch } from "@/components/ui/Switch";
import { Banner, type PanelContext } from "./DesktopPanel";

/** Botão (i): a explicação abre num pop-up em vez de ocupar a tela. */
function Info({ title, children }: { title: string; children: ReactNode }) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <button
        type="button"
        onClick={() => setOpen(true)}
        aria-label={`Sobre: ${title}`}
        className="-my-1 grid size-8 shrink-0 place-items-center rounded-xl text-muted hover:text-accent"
      >
        <Icon name="info" className="size-5" />
      </button>
      <Sheet icon="info" open={open} onClose={() => setOpen(false)} title={title}>
        <div className="space-y-3 pb-2 text-sm leading-relaxed font-normal text-muted">{children}</div>
      </Sheet>
    </>
  );
}

function Title({ title, info }: { title: string; info: ReactNode }) {
  return (
    <header className="mb-6 flex items-center gap-2">
      <h1 className="text-3xl font-bold tracking-tight">{title}</h1>
      <Info title={title}>{info}</Info>
    </header>
  );
}

export function Card({ title, icon, info, children, className }: {
  title?: string;
  icon?: IconName;
  info?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section className={cn("rounded-2xl border border-border bg-surface p-5", className)}>
      {title && (
        <header className="mb-3 flex items-center gap-2">
          {icon && <Icon name={icon} className="size-5 text-accent" />}
          <h2 className="text-base font-semibold">{title}</h2>
          {info && <Info title={title}>{info}</Info>}
        </header>
      )}
      {children}
    </section>
  );
}

export function CopyButton({ text, ctx, label = "Copiar" }: { text: string; ctx: PanelContext; label?: string }) {
  return (
    <Button
      variant="outline"
      icon="copy"
      className="min-h-9 px-3"
      onClick={async () => {
        try {
          await navigator.clipboard.writeText(text);
          ctx.notify("Copiado.");
        } catch {
          ctx.notify("Não foi possível copiar.", "error");
        }
      }}
    >
      {label}
    </Button>
  );
}

/** Pela tailnet ou pela VPS, o endereço só vale depois de testado. */
const isReachable = (info: TailscaleInfo | null) =>
  !!info?.phoneUrl && (info.ready || (info.mode !== "tailscale" && info.mode !== "vps"));

// ------------------------------------------------------------------ Início
export function HomeSection({ ctx }: { ctx: PanelContext }) {
  const { api, status, access, requests, update, run, devices, tailscale } = ctx;
  const online = status.server.state === "running" || status.server.state === "external";
  const reachable = isReachable(tailscale);
  const ready = online && (reachable || !tailscale) && devices.length > 0;
  return (
    <>
      {update && (
        <Notice action="Baixar" onClick={() => void run(() => api.open_url(update.url))}>
          <b>Versão {update.version} disponível.</b> Instale por cima: seus aparelhos e configurações continuam salvos.
        </Notice>
      )}
      {status.server.state === "stopped" && (
        <Notice action="Abrir Servidor" onClick={() => ctx.go("server")}>
          O servidor está parado: o celular não consegue se conectar.
        </Notice>
      )}
      {access.requests.length > 0 && (
        <Notice action="Ver pedido" onClick={() => ctx.go("devices")}>
          <b>{access.requests[0].deviceName}</b> pediu para ser liberado.
        </Notice>
      )}
      {requests.length > 0 && (
        <Notice action="Ver pedido" onClick={() => ctx.go("terminal")}>
          <b>{requests[0].deviceName}</b> pediu acesso ao terminal remoto.
        </Notice>
      )}
      <header className="mb-6">
        <h1 className="text-3xl font-bold tracking-tight">{ready ? "Pronto para o celular" : "O celular ainda não alcança este PC"}</h1>
        <p className="mt-1 text-sm text-muted">
          {ready ? "Os aparelhos pareados já podem controlar este PC." : "Resolva os itens marcados abaixo."}
        </p>
      </header>
      <ul className="divide-y divide-border rounded-2xl border border-border bg-surface">
        <StatusRow
          icon="server"
          label="Servidor"
          value={SERVER_STATE[status.server.state]}
          ok={online}
          action="Abrir"
          onClick={() => ctx.go("server")}
        />
        <StatusRow
          icon="globe"
          label="Endereço do celular"
          value={!tailscale ? "Verificando" : reachable ? tailscale.phoneUrl! : (tailscale.problems[0] ?? "Ainda não publicado")}
          ok={tailscale ? reachable : null}
          action="Abrir"
          onClick={() => ctx.go("server")}
        />
        <StatusRow
          icon="phone"
          label="Aparelhos pareados"
          value={devices.length === 0 ? "Nenhum" : devices.map((d) => d.name).join(", ")}
          ok={devices.length > 0}
          action={devices.length === 0 ? "Conectar" : "Gerenciar"}
          onClick={() => ctx.go(devices.length === 0 ? "pair" : "devices")}
        />
        <StatusRow
          icon="sparkle"
          label="Inteligência artificial"
          value={status.ai.provider ? (status.ai.keyConfigured ? "Configurada" : "Falta a chave da API") : "Nenhum provedor escolhido (opcional)"}
          ok={status.ai.provider ? status.ai.keyConfigured : null}
          action="Configurar"
          onClick={() => ctx.go("settings")}
        />
        <StatusRow
          icon="terminal"
          label="Terminal remoto"
          value={status.terminal.enabled ? "Ligado, com senha gerada aqui" : "Desligado"}
          ok={null}
          action="Abrir"
          onClick={() => ctx.go("terminal")}
        />
      </ul>
      <div className="mt-5">
        <Button icon="phone" onClick={() => ctx.go("pair")}>
          Conectar celular
        </Button>
      </div>
    </>
  );
}

const SERVER_STATE = {
  running: "Rodando",
  starting: "Iniciando",
  external: "Rodando, iniciado fora do painel",
  stopped: "Parado",
} as const;

/** ok: true = certo, false = precisa de atenção, null = só informa. */
function StatusRow({ icon, label, value, ok, action, onClick }: {
  icon: IconName;
  label: string;
  value: string;
  ok: boolean | null;
  action: string;
  onClick: () => void;
}) {
  return (
    <li className="flex items-center gap-4 px-5 py-3.5">
      <Icon name={icon} className="size-5 shrink-0 text-accent" />
      <div className="min-w-0 flex-1">
        <p className="text-sm font-semibold">{label}</p>
        <p className="truncate text-sm text-muted" title={value}>
          {value}
        </p>
      </div>
      {ok !== null && (
        <Icon
          name={ok ? "check" : "alert"}
          label={ok ? "Tudo certo" : "Precisa de atenção"}
          className={cn("size-5 shrink-0", ok ? "text-ok" : "text-warning")}
        />
      )}
      <Button variant="outline" className="min-h-9 w-28 px-3" onClick={onClick}>
        {action}
      </Button>
    </li>
  );
}

function Notice({ children, action, onClick }: { children: ReactNode; action: string; onClick: () => void }) {
  return (
    <Banner tone="warning">
      <div className="flex items-center justify-between gap-4">
        <p>{children}</p>
        <Button className="min-h-9 shrink-0 px-3" onClick={onClick}>
          {action}
        </Button>
      </div>
    </Banner>
  );
}

// ---------------------------------------------------------------- Servidor
export function ServerSection({ ctx }: { ctx: PanelContext }) {
  const { api, status, tailscale, run } = ctx;
  const state = status.server.state;
  const [busy, setBusy] = useState(false);
  const act = async (fn: () => Promise<unknown>, msg: string) => {
    setBusy(true);
    await run(fn, msg);
    setBusy(false);
  };

  return (
    <>
      <Title
        title="Servidor"
        info={
          <>
            <p>O servidor é o que o celular usa para controlar este PC. Ele precisa estar rodando.</p>
            {status.mode === "vps" ? (
              <p>O endereço do celular só funciona nos aparelhos com o WireGuard da sua VPS ligado.</p>
            ) : (
              <p>O endereço do celular só funciona nos aparelhos com o Tailscale ligado na mesma conta deste PC.</p>
            )}
          </>
        }
      />
      <div className="grid gap-4 md:grid-cols-2">
        <Card title="Estado" icon="server">
          <p className="text-sm text-muted">
            {state === "running" && "Rodando e pronto para o celular."}
            {state === "starting" && "Iniciando…"}
            {state === "external" && "Rodando, iniciado fora do painel (ex.: paradgma start num terminal)."}
            {state === "stopped" && "Parado: o celular não consegue se conectar."}
          </p>
          {status.server.port && <p className="mt-1 font-mono text-xs text-muted">127.0.0.1:{status.server.port}</p>}
          <div className="mt-4 flex flex-wrap gap-2">
            {state === "stopped" ? (
              <Button icon="play" disabled={busy} onClick={() => act(() => api.server_start(), "Iniciando o servidor…")}>
                Iniciar
              </Button>
            ) : (
              state !== "external" && (
                <>
                  <Button icon="refresh" variant="outline" disabled={busy} onClick={() => act(() => api.server_restart(), "Reiniciando…")}>
                    Reiniciar
                  </Button>
                  <Button icon="stop" variant="ghost" disabled={busy} onClick={() => act(() => api.server_stop(), "Servidor parado.")}>
                    Parar
                  </Button>
                </>
              )
            )}
          </div>
        </Card>

        <Card title="Endereço do celular" icon="globe">
          {!tailscale ? (
            <Spinner />
          ) : tailscale.phoneUrl && isReachable(tailscale) ? (
            <>
              <p className="font-mono text-sm break-all">{tailscale.phoneUrl}</p>
              <div className="mt-4 flex gap-2">
                <CopyButton text={tailscale.phoneUrl} ctx={ctx} />
                <Button className="min-h-9 px-3" onClick={() => ctx.go("pair")}>
                  Conectar um celular
                </Button>
              </div>
            </>
          ) : (
            <TailscaleProblems ctx={ctx} />
          )}
        </Card>
      </div>
    </>
  );
}

function TailscaleProblems({ ctx }: { ctx: PanelContext }) {
  const { api, tailscale, run } = ctx;
  const [busy, setBusy] = useState(false);
  if (!tailscale) return null;
  const canPublish = tailscale.installed && tailscale.running && !tailscale.serving;
  return (
    <div className="space-y-3 text-sm">
      <ul className="list-disc space-y-1 pl-4 text-muted">
        {tailscale.problems.map((p) => (
          <li key={p} className="break-words">{p}</li>
        ))}
      </ul>
      <div className="flex flex-wrap gap-2">
        {canPublish && (
          <Button
            disabled={busy}
            className="min-h-9 px-3"
            onClick={async () => {
              setBusy(true);
              await run(() => api.tailscale_up(), "Publicado na tailnet.");
              await ctx.refreshTailscale();
              setBusy(false);
            }}
          >
            {busy ? <Spinner /> : "Publicar na tailnet"}
          </Button>
        )}
        {tailscale.installed === false && (
          <Button className="min-h-9 px-3" onClick={() => void api.open_url("https://tailscale.com/download")}>
            Baixar o Tailscale
          </Button>
        )}
        <Button variant="outline" className="min-h-9 px-3" onClick={() => void ctx.refreshTailscale()}>
          Verificar de novo
        </Button>
      </div>
    </div>
  );
}

// ---------------------------------------------------------- Conectar celular
export function PairSection({ ctx }: { ctx: PanelContext }) {
  const { api, run, now, status } = ctx;
  const [pairing, setPairing] = useState<PairingCode | null>(null);
  const [busy, setBusy] = useState(false);
  const left = pairing ? secondsLeft(pairing.expiresAt, now) : 0;
  const expired = pairing !== null && left === 0;

  const generate = async () => {
    setBusy(true);
    const result = await run(() => api.pair());
    if (result) setPairing(result);
    setBusy(false);
  };

  return (
    <>
      <Title title="Conectar celular" info={
          <>
            <p>Pareie um celular novo em poucos segundos, como um código de verificação.</p>
            <p>
              O código vale {status.pairingMinutes} minutos e só pode ser usado uma vez. Quem tiver o código e o endereço
              consegue parear: só mostre a quem você confia.
            </p>
          </>
        } />
      <div className="grid gap-4 md:grid-cols-[1fr_auto]">
        <Card>
          {!pairing || expired ? (
            <div className="py-4">
              {expired && <p className="mb-3 text-sm text-warning">O código expirou. Gere outro.</p>}
              <ol className="mb-5 space-y-2 text-sm text-muted">
                <li>1. No celular, ligue o {status.mode === "vps" ? "WireGuard da sua VPS" : "Tailscale (mesma conta deste PC)"}.</li>
                <li>2. Gere o código aqui e aponte a câmera para o QR Code.</li>
                <li>3. Confira o código na tela do celular e toque em Parear.</li>
              </ol>
              <Button icon="phone" disabled={busy} onClick={generate}>
                {busy ? <Spinner /> : "Gerar código de pareamento"}
              </Button>
            </div>
          ) : (
            <div>
              <p className="text-sm font-semibold">Código de pareamento</p>
              <p className="mt-2 font-mono text-5xl font-bold tracking-[0.15em] text-accent">{formatCode(pairing.code)}</p>
              <p className="mt-3 text-sm text-muted">
                Vale por mais <b className="text-text">{formatCountdown(left)}</b> e só pode ser usado uma vez.
              </p>
              {pairing.url ? (
                <div className="mt-5 rounded-xl bg-surface-2 p-3 text-sm">
                  <p className="text-muted">Sem câmera? No celular, abra:</p>
                  <p className="mt-1 font-mono break-all">{pairing.url}/pair/</p>
                  <div className="mt-2 flex gap-2">
                    <CopyButton text={`${pairing.url}/pair/`} ctx={ctx} label="Copiar endereço" />
                    <CopyButton text={pairing.code} ctx={ctx} label="Copiar código" />
                  </div>
                </div>
              ) : (
                <p className="mt-5 text-sm text-warning">
                  O endereço do celular ainda não está pronto: veja o menu Servidor.
                </p>
              )}
              <Button variant="ghost" className="mt-4 px-0" onClick={generate} disabled={busy}>
                Gerar outro código
              </Button>
            </div>
          )}
        </Card>
        {pairing?.qr && !expired && (
          <Card className="flex flex-col items-center justify-center">
            <div className="size-56 overflow-hidden rounded-xl bg-white [&>svg]:size-full" dangerouslySetInnerHTML={{ __html: pairing.qr }} />
            <p className="mt-3 text-xs text-muted">Aponte a câmera do celular</p>
          </Card>
        )}
      </div>
    </>
  );
}

// ---------------------------------------------------------------- Aparelhos
export function DevicesSection({ ctx }: { ctx: PanelContext }) {
  const { api, devices, access, run, now } = ctx;
  const [granted, setGranted] = useState<AccessCode | null>(null);
  const left = granted ? secondsLeft(granted.expiresAt, now) : 0;
  const grantOf = (id: string) => access.grants.find((g) => g.deviceId === id);
  const [confirm, setConfirm] = useState<{ id: string; name: string } | null>(null);
  const [primary, setPrimary] = useState<{ id: string; name: string } | null>(null);
  const [busy, setBusy] = useState(false);

  return (
    <>
      <Title title="Aparelhos" info={
          <>
            <p>Celulares que podem controlar este PC. Remova o que você não reconhece.</p>
            <p>
              <b className="text-text">Celular principal:</b> depois de pareado, ele não pede mais código para ver a tela,
              capturar, desligar e conversar com a IA. Só um aparelho pode ser o principal.
            </p>
            <p>O terminal remoto continua pedindo a senha gerada aqui, mesmo no celular principal.</p>
          </>
        } />

      {granted && left > 0 && (
        <Card className="mb-4 border-accent/40">
          <p className="text-sm font-semibold">Código para {granted.deviceName}</p>
          <p className="mt-2 font-mono text-5xl font-bold tracking-[0.15em] text-accent">{formatCode(granted.code)}</p>
          <p className="mt-3 text-sm text-muted">
            Digite no celular em até <b className="text-text">{formatCountdown(left)}</b>. Libera ver tela, captura,
            desligamento e o chat com a IA (que pode editar arquivos) por {granted.hours} horas.
          </p>
        </Card>
      )}

      {access.requests.length > 0 && (
        <Card title="Pedidos de liberação" icon="shield" className="mb-4">
          <ul className="divide-y divide-border">
            {access.requests.map((r) => (
              <li key={r.deviceId} className="flex items-center gap-4 py-3">
                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-medium">{r.deviceName}</p>
                  <p className="text-xs text-muted">Pediu {timeAgo(r.requestedAt, now)}</p>
                </div>
                <Button
                  className="min-h-9 px-3"
                  onClick={async () => {
                    const code = await run(() => api.access_authorize(r.deviceId));
                    if (code) setGranted(code);
                  }}
                >
                  Gerar código
                </Button>
              </li>
            ))}
          </ul>
          <p className="mt-4 text-xs text-muted">Só gere o código se foi você quem pediu no celular.</p>
        </Card>
      )}

      <Card>
        {devices.length === 0 ? (
          <div className="py-6 text-center">
            <p className="text-sm text-muted">Nenhum aparelho pareado ainda.</p>
            <Button className="mt-4" onClick={() => ctx.go("pair")}>
              Conectar um celular
            </Button>
          </div>
        ) : (
          <ul className="divide-y divide-border">
            {devices.map((d) => (
              <li key={d.id} className="flex items-center gap-4 py-3">
                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-medium">{d.name}</p>
                  <p className="text-xs text-muted">
                    Visto {timeAgo(d.lastSeenAt, now)} · ID {d.id}
                  </p>
                  {access.primary === d.id && <p className="text-xs text-ok">Celular principal: não pede código</p>}
                  {access.primary !== d.id && grantOf(d.id) && (
                    <p className="text-xs text-ok">
                      Tela, captura, desligamento e chat liberados até{" "}
                      {new Date(grantOf(d.id)!.expiresAt).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" })}
                    </p>
                  )}
                </div>
                <div className="flex items-center gap-2 text-xs font-medium">
                  Principal
                  <Switch
                    checked={access.primary === d.id}
                    onChange={(on) =>
                      on ? setPrimary(d) : void run(() => api.set_primary(d.id, false), "O aparelho volta a pedir código.")
                    }
                    label={`Celular principal: ${d.name}`}
                  />
                </div>
                {access.primary !== d.id && grantOf(d.id) && (
                  <Button
                    variant="outline"
                    className="min-h-9 px-3"
                    onClick={() => run(() => api.access_revoke(d.id), "Liberação retirada.")}
                  >
                    Tirar liberação
                  </Button>
                )}
                <Button variant="outline" className="min-h-9 px-3" onClick={() => setConfirm(d)}>
                  Remover
                </Button>
              </li>
            ))}
          </ul>
        )}
      </Card>
      <ConfirmSheet
        open={primary !== null}
        title="Tornar celular principal?"
        message={
          <>
            <b className="text-text">{primary?.name}</b> vai ver a tela, capturar, desligar e conversar com a IA (que pode
            editar arquivos) sem pedir código, até você desativar aqui. Quem estiver com esse celular desbloqueado também.
          </>
        }
        confirmLabel="Ativar"
        cancelLabel="Cancelar"
        busy={busy}
        onCancel={() => setPrimary(null)}
        onConfirm={async () => {
          if (!primary) return;
          setBusy(true);
          await run(() => api.set_primary(primary.id, true), "Celular principal ativado.");
          setGranted(null);
          setBusy(false);
          setPrimary(null);
        }}
      />
      <ConfirmSheet
        open={confirm !== null}
        title="Remover aparelho?"
        message={
          <>
            <b className="text-text">{confirm?.name}</b> perde o acesso na hora e precisará parear de novo.
          </>
        }
        confirmLabel="Remover"
        cancelLabel="Cancelar"
        danger
        busy={busy}
        onCancel={() => setConfirm(null)}
        onConfirm={async () => {
          if (!confirm) return;
          setBusy(true);
          await run(() => api.revoke(confirm.id), "Aparelho removido.");
          setBusy(false);
          setConfirm(null);
        }}
      />
    </>
  );
}

// ---------------------------------------------------------- Terminal remoto
export function TerminalSection({ ctx }: { ctx: PanelContext }) {
  const { api, status, requests, run, now } = ctx;
  const [granted, setGranted] = useState<TerminalCode | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);
  const left = granted ? secondsLeft(granted.expiresAt, now) : 0;

  const toggle = async (on: boolean) => {
    const result = await run(() => api.set_option("terminal.enabled", on), on ? "Terminal remoto ligado." : "Terminal remoto desligado.");
    if (result?.restartNeeded) ctx.setRestartNeeded(true);
  };

  return (
    <>
      <Title title="Terminal remoto" info={
          <>
            <p>Abre o {status.terminal.shell} deste PC no celular, liberado por uma senha gerada aqui.</p>
            <p>Quem tiver a senha controla o PC pelo terminal. Deixe desligado se não usa.</p>
          </>
        } />
      <Card className="mb-4">
        <div className="flex items-center justify-between gap-4">
          <p className="text-sm font-medium">Permitir terminal remoto</p>
          <Switch checked={status.terminal.enabled} onChange={toggle} label="Permitir terminal remoto" />
        </div>
      </Card>

      {granted && left > 0 && (
        <Card className="mb-4 border-accent/40">
          <p className="text-sm font-semibold">Senha para {granted.deviceName}</p>
          <p className="mt-2 font-mono text-5xl font-bold tracking-[0.15em] text-accent">{formatCode(granted.code)}</p>
          <p className="mt-3 text-sm text-muted">
            Digite no celular. Vale por mais <b className="text-text">{formatCountdown(left)}</b>, uma vez e só nesse aparelho.
          </p>
        </Card>
      )}

      <Card title="Pedidos de acesso" icon="shield">
        {!status.terminal.enabled ? (
          <p className="text-sm text-muted">Ligue o terminal remoto acima para receber pedidos.</p>
        ) : requests.length === 0 ? (
          <p className="text-sm text-muted">
            Nenhum pedido. No celular, na tela Início: Ferramentas › Terminal › Pedir acesso. O pedido aparece aqui e na bandeja.
          </p>
        ) : (
          <ul className="divide-y divide-border">
            {requests.map((r) => (
              <li key={r.deviceId} className="flex items-center gap-4 py-3">
                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-medium">{r.deviceName}</p>
                  <p className="text-xs text-muted">Pediu {timeAgo(r.requestedAt, now)}</p>
                </div>
                <Button
                  className="min-h-9 px-3"
                  disabled={busyId !== null}
                  onClick={async () => {
                    setBusyId(r.deviceId);
                    const code = await run(() => api.terminal_authorize(r.deviceId));
                    if (code) setGranted(code);
                    setBusyId(null);
                  }}
                >
                  {busyId === r.deviceId ? <Spinner /> : "Gerar senha"}
                </Button>
              </li>
            ))}
          </ul>
        )}
        <p className="mt-4 text-xs text-muted">Só gere a senha se foi você quem pediu no celular.</p>
      </Card>

      <div className="mt-4">
        <Button icon="x" variant="outline" onClick={() => run(() => api.terminal_close_all(), "Terminais remotos encerrados.")}>
          Encerrar todos os terminais abertos
        </Button>
      </div>
    </>
  );
}

// ------------------------------------------------------------- Configuração
export function SettingsSection({ ctx }: { ctx: PanelContext }) {
  const { api, status, run } = ctx;
  const [key, setKey] = useState("");
  const [savingKey, setSavingKey] = useState(false);
  const [theme, setThemeState] = useState(status.theme);
  const [newsOpen, setNewsOpen] = useState(false);
  const provider = status.ai.provider;

  const setOption = async (name: Parameters<typeof api.set_option>[0], value: string | boolean, msg: string) => {
    const result = await run(() => api.set_option(name, value), msg);
    if (result?.restartNeeded) ctx.setRestartNeeded(true);
  };

  return (
    <>
      <Title title="Configuração" info={
          <>
            <p>As mudanças feitas aqui são gravadas no arquivo config.toml. As demais opções ficam no próprio arquivo.</p>
            <p>Se você mudar algo direto no arquivo, reinicie o servidor no menu Servidor para valer.</p>
          </>
        } />

      <div className="space-y-4">
        <Card
          title="Integrações"
          icon="plug"
          info={
            <p>
              Com a opção ligada, aparelhos pareados podem abrir o servidor do OpenCode e do Ollama neste PC. Deixe desligado
              se não usa.
              <br />
              <br />
              Com o acesso completo, o chat do celular ganha o nível &quot;Acesso completo ao PC&quot;: o Claude Code, o Codex e o
              OpenCode podem ler, alterar e apagar arquivos em qualquer pasta e rodar comandos, sem perguntar antes. Só
              aparelhos liberados com o código usam o chat.
            </p>
          }
        >
          <div className="flex items-center justify-between gap-4">
            <p className="text-sm">Iniciar servidores pelo celular</p>
            <Switch
              checked={status.agents.allowStart}
              onChange={(on: boolean) =>
                void setOption("agents.allow_start", on, on ? "O celular pode iniciar servidores." : "Início pelo celular desligado.")
              }
              label="Iniciar servidores pelo celular"
            />
          </div>
          <div className="mt-3 flex items-center justify-between gap-4">
            <p className="text-sm">Acesso completo da IA ao PC</p>
            <Switch
              checked={status.agents.allowFull}
              onChange={(on: boolean) =>
                void setOption("agents.allow_full", on, on ? "A IA do chat pode acessar o PC inteiro." : "Acesso completo desligado.")
              }
              label="Acesso completo da IA ao PC"
            />
          </div>
        </Card>

        <Card
          title="Inteligência artificial"
          icon="sparkle"
          info={
            <p>
              A chave fica numa variável de ambiente do seu usuário do Windows
              {status.ai.keyVar && <code className="font-mono"> ({status.ai.keyVar})</code>}, nunca no config.toml, e não é
              mostrada de volta.
            </p>
          }
        >
          <label className="text-sm font-medium" htmlFor="ai-provider">
            Provedor
          </label>
          <select
            id="ai-provider"
            value={provider}
            onChange={(e) => void setOption("ai.provider", e.target.value, "Provedor salvo.")}
            className="mt-1.5 min-h-11 w-full rounded-xl border border-border bg-surface px-3 text-sm outline-none focus:border-accent"
          >
            <option value="">Nenhum (sem IA)</option>
            <option value="openai">OpenAI</option>
            <option value="anthropic">Anthropic</option>
          </select>

          {provider && (
            <form
              className="mt-4"
              onSubmit={async (e) => {
                e.preventDefault();
                setSavingKey(true);
                const result = await run(() => api.save_ai_key(provider, key), "Chave salva no Windows.");
                setSavingKey(false);
                if (result) {
                  setKey("");
                  if (result.restartNeeded) ctx.setRestartNeeded(true);
                }
              }}
            >
              <label className="text-sm font-medium" htmlFor="ai-key">
                Chave da API {status.ai.keyConfigured && <span className="text-ok">· já configurada</span>}
              </label>
              <div className="mt-1 flex gap-2">
                <input
                  id="ai-key"
                  type="password"
                  autoComplete="off"
                  value={key}
                  onChange={(e) => setKey(e.target.value)}
                  placeholder={status.ai.keyConfigured ? "Cole uma nova chave para trocar" : "Cole a chave aqui"}
                  className="w-full rounded-xl border border-border bg-surface px-3 py-2 font-mono text-sm outline-none focus:border-accent"
                />
                <Button type="submit" disabled={savingKey || key.trim().length < 20}>
                  Salvar
                </Button>
              </div>
            </form>
          )}
        </Card>

        <Card title="Terminal remoto" icon="terminal">
          <div className="flex items-center justify-between gap-4">
            <p className="text-sm">Permitir terminal remoto</p>
            <Switch
              checked={status.terminal.enabled}
              onChange={(on) => void setOption("terminal.enabled", on, on ? "Terminal remoto ligado." : "Terminal remoto desligado.")}
              label="Permitir terminal remoto"
            />
          </div>
          <div className="mt-4 flex items-center justify-between gap-4">
            <p className="text-sm">Programa</p>
            <div className="flex gap-1 rounded-xl bg-surface-2 p-1">
              {(["cmd", "powershell"] as const).map((shell) => (
                <button
                  key={shell}
                  type="button"
                  onClick={() => void setOption("terminal.shell", shell, "Programa do terminal salvo.")}
                  className={cn(
                    "rounded-lg px-3 py-1.5 text-xs font-medium",
                    status.terminal.shell === shell ? "bg-accent text-white" : "text-muted hover:text-text",
                  )}
                >
                  {shell === "cmd" ? "Prompt (cmd)" : "PowerShell"}
                </button>
              ))}
            </div>
          </div>
        </Card>

        <Card title="Este PC" icon="monitor" info={
            <>
              <p>Iniciar com o Windows abre o Paradgma só na bandeja ao ligar o PC, com o servidor rodando.</p>
              <p>
                O aviso de versão nova consulta o GitHub uma vez por dia. Ele não envia dados deste PC e não instala nada
                sozinho.
              </p>
            </>
          }>
          <div className="flex items-center justify-between gap-4">
            <div>
              <p className="text-sm">Iniciar com o Windows</p>
              {!status.autostart.supported && (
                <p className="mt-0.5 text-xs text-muted">Disponível no Paradgma.exe.</p>
              )}
            </div>
            <Switch
              checked={status.autostart.enabled}
              onChange={(on) =>
                status.autostart.supported
                  ? void run(() => api.set_autostart(on), on ? "Vai iniciar com o Windows." : "Não inicia mais com o Windows.")
                  : ctx.notify("Disponível só no Paradgma.exe.", "error")
              }
              label="Iniciar com o Windows"
            />
          </div>
          <div className="mt-4 flex items-center justify-between gap-4">
            <p className="text-sm">Avisar quando houver versão nova</p>
            <Switch
              checked={status.updateCheck}
              onChange={async (on) => {
                await run(() => api.set_update_check(on), on ? "Aviso de versão nova ligado." : "Aviso de versão nova desligado.");
                await ctx.refreshUpdate();
              }}
              label="Avisar quando houver versão nova"
            />
          </div>
          <div className="mt-4">
            <p className="text-sm">Tema do painel</p>
            <div className="mt-2 flex flex-wrap gap-2">
              {THEMES.map((t) => (
                <button
                  key={t.id}
                  type="button"
                  aria-pressed={theme === t.id}
                  onClick={async () => {
                    setTheme(t.id);
                    setThemeState(t.id);
                    await run(() => api.set_theme(t.id));
                  }}
                  className={cn(
                    "flex min-h-11 items-center gap-2 rounded-xl border px-3 text-sm font-medium",
                    theme === t.id ? "border-accent text-accent ring-1 ring-accent" : "border-border text-muted hover:border-accent",
                  )}
                >
                  <span className="flex overflow-hidden rounded border border-border" aria-hidden>
                    {t.swatch.map((c) => (
                      <span key={c} className="h-5 w-2.5" style={{ background: c }} />
                    ))}
                  </span>
                  {t.name}
                </button>
              ))}
            </div>
          </div>
        </Card>

        <Card title="Arquivos" icon="folder">
          <p className="text-xs text-muted">config.toml</p>
          <p className="font-mono text-xs break-all">{status.configPath}</p>
          <div className="mt-3 flex flex-wrap gap-2">
            <Button variant="outline" className="min-h-9 px-3" onClick={() => run(() => api.open_config())}>
              Abrir config.toml
            </Button>
            <Button variant="outline" className="min-h-9 px-3" onClick={() => run(() => api.open_folder("data"))}>
              Pasta de dados
            </Button>
            <Button variant="outline" className="min-h-9 px-3" onClick={() => run(() => api.open_folder("logs"))}>
              Logs
            </Button>
          </div>
        </Card>

        <div className="flex justify-between gap-2">
          <Button icon="sparkle" variant="outline" onClick={() => setNewsOpen(true)}>
            Novidades
          </Button>
          <ChangelogSheet open={newsOpen} onClose={() => setNewsOpen(false)} />
          <Button icon="power" variant="outline" onClick={() => void api.quit()}>
            Encerrar o Paradgma
          </Button>
        </div>
      </div>
    </>
  );
}
