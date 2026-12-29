// MCPs: chamadas à API e a simulação do modo demonstração.

import { tr } from "./i18n";
import { request } from "./api";
import { isDemoMode } from "./mode";
import type { McpInput, McpList, McpServer } from "./types";

const wait = (ms = 300) => new Promise<void>((r) => setTimeout(r, ms));

const demo: McpServer[] = [
  {
    id: "memoria", get name() { return tr("Memória"); }, kind: "own", state: "on", error: null, missing: null, commands: false, run: "", env: [],
    get about() { return tr("Guarda decisões e lições no arquivo lessons.md. Os agentes consultam antes de decidir, e o que aprendem vale para os próximos planos."); },
    tools: [{ name: "ler_licoes", get description() { return tr("Lê as lições e decisões."); } }, { name: "registrar_licao", get description() { return tr("Guarda uma decisão ou lição."); } }],
  },
  {
    id: "web", get name() { return tr("Páginas da web (fetch)"); }, kind: "own", state: "on", error: null, missing: null, commands: true, run: "", env: [],
    get about() { return tr("Lê páginas e APIs públicas da internet e entrega o texto aos agentes. Leve: não abre navegador."); },
    tools: [{ name: "buscar_pagina", get description() { return tr("Baixa uma página pública e devolve o texto."); } }],
  },
  {
    id: "tailscale", name: "Tailscale", kind: "own", state: "off", error: null, missing: null, commands: false, run: "", env: [],
    get about() { return tr("Mostra os aparelhos da sua tailnet, quais estão online, e testa se respondem. Só consulta, não muda nada."); },
    tools: [{ name: "tailscale_aparelhos", get description() { return tr("Lista os aparelhos."); } }, { name: "tailscale_ping", get description() { return tr("Testa se um aparelho responde."); } }],
  },
  {
    id: "playwright", name: "Playwright", kind: "ready", state: "off", error: null, missing: null, commands: true, env: [],
    run: "npx -y @playwright/mcp",
    get about() { return tr("Controla um navegador de verdade: abre sites, clica, preenche e testa telas. Usa o Edge do PC, sem janela, e bastante memória."); },
    tools: [],
  },
];

/** Na demonstração, o teste sempre dá certo depois de um instante. */
function demoCheck(server: McpServer) {
  server.state = "checking";
  setTimeout(() => {
    server.state = "on";
    if (!server.tools.length) server.tools = [{ name: "exemplo", description: tr("Ferramenta de exemplo.") }];
  }, 1500);
}

export const demoMcpChoices = () => demo.filter((s) => s.state === "on").map(({ id, name, commands }) => ({ id, name, commands }));

export async function getMcps(): Promise<McpList> {
  if (isDemoMode()) {
    await wait();
    return { servers: demo.map((s) => ({ ...s })), canAdd: true, neurix: { available: true, reason: null } };
  }
  return request("/api/mcps");
}

export async function getLessons(): Promise<{ file: string; text: string }> {
  if (isDemoMode()) {
    await wait();
    return { file: "planos/lessons.md", text: tr("# Lições e decisões\n\n## 2026-01-10 · decisao · Usar SQLite\n\nÉ simples e não precisa de servidor.\n\n_Loja · api_") };
  }
  return request("/api/mcps/lessons");
}

export async function switchMcp(id: string, on: boolean): Promise<McpServer> {
  if (isDemoMode()) {
    await wait();
    const server = demo.find((s) => s.id === id)!;
    if (on && server.kind !== "own") demoCheck(server);
    else server.state = on ? "on" : "off";
    return { ...server };
  }
  return request(`/api/mcps/${encodeURIComponent(id)}`, { method: "PATCH", body: JSON.stringify({ on }) });
}

export async function addMcp(input: McpInput): Promise<McpServer> {
  if (isDemoMode()) {
    await wait();
    const server: McpServer = {
      id: `demo-${Date.now()}`, name: input.name, about: input.about, kind: "custom", state: "checking", error: null, missing: null,
      commands: true, run: input.url || input.command, env: input.env, tools: [],
    };
    demo.push(server);
    demoCheck(server);
    return { ...server };
  }
  return request("/api/mcps", { method: "POST", body: JSON.stringify(input) });
}

export async function removeMcp(id: string): Promise<void> {
  if (isDemoMode()) {
    demo.splice(demo.findIndex((s) => s.id === id), 1);
    return;
  }
  return request(`/api/mcps/${encodeURIComponent(id)}`, { method: "DELETE" });
}
