import type { ReactNode } from "react";
import { Sheet } from "@/components/ui/Sheet";
import { tr } from "@/lib/i18n";

/** (i) do Ligar computador: como funciona, o que fazer e qual endpoint. Guia: docs/pt/ligar-computador.md */
export function WakeInfoSheet({ open, onClose }: { open: boolean; onClose: () => void }) {
  return (
    <Sheet open={open} onClose={onClose} title={tr("Como ligar o computador")} icon="info">
      {open && <WakeInfo />}
    </Sheet>
  );
}

function WakeInfo() {
  // Aberto pela tailnet, mostra o endereço real deste PC; senão, um exemplo.
  const { hostname, origin } = window.location;
  const pc = hostname.endsWith(".ts.net") ? origin : "https://meu-pc.tailXXXX.ts.net";

  return (
    <div className="space-y-6 pb-2 text-sm leading-relaxed text-muted">
      <Section
        title={tr("Como funciona")}
        image="/wake/como-funciona.webp"
        alt={tr("O celular abre um endereço pelo Tailscale, o seu equipamento recebe o pedido e liga o PC")}
      >
        <p>
          {tr("Com o PC desligado, o Paradgma também está desligado. Quem liga o PC é um ")}<Strong>{tr("equipamento seu")}</Strong>{tr(", sempre ligado (Arduino com Wi-Fi, ESP32, Raspberry Pi). O botão ")}<Strong>{tr("Ligar agora")}</Strong>{tr(" só abre o endereço dele.")}
        </p>
      </Section>

      <Section
        title={tr("O que fazer")}
        image="/wake/o-que-fazer.webp"
        alt={tr("O equipamento liga o PC pelo cabo de rede, com Wake-on-LAN, ou acionando o botão de ligar")}
      >
        <ol className="list-decimal space-y-2 pl-5">
          <li>
            {tr("Programe o equipamento para ligar o PC ao receber o pedido: por ")}<Strong>Wake-on-LAN</Strong>{tr(" (PC no cabo de rede) ou acionando o ")}<Strong>{tr("botão de ligar")}</Strong>{tr(". A montagem é por sua conta.")}
          </li>
          <li>
            {tr("Deixe-o acessível pelo Tailscale: instalado nele ou, em placas como Arduino e ESP32, por outro aparelho da casa que divulgue a rede (")}<em>subnet router</em>).
          </li>
          <li>
            {tr("Com o PC ligado, salve o endereço em ")}<Strong>{tr("Ligar computador")}</Strong>{tr(" ou no ")}<Code>config.toml</Code>{tr(", em ")}
            <Code>[wake]</Code>.
          </li>
          <li>{tr("Salve o endereço também na tela inicial do celular, para usar com o PC desligado.")}</li>
        </ol>
      </Section>

      <Section
        title={tr("Qual endpoint")}
        image="/wake/qual-endpoint.webp"
        alt={tr("Partes do endereço: equipamento, caminho e chave")}
      >
        <p>
          {tr("O equipamento precisa responder a um ")}<Code>GET</Code>{tr(" aberto pelo navegador. O caminho e a chave são você que define:")}
        </p>
        <Endpoint label={tr("Placa na rede de casa")}>{tr("http://192.168.0.50/ligar?chave=SUA_CHAVE")}</Endpoint>
        <Endpoint label={tr("Tailscale no equipamento")}>{tr("https://ligador.tailXXXX.ts.net/ligar?chave=SUA_CHAVE")}</Endpoint>
        <p>
          {tr("Confira a chave no equipamento: sem ela, qualquer aparelho que alcance o endereço liga o PC. Se ele aciona o botão, confira antes se o PC já está ligado, porque o toque pode desligá-lo:")}
        </p>
        <Endpoint label={tr("Responde enquanto o Paradgma está aberto")}>{`${pc}/api/health`}</Endpoint>
      </Section>
    </div>
  );
}

function Section({ title, image, alt, children }: { title: string; image: string; alt: string; children: ReactNode }) {
  return (
    <section className="space-y-3">
      <h3 className="text-base font-semibold text-text">{title}</h3>
      {/* eslint-disable-next-line @next/next/no-img-element -- arquivo estático, já em .webp */}
      <img src={image} alt={alt} width={1200} height={675} className="h-auto w-full rounded-2xl border border-border" />
      {children}
    </section>
  );
}

function Endpoint({ label, children }: { label: string; children: string }) {
  return (
    <div className="rounded-xl bg-surface-2 px-3 py-2">
      <p className="text-xs">{label}</p>
      <p className="font-mono text-xs break-all text-text select-all">{children}</p>
    </div>
  );
}

function Strong({ children }: { children: ReactNode }) {
  return <span className="font-semibold text-text">{children}</span>;
}

function Code({ children }: { children: ReactNode }) {
  return <code className="font-mono text-text">{children}</code>;
}
