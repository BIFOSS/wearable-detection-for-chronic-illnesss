// App shell cache so the dashboard opens instantly and installs as an app. API calls always go to the network.
const CACHE = "nn-shell-v13";
const SHELL = ["/", "/static/style.css", "/static/i18n.js", "/static/app.js", "/static/alarm.js", "/static/icon.svg", "/manifest.webmanifest"];

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (e) => {
  e.waitUntil(caches.keys().then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
    .then(() => self.clients.claim()));
});

self.addEventListener("fetch", (e) => {
  const url = new URL(e.request.url);
  if (e.request.method !== "GET" || url.origin !== location.origin || url.pathname.startsWith("/api/")) return;
  // network first, cache as fallback (fresh code when online, still opens offline)
  e.respondWith(fetch(e.request).then((r) => {
    const copy = r.clone();
    caches.open(CACHE).then((c) => c.put(e.request, copy));
    return r;
  }).catch(() => caches.match(e.request)));
});

// Phone notifications (Web Push, see app/push.py). They arrive with Swasya closed and the phone locked.
const VIBRATE = { sos: [600, 200, 600, 200, 600, 200, 1200], red: [400, 150, 400, 150, 400], test: [200, 100, 200] };
self.addEventListener("push", (e) => {
  let m = {};
  try { m = e.data ? e.data.json() : {}; } catch { m = { title: "Swasya", body: e.data ? e.data.text() : "" }; }
  const handled = !!m.handled;
  e.waitUntil((async () => {
    const opts = {
      body: m.body || "", tag: m.tag || "nn", renotify: !handled, silent: handled,
      requireInteraction: m.level === "sos",                 // an SOS stays on screen until someone taps it
      icon: "/static/icon.svg", badge: "/static/icon.svg",
      data: { url: m.url || "/", alert_id: m.alert_id, elder_id: m.elder_id },
    };
    if (!handled) opts.vibrate = VIBRATE[m.level] || VIBRATE.red;
    if (!handled && m.alert_id) opts.actions = [{ action: "open", title: "Open" }, { action: "mistake", title: "Raised by mistake" }];
    await self.registration.showNotification(m.title || "Swasya", opts);
    for (const c of await self.clients.matchAll({ type: "window" })) c.postMessage({ nn: handled ? "handled" : "alert", ...m });
  })());
});

self.addEventListener("notificationclick", (e) => {
  e.notification.close();
  const d = e.notification.data || {};
  const url = typeof d === "string" ? d : d.url || "/";
  if (e.action === "mistake" && d.alert_id) {               // cancel straight from the notification
    e.waitUntil(fetch(`/api/elders/${d.elder_id}/alerts/${d.alert_id}/cancel`, { method: "POST", credentials: "include" })
      .then((r) => self.registration.showNotification(r.ok ? "Alert cancelled" : "Could not cancel: open Swasya",
        { body: r.ok ? "The family sees it was raised by mistake." : "Log in to Swasya on this phone first.", tag: "nn-" + d.alert_id, silent: true }))
      .catch(() => {}));
    return;
  }
  e.waitUntil(self.clients.matchAll({ type: "window" }).then((list) => {
    if (list.length) { list[0].navigate?.(url); return list[0].focus(); }
    return self.clients.openWindow(url);
  }));
});
