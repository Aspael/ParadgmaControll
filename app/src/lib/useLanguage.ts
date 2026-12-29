"use client";

import { useSyncExternalStore } from "react";
import { getLanguage, getServerLanguage, subscribeLanguage, type Language } from "./i18n";

/**
 * Redesenha quem chama, e os filhos que ele cria, quando o idioma muda.
 * Basta nos componentes do topo: páginas, barras e a conversa.
 */
export const useLanguage = (): Language => useSyncExternalStore(subscribeLanguage, getLanguage, getServerLanguage);
