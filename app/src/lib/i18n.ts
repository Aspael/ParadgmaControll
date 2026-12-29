// Idioma da interface: português (padrão), inglês e espanhol. A escolha fica salva no navegador.
// O HTML é gerado em português; depois de hidratar, `loadLanguage` troca para o idioma salvo.

import { TRANSLATIONS } from "./translations";

export const LANGUAGES = [
  { id: "pt", name: "Português", locale: "pt-BR" },
  { id: "en", name: "English", locale: "en-US" },
  { id: "es", name: "Español", locale: "es-ES" },
] as const;

export type Language = (typeof LANGUAGES)[number]["id"];

type Key = keyof typeof TRANSLATIONS;
/** Texto em português que existe em translations.ts. Um texto sem tradução não compila. */
export type Text = Key | ` ${Key}` | `${Key} ` | ` ${Key} `;
type Value = string | number | boolean | null | undefined;

const DEFAULT: Language = "pt";
const STORAGE_KEY = "paradgma.language";
const EVENT = "paradgma:language";

let current: Language = DEFAULT;

export const isLanguage = (value: unknown): value is Language => LANGUAGES.some((l) => l.id === value);

/**
 * Script do <head>: esconde a página em português até o idioma salvo entrar.
 * O app Android manda ?language= com a bandeira escolhida nele. Só vale quando muda, para não desfazer a escolha dos Ajustes.
 */
export const LANGUAGE_INIT_SCRIPT = `(function(){try{var u=new URL(location.href),a=u.searchParams.get("language");if(a!==null){u.searchParams.delete("language");history.replaceState(history.state,"",u);if(${JSON.stringify(
  LANGUAGES.map((l) => l.id),
)}.indexOf(a)>-1&&localStorage.getItem("paradgma.language.app")!==a){localStorage.setItem("paradgma.language.app",a);localStorage.setItem(${JSON.stringify(
  STORAGE_KEY,
)},a)}}var l=localStorage.getItem(${JSON.stringify(
  STORAGE_KEY,
)});if(l==="en"||l==="es")document.documentElement.setAttribute("data-language-loading","")}catch(e){}})()`;

/** Traduz um texto da interface. Chame ao desenhar a tela, nunca ao carregar o módulo. */
export function tr(text: Text, ...values: Value[]): string {
  let result: string = text;
  if (current !== "pt") {
    const all: Record<string, readonly [string, string]> = TRANSLATIONS;
    const column = current === "en" ? 0 : 1;
    // Os espaços das pontas separam o texto do que vem ao lado: saem para a busca e voltam depois.
    const core = text.trim();
    result = all[text]?.[column] ?? (all[core] ? text.replace(core, () => all[core][column]) : text);
  }
  return result.replace(/\{(\d)\}/g, (_, i: string) => {
    const value = values[Number(i)];
    return value === null || value === undefined || typeof value === "boolean" ? "" : String(value);
  });
}

/** Para datas e números: "pt-BR", "en-US" ou "es-ES". */
export const locale = () => LANGUAGES.find((l) => l.id === current)!.locale;

export const getLanguage = () => current;

function apply(language: Language) {
  current = language;
  document.documentElement.lang = locale();
  document.documentElement.removeAttribute("data-language-loading");
  window.dispatchEvent(new Event(EVENT));
}

export function setLanguage(language: Language) {
  try {
    localStorage.setItem(STORAGE_KEY, language);
  } catch {
    // Armazenamento indisponível: o idioma vale só até recarregar.
  }
  apply(language);
}

export function loadLanguage() {
  let saved: string | null = null;
  try {
    saved = localStorage.getItem(STORAGE_KEY);
  } catch {
    // Sem armazenamento, fica o padrão.
  }
  apply(isLanguage(saved) ? saved : DEFAULT);
}

export function subscribeLanguage(callback: () => void) {
  window.addEventListener(EVENT, callback);
  return () => window.removeEventListener(EVENT, callback);
}

export const getServerLanguage = () => DEFAULT;
