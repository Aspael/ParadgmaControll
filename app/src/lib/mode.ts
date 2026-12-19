// Modo demonstração: liga/desliga em Ajustes e fica salvo no navegador.
// Ligado → dados simulados (src/lib/mock.ts). Desligado → API real do FastAPI.

const KEY = "paradgma.demoMode";
const EVENT = "paradgma:mode";

/** Padrão: demonstração, a menos que o build defina NEXT_PUBLIC_API_MODE=live. */
const DEFAULT_DEMO = process.env.NEXT_PUBLIC_API_MODE !== "live";

export function isDemoMode(): boolean {
  if (typeof window === "undefined") return DEFAULT_DEMO;
  const stored = window.localStorage.getItem(KEY);
  return stored === null ? DEFAULT_DEMO : stored === "1";
}

export function setDemoMode(on: boolean) {
  window.localStorage.setItem(KEY, on ? "1" : "0");
  window.dispatchEvent(new Event(EVENT));
}

export function subscribeDemoMode(callback: () => void) {
  window.addEventListener(EVENT, callback);
  window.addEventListener("storage", callback);
  return () => {
    window.removeEventListener(EVENT, callback);
    window.removeEventListener("storage", callback);
  };
}

export function getServerDemoMode() {
  return DEFAULT_DEMO;
}
