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
  browser: "Navegador",
  code_editor: "Editor de código",
  music: "Música",
  video: "Vídeo",
  communication: "Comunicação",
  game: "Jogos",
  office: "Escritório",
  other: "Outro",
};

const SUGGESTIONS: Record<AppCategory, Suggestion[]> = {
  browser: [
    { label: "Pesquisar algo?", prompt: "Abra o {app} e pesquise " },
    { label: "Abrir um site?", prompt: "Abra o {app} no site " },
    { label: "Abrir o YouTube?", prompt: "Abra o YouTube no {app}" },
  ],
  code_editor: [{ label: "Abrir um projeto?", prompt: "Abra no {app} o projeto " }],
  music: [{ label: "Tocar música?", prompt: "Abra o {app}" }],
  video: [{ label: "Assistir algo?", prompt: "Abra o {app}" }],
  communication: [
    { label: "Abrir?", prompt: "Abra o {app}" },
    { label: "Fechar?", prompt: "Feche o {app}" },
  ],
  game: [{ label: "Abrir a biblioteca?", prompt: "Abra o {app}" }],
  office: [{ label: "Abrir?", prompt: "Abra o {app}" }],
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
