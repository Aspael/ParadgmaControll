"use client";

import { useEffect, useState, type FormEvent, type ReactNode } from "react";
import type { ConnectionInfo } from "@/lib/desktop";
import { Icon, type IconName } from "@/components/ui/Icon";
import { Button, cn, Message, Spinner } from "@/components/ui/primitives";
import type { PanelContext } from "./DesktopPanel";
import { Card, CopyButton } from "./sections";
import { tr } from "@/lib/i18n";

const FIELD =
  "mt-1 min-h-11 w-full rounded-xl border border-border bg-surface px-3 text-sm outline-none placeholder:text-muted focus:border-accent";

type Mode = "tailscale" | "vps";

/** Como o celular chega ao PC (Tailscale ou VPS própria) e os avisos do ntfy. */
export function ConnectionCards({ ctx }: { ctx: PanelContext }) {
  const { api, run } = ctx;
  const [info, setInfo] = useState<ConnectionInfo | null>(null);
  const [failed, setFailed] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    api
      .connection()
      .then((c) => alive && setInfo(c))
      .catch((err) => alive && setFailed(err instanceof Error ? err.message : tr("Não foi possível ler a conexão.")));
    return () => {
      alive = false;
    };
  }, [api]);

  /** Grava, relê e avisa se precisa reiniciar. */
  const save = async (action: () => Promise<{ restartNeeded: boolean }>, message: string) => {
    const result = await run(action, message);
    if (!result) return false;
    if (result.restartNeeded) ctx.setRestartNeeded(true);
    setInfo(await api.connection());
    void ctx.refreshTailscale();
    return true;
  };

  if (failed) return <Message tone="error" className="mt-4">{failed}</Message>;
  if (!info) return <Spinner className="mt-6 size-5" />;
  return (
    <div className="mt-4 space-y-4">
      <ConnectionCard key={`${info.mode}-${info.vpsUrl}`} ctx={ctx} info={info} save={save} />
      <NtfyCard key={`${info.ntfyUrl}-${info.ntfyToken}`} ctx={ctx} info={info} save={save} />
    </div>
  );
}

type CardProps = {
  ctx: PanelContext;
  info: ConnectionInfo;
  save: (action: () => Promise<{ restartNeeded: boolean }>, message: string) => Promise<boolean>;
};

function ConnectionCard({ ctx, info, save }: CardProps) {
  const { api, status } = ctx;
  const current: Mode | null = info.mode === "tailscale" || info.mode === "vps" ? info.mode : null;
  const [mode, setMode] = useState<Mode | null>(current);
  const [url, setUrl] = useState(info.vpsUrl);
  const [ip, setIp] = useState(info.vpnIp);
  const [gateway, setGateway] = useState(info.vpnGateway);
  const [busy, setBusy] = useState(false);
  const guide = `https://github.com/Aspael/ParadgmaControll/blob/v${status.version}/docs/pt/vps.md`;
  const changed = mode !== current || (mode === "vps" && (url !== info.vpsUrl || ip !== info.vpnIp || gateway !== info.vpnGateway));

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (!mode) return;
    setBusy(true);
    await save(() => api.set_connection(mode, url, ip, gateway), tr("Conexão salva."));
    setBusy(false);
  };

  return (
    <Card
      title={tr("Conexão")}
      icon="plug"
      info={
        <>
          <p>{tr("É o caminho do celular até este PC. Nos dois casos, nenhuma porta é aberta no roteador.")}</p>
          <p>
            <b className="text-text">Tailscale:</b>{tr(" pronto em alguns minutos, com uma conta gratuita no PC e no celular.")}
          </p>
          <p>
            <b className="text-text">{tr("VPS própria:")}</b>{tr(" usa um servidor e um domínio seus, com WireGuard e Caddy. A montagem é mais longa e está no guia.")}
          </p>
          <p>{tr("Os aparelhos pareados precisam parear de novo quando o endereço muda.")}</p>
        </>
      }
    >
      <form onSubmit={submit}>
        {!current && (
          <p className="mb-3 text-sm text-muted">
            {tr("O modo atual é \"{0}\", escolhido no config.toml. Você pode trocar por um destes:", info.mode)}
          </p>
        )}
        <div role="radiogroup" aria-label={tr("Conexão")} className="grid gap-3 sm:grid-cols-2">
          <Option icon="globe" title="Tailscale" selected={mode === "tailscale"} onClick={() => setMode("tailscale")}>
            {tr("Recomendado. O mais simples.")}
          </Option>
          <Option icon="server" title={tr("VPS própria")} selected={mode === "vps"} onClick={() => setMode("vps")}>
            {tr("Um servidor seu, com WireGuard.")}
          </Option>
        </div>

        {mode === "vps" && (
          <div className="mt-4 space-y-4">
            <label className="block text-sm font-medium">
              {tr("Endereço da VPS")}
              <input
                required
                value={url}
                onChange={(e) => setUrl(e.target.value)}
                placeholder={tr("https://paradgma.exemplo.com")}
                spellCheck={false}
                className={FIELD}
              />
            </label>
            <details>
              <summary className="cursor-pointer text-sm font-semibold text-accent">{tr("Endereços da VPN e firewall")}</summary>
              <div className="mt-3 grid gap-3 sm:grid-cols-2">
                <label className="block text-sm font-medium">
                  {tr("IP deste PC na VPN")}
                  <input required value={ip} onChange={(e) => setIp(e.target.value)} className={FIELD} />
                </label>
                <label className="block text-sm font-medium">
                  {tr("IP da VPS na VPN")}
                  <input required value={gateway} onChange={(e) => setGateway(e.target.value)} className={FIELD} />
                </label>
              </div>
              <p className="mt-3 text-sm text-muted">
                {tr("Libere a VPS no firewall, no PowerShell como administrador. O comando usa os endereços já salvos:")}
              </p>
              <pre className="mt-2 mb-2 rounded-xl bg-surface-2 p-3 font-mono text-xs break-all whitespace-pre-wrap">
                {info.firewallCommand}
              </pre>
              <CopyButton text={info.firewallCommand} ctx={ctx} label={tr("Copiar comando")} />
            </details>
          </div>
        )}

        <div className="mt-4 flex flex-wrap gap-2">
          <Button type="submit" icon="check" disabled={busy || !changed}>
            {busy ? <Spinner /> : tr("Salvar conexão")}
          </Button>
          {mode === "vps" && (
            <Button variant="outline" icon="doc" onClick={() => void api.open_url(guide)}>
              {tr("Abrir o guia da VPS")}
            </Button>
          )}
        </div>
      </form>
    </Card>
  );
}

function Option({ icon, title, selected, onClick, children }: {
  icon: IconName;
  title: string;
  selected: boolean;
  onClick: () => void;
  children: ReactNode;
}) {
  return (
    <button
      type="button"
      role="radio"
      aria-checked={selected}
      onClick={onClick}
      className={cn(
        "flex items-center gap-3 rounded-xl border p-3 text-left transition-colors",
        selected ? "border-accent ring-1 ring-accent" : "border-border hover:border-accent",
      )}
    >
      <Icon name={icon} className="size-6 shrink-0 text-accent" />
      <span className="flex-1">
        <span className="block text-sm font-semibold">{title}</span>
        <span className="block text-xs text-muted">{children}</span>
      </span>
      {selected && <Icon name="check" className="size-4 text-accent" strokeWidth={2.4} />}
    </button>
  );
}

function NtfyCard({ ctx, info, save }: CardProps) {
  const { api, run } = ctx;
  const [url, setUrl] = useState(info.ntfyUrl);
  const [token, setToken] = useState("");
  const [busy, setBusy] = useState(false);

  return (
    <Card
      title={tr("Avisos no celular")}
      icon="phone"
      info={
        <>
          <p>
            {tr("O Paradgma avisa quando um plano do modo Ant espera aprovação, termina ou para, e quando um aparelho novo é pareado.")}
          </p>
          <p>
            {tr("Os avisos passam pelo ntfy: use o que vem com a VPS ou outro servidor. Funciona também com o Tailscale. Para desligar, apague o endereço e salve.")}
          </p>
          <p>{tr("O token fica no seu usuário do Windows, nunca no config.toml, e não é mostrado de volta.")}</p>
        </>
      }
    >
      <form
        onSubmit={async (e) => {
          e.preventDefault();
          setBusy(true);
          await save(() => api.save_ntfy(url, token), url.trim() ? tr("Avisos salvos.") : tr("Avisos desligados."));
          setBusy(false);
        }}
      >
        <div className="grid gap-3 sm:grid-cols-2">
          <label className="block text-sm font-medium">
            {tr("Servidor e tópico do ntfy")}
            <input
              value={url}
              onChange={(e) => setUrl(e.target.value)}
              placeholder={tr("https://ntfy.exemplo.com/paradgma")}
              spellCheck={false}
              className={FIELD}
            />
          </label>
          <label className="block text-sm font-medium">
            Token {info.ntfyToken && <span className="text-ok">{tr("· já guardado")}</span>}
            <input
              type="password"
              autoComplete="off"
              value={token}
              onChange={(e) => setToken(e.target.value)}
              placeholder={info.ntfyToken ? tr("Cole outro para trocar") : "tk_…"}
              className={FIELD}
            />
          </label>
        </div>
        <div className="mt-4 flex flex-wrap gap-2">
          <Button type="submit" icon="check" disabled={busy || (url === info.ntfyUrl && !token)}>
            {busy ? <Spinner /> : tr("Salvar avisos")}
          </Button>
          {info.ntfyUrl && (
            <Button
              variant="outline"
              icon="send"
              disabled={busy}
              onClick={async () => {
                setBusy(true);
                await run(() => api.ntfy_test(), tr("Aviso enviado. Veja o celular."));
                setBusy(false);
              }}
            >
              {tr("Enviar aviso de teste")}
            </Button>
          )}
        </div>
      </form>
    </Card>
  );
}
