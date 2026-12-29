// Service worker do Paradgma: avisos com o app fechado e arquivos compartilhados por outros apps.
// Não guarda páginas: o app sempre vem do PC.

const SHARED = "paradgma-shared"; // o mesmo nome de src/lib/shared.ts

self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (event) => event.waitUntil(self.clients.claim()));

// As janelas que sabem mostrar um aviso: o painel do PC e o pareamento ficam de fora.
const appWindows = async () =>
  (await self.clients.matchAll({ type: "window", includeUncontrolled: true })).filter((w) => !/^\/(desktop|pair)\b/.test(new URL(w.url).pathname));

function show(notice, body = notice.body) {
  const asks = notice.kind === "approval";
  return self.registration.showNotification(notice.title, {
    body,
    tag: notice.tag, // um aviso novo da mesma tarefa substitui o anterior
    renotify: true,
    icon: "/icons/icon-192.png",
    badge: "/icons/badge-96.png",
    data: notice,
    requireInteraction: asks,
    actions: asks
      ? [
          { action: "approve", title: notice.labels.approve },
          { action: "deny", title: notice.labels.deny },
        ]
      : [],
  });
}

self.addEventListener("push", (event) => {
  const notice = event.data?.json();
  if (!notice) return;
  event.waitUntil(
    (async () => {
      // App na tela: ele mesmo mostra o aviso, que costuma já ter chegado pelo SSE.
      const open = (await appWindows()).filter((w) => w.visibilityState === "visible" && w.focused);
      if (open.length && notice.kind !== "test") open.forEach((w) => w.postMessage({ type: "notice", notice }));
      else await show(notice);
    })(),
  );
});

async function answer(notice, approved) {
  try {
    const res = await fetch(`/api/sessions/${notice.plan}/tasks/${notice.task}/approval`, {
      method: "POST",
      credentials: "same-origin",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ approved }),
      signal: AbortSignal.timeout(15000),
    });
    if (res.ok) return;
    if (res.status === 409) await show({ ...notice, kind: "answered" }, notice.labels.answered);
    else await show(notice, notice.labels.failed);
  } catch {
    await show(notice, notice.labels.failed); // sem VPN ou PC desligado: os botões continuam lá
  }
}

async function openApp(notice) {
  const found = (await appWindows())[0];
  if (!found) return self.clients.openWindow(notice.url);
  found.postMessage({ type: "open", session: notice.plan });
  return found.focus();
}

self.addEventListener("notificationclick", (event) => {
  const notice = event.notification.data;
  event.notification.close();
  event.waitUntil(event.action ? answer(notice, event.action === "approve") : openApp(notice));
});

// Compartilhar › Paradgma: guarda no aparelho e abre a tela que transforma em tarefa.
async function keepShared(request) {
  try {
    const form = await request.formData();
    await caches.delete(SHARED);
    const cache = await caches.open(SHARED);
    const files = form.getAll("files").filter((f) => f instanceof File);
    await Promise.all(
      files.map((file, i) =>
        cache.put(
          `/shared/${i}`,
          new Response(file, { headers: { "Content-Type": file.type || "application/octet-stream", "X-Name": encodeURIComponent(file.name) } }),
        ),
      ),
    );
    const text = ["title", "text", "url"].map((name) => form.get(name)).filter((v) => typeof v === "string" && v.trim());
    await cache.put("/shared/text", new Response([...new Set(text)].join("\n")));
    return Response.redirect("/share/", 303);
  } catch {
    return Response.redirect("/share/?retry=1", 303);
  }
}

self.addEventListener("fetch", (event) => {
  const { request } = event;
  if (request.method === "POST" && new URL(request.url).pathname === "/share/") event.respondWith(keepShared(request));
});
