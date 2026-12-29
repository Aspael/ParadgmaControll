import { tr } from "./i18n";
import type { AppCategory } from "./types";

// Sugestões FIXAS por categoria. A IA nunca escreve estes textos (ver README,
// "Proteção contra prompt injection", regra 4). Tocar em uma sugestão apenas
// preenche a mini conversa; o envio depende do usuário.

export interface Suggestion {
  label: string;
  /** Texto colocado no campo da mini conversa. {app} vira o nome do programa. */
  prompt: string;
}

export const CATEGORY_LABELS: Record<AppCategory, string> = {
  get browser() { return tr("Navegador"); },
  get code_editor() { return tr("Editor de código"); },
  get music() { return tr("Música"); },
  get video() { return tr("Vídeo"); },
  get communication() { return tr("Comunicação"); },
  get game() { return tr("Jogos"); },
  get office() { return tr("Escritório"); },
  get other() { return tr("Outro"); },
};

const SUGGESTIONS: Record<AppCategory, Suggestion[]> = {
  browser: [
    { get label() { return tr("Pesquisar algo?"); }, get prompt() { return tr("Abra o {app} e pesquise "); } },
    { get label() { return tr("Abrir um site?"); }, get prompt() { return tr("Abra o {app} no site "); } },
    { get label() { return tr("Abrir o YouTube?"); }, get prompt() { return tr("Abra o YouTube no {app}"); } },
  ],
  code_editor: [{ get label() { return tr("Abrir um projeto?"); }, get prompt() { return tr("Abra no {app} o projeto "); } }],
  music: [{ get label() { return tr("Tocar música?"); }, get prompt() { return tr("Abra o {app}"); } }],
  video: [{ get label() { return tr("Assistir algo?"); }, get prompt() { return tr("Abra o {app}"); } }],
  communication: [
    { get label() { return tr("Abrir?"); }, get prompt() { return tr("Abra o {app}"); } },
    { get label() { return tr("Fechar?"); }, get prompt() { return tr("Feche o {app}"); } },
  ],
  game: [{ get label() { return tr("Abrir a biblioteca?"); }, get prompt() { return tr("Abra o {app}"); } }],
  office: [{ get label() { return tr("Abrir?"); }, get prompt() { return tr("Abra o {app}"); } }],
  other: [],
};

/**
 * O nome do programa é texto de terceiros e vai parar no campo da conversa.
 * Por isso só geramos sugestões para programas cuja categoria veio da tabela
 * local conhecida ou do próprio usuário — nunca para os classificados pela IA,
 * cujo nome poderia ter sido escolhido para parecer uma instrução.
 */
export function suggestionsFor(
  category: AppCategory,
  appName: string,
  categorySource: "local" | "ai" | "user",
): Suggestion[] {
  if (categorySource === "ai") return [];
  return SUGGESTIONS[category].map((s) => ({
    label: s.label,
    prompt: s.prompt.replace("{app}", appName),
  }));
}
