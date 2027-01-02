// Minimal service worker: keeps the static app shell on the device, so that
// the app opens at once and also without a connection. API requests always go
// to the network - this app's data must stay live (offline.js remembers it for
// when there is no connection).
//
// The server fills in the version, a fingerprint of everything in /static.
// Files asked for with "?v=" never change, so they come from the cache
// without asking; a new version brings its own cache.
const VERSION = "{{ asset_version }}";
const CACHE_NAME = `mychild-shell-${VERSION}`;
const KEPT = "mychild-data"; // what offline.js remembers for when there is no connection
const LOOK = "mychild-look"; // this device's picture for notifications, kept there by shell.js
const SHELL_ASSETS = [
  "/",
  ...[
    "style.css",
    "mychild.css",
    "ebook.css",
    "basics.js",
    "app.js",
    "offline.js",
    "mychild.js",
    "health.js",
    "summary.js",
    "look.js",
    "years.js",
    "collage.js",
    "ebook.js",
    "book.js",
    "import.js",
    "immich.js",
    "suggest.js",
    "days.js",
    "today.js",
    "kinds.js",
    "foods.js",
    "products.js",
    "meals.js",
    "shell.js",
    "nav.js",
    "totals.js",
    "restore.js",
    "nightly.js",
    "share.js",
    "month.js",
    "bookpick.js",
    "swipe.js",
    "account.js",
  ].map((name) => `/static/${name}?v=${VERSION}`),
  "/static/manifest.webmanifest",
  "/static/icon.svg",
  "/static/icon-192.png",
  "/static/icon-512.png",
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches
      .open(CACHE_NAME)
      .then((cache) => cache.addAll(SHELL_ASSETS))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) => Promise.all(keys.filter((k) => ![CACHE_NAME, KEPT, LOOK].includes(k)).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

// The browser would fetch the picture without this device's sign-in, so it is
// handed over as data. Without it (or after 5 seconds) the text goes alone.
async function photo(url) {
  if (!url) return undefined;
  try {
    const stop = new AbortController();
    setTimeout(() => stop.abort(), 5000);
    const res = await fetch(url, { signal: stop.signal });
    if (!res.ok) return undefined;
    const blob = await res.blob();
    return await new Promise((resolve) => {
      const reader = new FileReader();
      reader.onload = () => resolve(reader.result);
      reader.onerror = () => resolve(undefined);
      reader.readAsDataURL(blob);
    });
  } catch (e) {
    return undefined;
  }
}

// The child's photo where this device wants it, else the icon in its colours.
async function pushIcon(child) {
  let look = {};
  try {
    look = await (await (await caches.open(LOOK)).match("/look")).json();
  } catch (e) {
    // never chosen
  }
  return (look.photo && (await photo(child))) || look.icon || "/static/icon-192.png";
}

// Web Push: the server sends {title, body, tag, url, nid, sid, renotify, photo}. The
// tag names the child and chore, so a newer reminder for the same thing replaces the
// old one instead of stacking up. `renotify` is false only for the server's
// automatic re-send, so that if the original turns up late the copy replaces
// it without buzzing twice.
self.addEventListener("push", (event) => {
  let data = {};
  try {
    data = event.data ? event.data.json() : {};
  } catch (e) {
    data = { body: event.data ? event.data.text() : "" };
  }

  const show = Promise.all([photo(data.image), pushIcon(data.photo)]).then(([image, icon]) => self.registration.showNotification(data.title || "MyChild", {
    image,
    body: data.body || "",
    tag: data.tag || undefined,
    renotify: !!data.tag && data.renotify !== false,
    // a reminder should be noticed in a pocket, and stay until dealt with
    vibrate: [200, 100, 200],
    requireInteraction: !data.quiet,
    icon,
    badge: "/static/icon-192.png",
    data: { url: data.url || "/" },
  }));

  // Tell the server this push really reached the device: it stops the
  // automatic re-send and lets Settings show "received". Best-effort - the
  // notification is what matters, so a failed ack must never block it.
  const ack =
    data.nid && data.sid != null
      ? fetch("/api/push/ack", {
          method: "POST",
          headers: { "Content-Type": "application/json", "X-Requested-With": "MyChild" },
          body: JSON.stringify({ sid: data.sid, nid: data.nid }),
        }).catch(() => {})
      : Promise.resolve();

  event.waitUntil(Promise.all([show, ack]));
});

// The browser can retire a push subscription on its own (expiry, key
// rotation). Re-subscribe and hand the server the new one - it carries over
// this device's chore choices - instead of silently going quiet.
self.addEventListener("pushsubscriptionchange", (event) => {
  event.waitUntil(
    (async () => {
      const old = event.oldSubscription;
      let sub = event.newSubscription;
      if (!sub) {
        const key = old && old.options && old.options.applicationServerKey;
        if (!key) return;
        sub = await self.registration.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: key });
      }
      const json = sub.toJSON();
      await fetch("/api/push/resubscribe", {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Requested-With": "MyChild" },
        body: JSON.stringify({ old_endpoint: old ? old.endpoint : null, endpoint: json.endpoint, keys: json.keys }),
      });
    })().catch(() => {})
  );
});

self.addEventListener("notificationclick", (event) => {
  event.notification.close();
  const url = (event.notification.data && event.notification.data.url) || "/";
  event.waitUntil(
    self.clients.matchAll({ type: "window", includeUncontrolled: true }).then((clients) => {
      for (const client of clients) {
        if ("focus" in client) {
          client.postMessage({ type: "open", url }); // app.js goes to the child and page it is about
          return client.focus();
        }
      }
      return self.clients.openWindow(url);
    })
  );
});

self.addEventListener("fetch", (event) => {
  const url = new URL(event.request.url);
  if (event.request.method !== "GET") return; // never intercept writes
  if (/^\/(api|shared)\//.test(url.pathname)) return; // always fetch live data

  // The page itself: newest version first, the cached copy only when offline.
  // (Cache-first kept showing the old app once more after every upgrade.)
  if (event.request.mode === "navigate") {
    event.respondWith(
      fetch(event.request)
        .then((res) => {
          if (res.ok && url.pathname === "/") {
            const copy = res.clone();
            caches.open(CACHE_NAME).then((cache) => cache.put("/", copy));
          }
          return res;
        })
        .catch(() => caches.match("/"))
    );
    return;
  }

  event.respondWith(
    caches.match(event.request).then((cached) => {
      if (cached && url.searchParams.has("v")) return cached;
      const network = fetch(event.request)
        .then((res) => {
          // only this version's files: an old page still open asks for older ones
          if (res.ok && url.pathname.startsWith("/static/") && [null, VERSION].includes(url.searchParams.get("v"))) {
            const copy = res.clone();
            caches.open(CACHE_NAME).then((cache) => cache.put(event.request, copy));
          }
          return res;
        })
        .catch(() => cached || Response.error());
      return cached || network;
    })
  );
});
