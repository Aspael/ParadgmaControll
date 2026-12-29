import { tr } from "./i18n";
// Temas da interface: base neutra com vermelho nas ações. O padrão é o Claro.
// A escolha fica salva no navegador e é aplicada antes da primeira pintura
// por um script inline no layout raiz (ver src/app/layout.tsx).

export const THEMES = [
  { id: "claro", get name() { return tr("Claro"); }, get description() { return tr("Branco e vermelho (padrão)"); }, swatch: ["#ffffff", "#c4122f", "#18181b"] },
  { id: "grafite", get name() { return tr("Grafite"); }, get description() { return tr("Cinza-escuro neutro, confortável à noite"); }, swatch: ["#1e1e21", "#d11f3a", "#f3f3f4"] },
  { id: "carmesim", get name() { return tr("Carmesim"); }, get description() { return tr("Escuro com fundo vinho"); }, swatch: ["#211114", "#d11f3a", "#f7ecee"] },
  { id: "amoled", name: "AMOLED", get description() { return tr("Preto puro, economiza bateria em telas OLED"); }, swatch: ["#000000", "#d11f3a", "#f5f5f5"] },
] as const;

export type ThemeId = (typeof THEMES)[number]["id"];

export const DEFAULT_THEME: ThemeId = "claro";
export const THEME_STORAGE_KEY = "paradgma.theme";
const EVENT = "paradgma:theme";

const isTheme = (value: string | null): value is ThemeId => THEMES.some((t) => t.id === value);

// A barra de status do celular fica da cor do topo do app: a primeira cor de cada tema.
const SURFACE = Object.fromEntries(THEMES.map((t) => [t.id, t.swatch[0]]));

/** Script executado no <head> antes da pintura. Só aceita ids da lista: um tema antigo (laranja) cai no padrão. */
export const THEME_INIT_SCRIPT = `(function(){try{var t=localStorage.getItem(${JSON.stringify(
  THEME_STORAGE_KEY,
)});if(${JSON.stringify(THEMES.map((t) => t.id))}.indexOf(t)>-1)document.documentElement.setAttribute("data-theme",t)}catch(e){}var m=document.createElement("meta");m.name="theme-color";m.content=${JSON.stringify(
  SURFACE,
)}[document.documentElement.getAttribute("data-theme")];document.head.appendChild(m)})()`;

export function getTheme(): ThemeId {
  if (typeof window === "undefined") return DEFAULT_THEME;
  const attr = document.documentElement.getAttribute("data-theme");
  return isTheme(attr) ? attr : DEFAULT_THEME;
}

export function getServerTheme(): ThemeId {
  return DEFAULT_THEME;
}

export function setTheme(id: ThemeId) {
  document.documentElement.setAttribute("data-theme", id);
  document.querySelector('meta[name="theme-color"]')?.setAttribute("content", SURFACE[id]);
  try {
    localStorage.setItem(THEME_STORAGE_KEY, id);
  } catch {
    // Armazenamento indisponível: o tema vale só até recarregar.
  }
  window.dispatchEvent(new Event(EVENT));
}

export function subscribeTheme(callback: () => void) {
  window.addEventListener(EVENT, callback);
  return () => window.removeEventListener(EVENT, callback);
}
