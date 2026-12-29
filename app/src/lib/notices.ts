// Avisos: ao vivo com o app aberto (SSE) e Web Push com ele fechado.

import { request } from "./api";
import { getLanguage } from "./i18n";

/** Já vem no idioma do aparelho (ver api/app/services/notice_service.py). */
export interface Notice {
  id: number;
  kind: "approval" | "done" | "time" | "budget" | "failed" | "paired" | "test";
  title: string;
  body: string;
  plan: string | null;
  task: number | null;
}

export function registerWorker() {
  if ("serviceWorker" in navigator) void navigator.serviceWorker.register("/sw.js").catch(() => undefined); // http sem certificado: segue sem avisos
}

export function watchNotices(onNotice: (notice: Notice) => void): () => void {
  let source: EventSource | undefined;
  let retry: ReturnType<typeof setTimeout>;
  const open = () => {
    source = new EventSource(`/api/notices/events?language=${getLanguage()}`);
    source.addEventListener("notice", (e) => onNotice(JSON.parse(e.data) as Notice));
    source.onerror = () => {
      if (source?.readyState === EventSource.CLOSED) retry = setTimeout(open, 15000);
    };
  };
  open();
  return () => {
    clearTimeout(retry);
    source?.close();
  };
}

/** unsupported: o navegador não recebe push. blocked: a pessoa recusou a permissão. */
export type PushState = "on" | "off" | "blocked" | "unsupported";

const supported = () => "serviceWorker" in navigator && "PushManager" in window && "Notification" in window;

async function subscription(): Promise<PushSubscription | null> {
  const worker = await navigator.serviceWorker.getRegistration("/");
  return (await worker?.pushManager.getSubscription()) ?? null;
}

const save = (found: PushSubscription) =>
  request<void>("/api/push", { method: "POST", body: JSON.stringify({ ...found.toJSON(), expirationTime: undefined, language: getLanguage() }) });

export async function getPushState(): Promise<PushState> {
  if (!supported()) return "unsupported";
  if (Notification.permission === "denied") return "blocked";
  return (await subscription()) ? "on" : "off";
}

/** Chame direto de um toque: o navegador só pergunta assim. */
export async function enablePush(): Promise<PushState> {
  if ((await Notification.requestPermission()) !== "granted") return Notification.permission === "denied" ? "blocked" : "off";
  await navigator.serviceWorker.register("/sw.js");
  const worker = await navigator.serviceWorker.ready;
  const { key } = await request<{ key: string }>("/api/push");
  const bytes = Uint8Array.from(atob(key.replace(/-/g, "+").replace(/_/g, "/")), (c) => c.charCodeAt(0));
  const old = await worker.pushManager.getSubscription();
  // Uma inscrição feita com a chave de outro PC não serve para este.
  if (old && !sameKey(old.options.applicationServerKey, bytes)) await old.unsubscribe();
  await save(await worker.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: bytes }));
  return "on";
}

function sameKey(a: ArrayBuffer | null, b: Uint8Array) {
  const bytes = a && new Uint8Array(a);
  return bytes?.length === b.length && bytes.every((value, i) => value === b[i]);
}

export async function disablePush(): Promise<PushState> {
  const found = await subscription();
  if (found) {
    await request<void>("/api/push/off", { method: "POST", body: JSON.stringify({ endpoint: found.endpoint }) });
    await found.unsubscribe();
  }
  return "off";
}

export const testPush = () => request<void>("/api/push/test", { method: "POST" });

/** O navegador troca a inscrição de tempos em tempos, e o idioma pode ter mudado: reenvia ao abrir o app. */
export async function refreshPush(): Promise<void> {
  if (!supported() || Notification.permission !== "granted") return;
  const found = await subscription();
  if (found) await save(found);
}
