// Temas da interface. O padrão é laranja e branco.
// A escolha fica salva no navegador e é aplicada antes da primeira pintura
// por um script inline no layout raiz (ver src/app/layout.tsx).

export const THEMES = [
  {
    id: "laranja",
    name: "Laranja",
    description: "Claro, laranja e branco (padrão)",
    swatch: ["#fffaf5", "#ea580c", "#2a1d14"],
  },
  {
    id: "carmesim",
    name: "Carmesim",
    description: "Escuro com vermelho carmesim",
    swatch: ["#120a0c", "#dc143c", "#f3e9eb"],
  },
  {
    id: "amoled",
    name: "AMOLED",
    description: "Preto puro, economiza bateria em telas OLED",
    swatch: ["#000000", "#f97316", "#f5f5f5"],
  },
] as const;

export type ThemeId = (typeof THEMES)[number]["id"];

export const DEFAULT_THEME: ThemeId = "laranja";
export const THEME_STORAGE_KEY = "paradgma.theme";
const EVENT = "paradgma:theme";

const isTheme = (value: string | null): value is ThemeId => THEMES.some((t) => t.id === value);

/** Script executado no <head> antes da pintura. Só aceita ids da lista acima. */
export const THEME_INIT_SCRIPT = `(function(){try{var t=localStorage.getItem(${JSON.stringify(
  THEME_STORAGE_KEY,
)});if(${JSON.stringify(THEMES.map((t) => t.id))}.indexOf(t)>-1)document.documentElement.setAttribute("data-theme",t)}catch(e){}})()`;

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
