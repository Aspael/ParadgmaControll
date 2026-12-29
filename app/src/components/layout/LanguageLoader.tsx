"use client";

import { useEffect } from "react";
import { loadLanguage } from "@/lib/i18n";

/** Aplica o idioma salvo depois da hidratação, porque o HTML vem pronto em português. */
export function LanguageLoader() {
  useEffect(loadLanguage, []);
  return null;
}
