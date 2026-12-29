// O que outro app compartilhou com o Paradgma. O service worker (public/sw.js) guarda no
// aparelho, e daqui vai para um plano do modo Ant.

import { request } from "./api";
import { isDemoMode } from "./mode";

const CACHE = "paradgma-shared";

export interface Shared {
  text: string;
  files: File[];
}

export async function readShared(): Promise<Shared | null> {
  if (typeof caches === "undefined" || !(await caches.has(CACHE))) return null;
  const cache = await caches.open(CACHE);
  const text = (await (await cache.match("/shared/text"))?.text()) ?? "";
  const files: File[] = [];
  for (let i = 0; ; i++) {
    const found = await cache.match(`/shared/${i}`);
    if (!found) break;
    files.push(new File([await found.blob()], decodeURIComponent(found.headers.get("X-Name") ?? "") || `arquivo-${i + 1}`));
  }
  return text || files.length ? { text, files } : null;
}

export async function clearShared(): Promise<void> {
  if (typeof caches !== "undefined") await caches.delete(CACHE);
}

/** Há algo esperando? Usado depois do pareamento, para voltar ao compartilhamento. */
export const hasShared = async () => typeof caches !== "undefined" && (await caches.has(CACHE));

/** Envia um arquivo para a pasta do plano. Devolve o caminho que a tarefa cita. */
export async function sendFile(planId: string, file: File): Promise<string> {
  if (isDemoMode()) return `recebidos/${file.name}`;
  const { path } = await request<{ path: string }>(`/api/ant/plans/${planId}/files/${encodeURIComponent(file.name)}`, {
    method: "PUT",
    headers: { "Content-Type": "application/octet-stream" },
    body: file,
  });
  return path;
}
