// Defesa em profundidade na interface: textos de terceiros (nomes de programas,
// processos) e da IA são exibidos sempre como texto puro pelo React e, além disso,
// cortados e limpos aqui. O back-end já higieniza; isto cobre o caso de ele falhar.

const CONTROL_CHARS = /[\u0000-\u001F\u007F-\u009F\u200B-\u200F\u202A-\u202E\u2066-\u2069]/g;

export function cleanText(value: string, maxLength = 80): string {
  const cleaned = value.replace(CONTROL_CHARS, " ").replace(/\s+/g, " ").trim();
  return cleaned.length > maxLength ? `${cleaned.slice(0, maxLength - 1)}…` : cleaned;
}

/** Limite para textos longos escritos pela IA (explicações, respostas). */
export function cleanAiText(value: string, maxLength = 2000): string {
  // Mantém quebras de linha simples, remove o resto dos caracteres de controle.
  const cleaned = value
    .replace(/[\u0000-\u0009\u000B-\u001F\u007F-\u009F\u202A-\u202E\u2066-\u2069]/g, "")
    .trim();
  return cleaned.length > maxLength ? `${cleaned.slice(0, maxLength - 1)}…` : cleaned;
}
