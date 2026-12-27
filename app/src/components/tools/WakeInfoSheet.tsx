import type { ReactNode } from "react";
import { Sheet } from "@/components/ui/Sheet";

/** (i) do Ligar computador: como funciona, o que fazer e qual endpoint. Guia: docs/pt/ligar-computador.md */
export function WakeInfoSheet({ open, onClose }: { open: boolean; onClose: () => void }) {
  return (
    <Sheet open={open} onClose={onClose} title="Como ligar o computador" icon="info">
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
        title="Como funciona"
        image="/wake/como-funciona.webp"
        alt="O celular abre um endereço pelo Tailscale, o seu equipamento recebe o pedido e liga o PC"
      >
        <p>
          Com o PC desligado, o Paradgma também está desligado. Quem liga o PC é um <Strong>equipamento seu</Strong>, sempre
          ligado (Arduino com Wi-Fi, ESP32, Raspberry Pi). O botão <Strong>Ligar agora</Strong> só abre o endereço dele.
        </p>
      </Section>

      <Section
        title="O que fazer"
        image="/wake/o-que-fazer.webp"
        alt="O equipamento liga o PC pelo cabo de rede, com Wake-on-LAN, ou acionando o botão de ligar"
      >
        <ol className="list-decimal space-y-2 pl-5">
          <li>
            Programe o equipamento para ligar o PC ao receber o pedido: por <Strong>Wake-on-LAN</Strong> (PC no cabo de rede) ou
            acionando o <Strong>botão de ligar</Strong>. A montagem é por sua conta.
          </li>
          <li>
            Deixe-o acessível pelo Tailscale: instalado nele ou, em placas como Arduino e ESP32, por outro aparelho da casa que
            divulgue a rede (<em>subnet router</em>).
          </li>
          <li>
            Com o PC ligado, salve o endereço em <Strong>Ligar computador</Strong> ou no <Code>config.toml</Code>, em{" "}
            <Code>[wake]</Code>.
          </li>
          <li>Salve o endereço também na tela inicial do celular, para usar com o PC desligado.</li>
        </ol>
      </Section>

      <Section
        title="Qual endpoint"
        image="/wake/qual-endpoint.webp"
        alt="Partes do endereço: equipamento, caminho e chave"
      >
        <p>
          O equipamento precisa responder a um <Code>GET</Code> aberto pelo navegador. O caminho e a chave são você que define:
        </p>
        <Endpoint label="Placa na rede de casa">http://192.168.0.50/ligar?chave=SUA_CHAVE</Endpoint>
        <Endpoint label="Tailscale no equipamento">https://ligador.tailXXXX.ts.net/ligar?chave=SUA_CHAVE</Endpoint>
        <p>
          Confira a chave no equipamento: sem ela, qualquer aparelho que alcance o endereço liga o PC. Se ele aciona o botão,
          confira antes se o PC já está ligado, porque o toque pode desligá-lo:
        </p>
        <Endpoint label="Responde enquanto o Paradgma está aberto">{`${pc}/api/health`}</Endpoint>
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
