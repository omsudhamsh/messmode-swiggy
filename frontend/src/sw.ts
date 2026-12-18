/// <reference lib="webworker" />

import { clientsClaim } from "workbox-core";
import { cleanupOutdatedCaches, createHandlerBoundToURL, precacheAndRoute } from "workbox-precaching";
import { NavigationRoute, registerRoute } from "workbox-routing";
import { CacheFirst, NetworkFirst } from "workbox-strategies";

declare let self: ServiceWorkerGlobalScope;

// Injected by vite-plugin-pwa at build time.
precacheAndRoute(self.__WB_MANIFEST);
cleanupOutdatedCaches();
self.skipWaiting();
clientsClaim();

// SPA navigations fall back to the precached shell when offline.
registerRoute(new NavigationRoute(createHandlerBoundToURL("index.html")));

// API: network-first so live verdicts win, with a short timeout for flaky campus wifi.
registerRoute(
  ({ url }) => url.pathname.startsWith("/v1/") || url.pathname === "/health",
  new NetworkFirst({
    cacheName: "messmode-api",
    networkTimeoutSeconds: 4,
  }),
  "GET",
);

// Fonts and icons: cache-first.
registerRoute(
  ({ request }) => request.destination === "font" || request.destination === "image",
  new CacheFirst({
    cacheName: "messmode-assets",
  }),
);

interface PushPayload {
  title?: string;
  body?: string;
  url?: string;
  tag?: string;
  nudge_id?: string;
}

self.addEventListener("push", (event: PushEvent) => {
  let payload: PushPayload = {};
  try {
    payload = (event.data?.json() as PushPayload) ?? {};
  } catch {
    payload = { title: "Mess Mode", body: event.data?.text() ?? "" };
  }
  const title = payload.title || "Mess Mode";
  const options: NotificationOptions = {
    body: payload.body || "Tonight's mess has a dish you usually skip.",
    icon: "/icons/icon-192.png",
    badge: "/icons/icon-192.png",
    tag: payload.tag || "messmode-nudge",
    data: { url: payload.url || "/?nudge=1", nudge_id: payload.nudge_id },
  };
  event.waitUntil(self.registration.showNotification(title, options));
});

self.addEventListener("notificationclick", (event: NotificationEvent) => {
  event.notification.close();
  const data = (event.notification.data ?? {}) as { url?: string; nudge_id?: string };
  const targetUrl = new URL(data.url || "/", self.location.origin).href;
  event.waitUntil(
    (async () => {
      const clientList = await self.clients.matchAll({ type: "window", includeUncontrolled: true });
      for (const client of clientList) {
        if ("focus" in client) {
          await client.focus();
          if ("navigate" in client) {
            try {
              await client.navigate(targetUrl);
            } catch {
              // Cross-origin or uncontrolled client: focus is enough.
            }
          }
          return;
        }
      }
      await self.clients.openWindow(targetUrl);
    })(),
  );
});
