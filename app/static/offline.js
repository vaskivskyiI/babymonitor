// No connection? Everything already seen stays readable, and what is logged is
// kept on this phone and sent once the server can be reached again.
//
// `api()` is what the whole app uses for requests. It
//   - remembers the last answer to every GET (in memory and, where the browser
//     allows it - HTTPS only - in the Cache API, so the app also opens offline);
//   - puts new diary entries, changes to recent ones, medicine doses,
//     temperatures and new moments into a queue in localStorage when the server
//     can't be reached (the photos of a moment go into IndexedDB);
//   - shows those queued entries as if they were recorded already.
// Every entry carries an id made up here, so sending one twice (the answer got
// lost, two tabs are open) never records it twice. Anything else says that it
// needs a connection.

Object.assign(I18N.uk, {
  "No connection. This can't be saved right now.": "Немає зв'язку. Зараз це не можна зберегти.",
  "No connection - showing what was known at {time}.": "Немає зв'язку – показано стан на {time}.",
  "No connection.": "Немає зв'язку.",
  "New entries are kept on this phone.": "Нові записи зберігаються на цьому телефоні.",
  "Waiting to be sent: {n}": "Чекають на надсилання: {n}",
  "Could not be sent: {n}": "Не вдалося надіслати: {n}",
  "Show": "Показати",
  "Kept on this phone": "Збережено на цьому телефоні",
  "They are sent by themselves as soon as the server can be reached.": "Вони надішлються самі, щойно з'явиться зв'язок із сервером.",
  "Try again now": "Спробувати зараз",
  "Kept on this phone until there is a connection": "Збережено на телефоні, доки не з'явиться зв'язок",
  "Entries sent: {n}": "Надіслано записів: {n}",
  "change": "зміна",
  "not sent yet": "ще не надіслано",
  "Remove": "Прибрати",
  "There is no room on this phone for these files. Try fewer, or wait for a connection.": "На телефоні немає місця для цих файлів. Спробуйте менше або дочекайтеся зв'язку.",
  "This file is no longer on the phone": "Цього файлу вже немає на телефоні",
  "This entry was deleted in the meantime": "Тим часом цей запис видалили",
  "This browser can't keep more entries. Write it down, please.": "Цей браузер не може зберегти більше записів. Запишіть, будь ласка, деінде.",
});

const QUEUE_KEY = "mc_queue";
const KEPT = "mychild-data"; // also named in sw.js
const off = { down: false, seenAt: null, syncing: null, sent: {}, removed: {}, memory: new Map(), sending: null, urls: new Map() };

// ---------- the queue ----------
// {uid, account, child, kind: "event" | "edit" | "health" | "moment", body,
//  id?, base?, was?, files?: [{uid, name, kind, sent}], at, error?, tries?}

function queueAll() {
  try {
    return JSON.parse(localStorage.getItem(QUEUE_KEY)) || [];
  } catch (err) {
    return [];
  }
}

function queueSave(items) {
  try {
    localStorage.setItem(QUEUE_KEY, JSON.stringify(items));
  } catch (err) {
    throw new Error(t("This browser can't keep more entries. Write it down, please."));
  }
  renderOfflineBar();
}

const queued = () => queueAll().filter((x) => x.account === state.me?.id);
const queuePut = (item) => queueSave([...queueAll().filter((x) => x.uid !== item.uid), item]);
const queueDrop = (uid) => queueSave(queueAll().filter((x) => x.uid !== uid));
// crypto.randomUUID() is missing on plain http
const newUid = () => [...crypto.getRandomValues(new Uint8Array(16))].map((b) => b.toString(16).padStart(2, "0")).join("");
const LOCAL = "offline-"; // what the made-up id of a queued entry starts with

// ---------- photos and videos that wait ----------

function fileStore(mode, work) {
  return new Promise((resolve, reject) => {
    const open = indexedDB.open("mychild", 1);
    open.onupgradeneeded = () => open.result.createObjectStore("files", { keyPath: "uid" });
    open.onerror = () => reject(open.error);
    open.onsuccess = () => {
      const db = open.result;
      const tx = db.transaction("files", mode);
      const req = work(tx.objectStore("files"));
      tx.oncomplete = () => (db.close(), resolve(req?.result));
      tx.onerror = tx.onabort = () => (db.close(), reject(tx.error));
    };
  });
}

async function keepFiles(files) {
  if (!files.length) return;
  navigator.storage?.persist?.().catch(() => {}); // please don't clear it when space runs low
  try {
    for (const f of files) await fileStore("readwrite", (s) => s.put({ uid: f.uid, blob: f.file, at: Date.now() }));
  } catch (err) {
    throw new Error(t("There is no room on this phone for these files. Try fewer, or wait for a connection."));
  }
}

const keptFile = (uid) => fileStore("readonly", (s) => s.get(uid)).then((x) => x?.blob || null);

function dropFiles(uids) {
  for (const uid of uids) {
    const url = off.urls.get(uid);
    off.urls.delete(uid);
    if (url) setTimeout(() => URL.revokeObjectURL(url), 30000); // may still be on screen
  }
  return fileStore("readwrite", (s) => void uids.forEach((uid) => s.delete(uid))).catch(() => {});
}

// Files of entries that were removed from the queue (and not put back).
async function sweepFiles() {
  const wanted = new Set(queueAll().flatMap((x) => (x.files || []).map((f) => f.uid)));
  const all = await fileStore("readonly", (s) => s.getAll());
  const old = all.filter((x) => !wanted.has(x.uid) && Date.now() - x.at > 3600000).map((x) => x.uid);
  if (old.length) dropFiles(old);
}
sweepFiles().catch(() => {}); // no IndexedDB (some private windows): nothing was kept either

// ---------- what was seen last ----------

const SHARED_PATH = /^\/api\/(auth|children|people)\b/; // the same whichever child is shown
const keptKey = (path) => `/offline-data/${SHARED_PATH.test(path) ? 0 : state.child?.id || 0}${path}`;
const keptStore = () => (window.caches ? caches.open(KEPT).catch(() => null) : Promise.resolve(null));

function remember(path, value) {
  if (path === "/api/auth/state") {
    const who = String(value.me?.id ?? "");
    if (who !== localStorage.getItem("mc_kept_for")) forgetKept();
    localStorage.setItem("mc_kept_for", who);
    if (!who) return;
  }
  const key = keptKey(path);
  const text = JSON.stringify({ at: Date.now(), value });
  off.memory.set(key, text);
  keptStore().then((c) => c?.put(key, new Response(text))).catch(() => {}); // storage full: then not
}

async function recall(path) {
  const key = keptKey(path);
  const text = off.memory.get(key) || (await keptStore().then((c) => c?.match(key)).then((r) => r?.text()).catch(() => null));
  return text ? JSON.parse(text) : null;
}

// Another account signs in here: nothing of the last one may stay readable.
function forgetKept() {
  off.memory.clear();
  if (window.caches) caches.delete(KEPT).catch(() => {});
}

// ---------- requests ----------

async function api(path, opts = {}) {
  const method = opts.method || "GET";
  const local = path.match(/^\/api\/(events|health\/records|moments)\/offline-([0-9a-f]+)(\/restore)?$/);
  if (local) {
    const [, where, uid, restore] = local;
    while (off.sending === uid) await new Promise((r) => setTimeout(r, 200)); // it is on its way right now
    const item = restore ? off.removed[uid] : queueAll().find((x) => x.uid === uid);
    if (item) return changeQueued(item, method, opts.body && JSON.parse(opts.body), !!restore);
    if (!off.sent[uid]) throw new Error("404");
    path = `/api/${where}/${off.sent[uid]}${restore || ""}`;
  }

  const create = method === "POST" && { "/api/events": "event", "/api/health/records": "health", "/api/moments": "moment" }[path];
  const edit = method === "PUT" && path.match(/^\/api\/events\/(\d+)$/);
  const body = create || edit ? JSON.parse(opts.body) : null;
  const keepable = create === "event" || create === "moment" || (create === "health" && ["dose", "temperature"].includes(body.kind)) || !!edit;
  if (keepable && create) {
    body[create === "event" ? "client_uid" : "uid"] = newUid();
    opts = { ...opts, body: JSON.stringify({ ...body, files: undefined }) };
    // its photos couldn't be sent, so the moment waits with them
    if (body.files?.some((f) => !f.sent)) return queueNew(create, body);
  }
  // uploads aside, nothing here takes long; an entry must not hang on a bad connection
  const timeout = off.down ? 5000 : path === "/api/auth/state" || keepable ? 9000 : method === "GET" ? 20000 : undefined;
  try {
    const value = await apiFetch(path, { ...opts, timeout });
    if (method === "GET" && opts.keep !== false) remember(path, value); // not every page of a long list
    reached();
    return method === "GET" ? withMoments(path, value) : value;
  } catch (err) {
    if (!err.offline) throw err;
    lost();
    if (method === "GET") {
      const kept = await recallFor(path);
      if (kept) return kept;
      throw err;
    }
    if (!keepable || !state.me) throw new Error(t("No connection. This can't be saved right now."));
    return edit ? queueEdit(Number(edit[1]), body) : queueNew(create, body);
  }
}

async function recallFor(path) {
  const one = path.match(/^\/api\/status\/(.+)$/);
  if (one) return (await recallFor("/api/status"))?.find((s) => `${s.chore_type}` === decodeURIComponent(one[1])) || null;
  const event = path.match(/^\/api\/events\/(\d+)$/);
  if (event) {
    const fromCard = (await recallFor("/api/status"))?.find((s) => s.last_event?.id === Number(event[1]))?.last_event;
    return fromCard || withEdits((await recall(path))?.value) || null;
  }
  const kept = await recall(path);
  if (!kept) return null;
  if (path === "/api/status" || path === "/api/health") {
    off.seenAt = kept.at;
    renderOfflineBar();
  }
  if (path === "/api/status") return overlayStatus(kept.value);
  if (path === "/api/health") return overlayHealth(kept.value);
  return withMoments(path, kept.value);
}

function reached() {
  const back = off.down;
  off.down = false;
  if (back) renderOfflineBar();
  if (queued().some((x) => !x.error)) syncQueue();
}

function lost() {
  if (off.down) return;
  off.down = true;
  renderOfflineBar();
  if (hl.data) setTimeout(renderHomeHealth); // its medicines now say that others' doses may be missing
}

// ---------- recording without a connection ----------

const mineHere = () => queued().filter((x) => x.child === state.child?.id);

async function queueNew(kind, body) {
  const uid = body.client_uid || body.uid;
  const now = new Date().toISOString();
  if (kind === "event") body.timestamp ||= now;
  else if (kind === "health") body.at ||= now;
  if (kind === "health" && body.kind === "dose" && !body.confirm) checkDoseHere(body, await recallFor("/api/health"));
  const { files, ...rest } = body;
  const item = { uid, account: state.me.id, child: state.child.id, kind, body: rest, files, at: now };
  queuePut(item);
  toastKept();
  if (!off.down) setTimeout(syncQueue); // only the photos failed
  return shown(item);
}

const toastKept = () => setTimeout(() => toast(`📴 ${t("Kept on this phone until there is a connection")}`), 50); // after the caller's own "Saved"

// The server's check for a dose given too early, with what is known here.
function checkDoseHere(dose, health) {
  const med = health?.records.find((r) => r.uid === dose.parent_uid);
  if (!med) return;
  const others = health.records.filter((r) => r.kind === "dose" && r.parent_uid === dose.parent_uid);
  const at = +new Date(dose.at);
  const gap = (r) => Math.abs(new Date(r.at) - at);
  const refuse = (detail) => {
    throw Object.assign(new Error(detail.code), { detail });
  };
  const near = others.filter((r) => gap(r) < (med.data.every_hours || 0.5) * 3600000).sort((a, b) => gap(a) - gap(b))[0];
  if (near) refuse({ code: "dose_too_soon", at: near.at, person: near.person_name, every_hours: med.data.every_hours ?? null });
  const day = others.filter((r) => gap(r) < 86400000).length;
  if (med.data.max_24h && day >= med.data.max_24h) refuse({ code: "dose_over_limit", given: day, max_24h: med.data.max_24h });
}

async function queueEdit(id, body) {
  const before = queued().find((x) => x.kind === "edit" && x.id === id);
  const known = await recallFor(`/api/events/${id}`);
  const item = before
    ? { ...before, body: { ...before.body, ...body }, error: undefined }
    : { uid: newUid(), account: state.me.id, child: state.child.id, kind: "edit", id, body, base: known?.data || null, was: known, at: new Date().toISOString() };
  queuePut(item);
  toastKept();
  return { ...(known || { id }), ...item.body };
}

// Changing, deleting or looking at an entry that only exists here so far.
function changeQueued(item, method, body, restore) {
  if (restore) {
    delete off.removed[item.uid];
    queuePut(item);
  } else if (method === "DELETE") {
    off.removed[item.uid] = item;
    queueDrop(item.uid);
    return { ok: true };
  } else if (method === "PUT") {
    const { files, child_id, ...changes } = body;
    item = { ...item, body: { ...item.body, ...changes }, error: undefined, tries: 0 };
    if (files) item.files = files;
    if (child_id && item.kind === "moment") item.child = child_id;
    queuePut(item);
    reached_soon();
  }
  return shown(item);
}
const reached_soon = () => off.down || setTimeout(syncQueue, 0);

// A queued entry in the form the server would return it.
function shown(x) {
  const { body } = x;
  const id = LOCAL + x.uid;
  const common = { id, person_id: body.person_id ?? null, person_name: personName(body.person_id), notes: body.notes ?? null, created_at: x.at, updated_at: x.at, pending: true };
  if (x.kind === "health")
    return { ...common, uid: x.uid, kind: body.kind, parent_uid: body.parent_uid, name: null, date: isoDay(new Date(body.at)), end_date: null, at: body.at, data: body.data || {}, deleted_at: null, media: [] };
  if (x.kind === "moment") return { ...shownMoment(x), ...common };
  const ct = choreType(body.chore_type);
  const entries = ct?.fields.find((f) => f.type === "entries");
  const first = entries && (body.data?.[entries.name] || []).map((e) => e?.timestamp).filter(Boolean).sort()[0];
  return { ...common, chore_type: body.chore_type, child_id: x.child, timestamp: first || body.timestamp, data: body.data || {}, summary: `${ct?.icon || ""} ${t(ct?.label || body.chore_type)} · ${t("not sent yet")}` };
}

function shownMoment(x) {
  const { body } = x;
  const typical = body.catalog_key && typicalByKey()[body.catalog_key];
  const media = (body.media || []).map((uid) => {
    const f = (x.files || []).find((y) => y.uid === uid) || { uid, name: "", kind: "image", sent: true };
    const here = off.urls.get(uid);
    const base = `/api/media/${uid}`;
    const url = f.sent ? base : here || "";
    const preview = f.sent ? `${base}/thumb` : f.kind === "image" && here && !/\.hei[cf]$/i.test(f.name) ? here : null;
    return { uid, kind: f.kind, filename: f.name, url, view_url: f.sent ? `${base}/view` : url, thumb_url: preview, kept: !f.sent };
  });
  return {
    uid: x.uid, child_id: x.child, kind: typical ? "milestone" : body.kind || "memory", catalog_key: body.catalog_key || null,
    category: typical ? typical.category : body.category || null, occasion: body.occasion || null, title: body.title || null, story: body.story || null, place: body.place || null,
    date: body.date, time: body.time || null, date_precision: body.date_precision || "day", favorite: !!body.favorite, deleted_at: null, media,
  };
}

// Moments that wait are shown among the others, also while they are being sent.
async function withMoments(path, value) {
  if (!/^\/api\/(moments(\?limit=.*)?|milestones)$/.test(path)) return value;
  const mine = mineHere().filter((x) => x.kind === "moment");
  if (!mine.length) return value;
  if (path === "/api/milestones") {
    for (const x of mine) {
      const typical = value.typical.find((y) => y.key === x.body.catalog_key);
      if (typical && !typical.moment) typical.moment = shown(x);
    }
    return value;
  }
  for (const f of mine.flatMap((x) => x.files || [])) {
    if (f.sent || off.urls.has(f.uid)) continue;
    const blob = await keptFile(f.uid).catch(() => null);
    if (blob) off.urls.set(f.uid, URL.createObjectURL(blob));
  }
  const have = new Set(value.map((m) => m.uid)); // arrived, only the answer got lost
  const order = (m) => m.date + (m.time || "");
  return [...mine.filter((x) => !have.has(x.uid)).map(shown), ...value].sort((a, b) => order(b).localeCompare(order(a)));
}

function withEdits(event) {
  const x = event && queued().find((q) => q.kind === "edit" && q.id === event.id);
  return x ? { ...event, ...x.body, data: x.body.data || event.data } : event;
}

// ---------- showing what is queued ----------

function overlayStatus(list) {
  const now = Date.now();
  for (const s of list) {
    const ct = choreType(s.chore_type);
    const ends = ct?.has_start_end;
    s.extra = {}; // "asleep for", "awake for": counted by the server at the time
    if (s.last_event) s.last_event = withEdits(s.last_event);
    if (ends && s.last_event?.data.ended_at) s.open_event_id = null;
    for (const x of mineHere()) {
      if (x.kind !== "event" || x.body.chore_type !== s.chore_type) continue;
      const ev = shown(x);
      if (s.last_event && new Date(ev.timestamp) < new Date(s.last_event.timestamp)) continue;
      s.last_event = ev;
      s.active_session_event_id = ct?.session_window_minutes ? ev.id : null;
      s.open_event_id = ends && !ev.data.ended_at ? ev.id : null;
      s.next_due_overridden = false;
      // other schedules are worked out on the server; better nothing than a wrong time
      s.next_due = s.schedule?.mode === "interval" && s.schedule.interval_minutes ? new Date(+new Date(ev.timestamp) + s.schedule.interval_minutes * 60000).toISOString() : null;
      s.done_today = s.done_today || isoDay(new Date(ev.timestamp)) === todayIso();
    }
    if (s.active_session_event_id && s.last_event) {
      const stamps = [s.last_event.timestamp, ...Object.values(s.last_event.data).flatMap((v) => (Array.isArray(v) ? v.map((e) => e?.timestamp) : []))];
      const latest = Math.max(...stamps.filter(Boolean).map((x) => +new Date(x)));
      if (now - latest > (ct?.session_window_minutes || 0) * 60000) s.active_session_event_id = null;
    }
    s.overdue = !!s.next_due && new Date(s.next_due) < now;
  }
  return list;
}

function overlayHealth(data) {
  const mine = mineHere().filter((x) => x.kind === "health").map(shown);
  const at = (r) => r.at || "";
  return { ...data, today: todayIso(), records: [...mine, ...data.records].sort((a, b) => (a.at && b.at ? +new Date(at(b)) - +new Date(at(a)) : 0)) };
}

// ---------- sending ----------

function syncQueue() {
  off.syncing ||= (navigator.locks ? navigator.locks.request("mc_queue", sendQueue) : sendQueue())
    .then((done) => {
      off.syncing = null;
      if (!done) return;
      toast(`✓ ${fill("Entries sent: {n}", { n: done })}`);
      refreshCurrentView();
      if (state.tab !== "health") loadHealth();
      if (state.tab !== "story" && state.tab !== "milestones") loadHomeExtras();
    })
    .catch(() => (off.syncing = off.sending = null));
  return off.syncing;
}

async function sendQueue() {
  let done = 0;
  const answered = () => {
    off.down = false; // the bar is redrawn with every change of the queue
  };
  const tried = new Set();
  // what is small first; looked up each time, as entries may change meanwhile
  const next = () => queued().filter((q) => !q.error && !tried.has(q.uid)).sort((a, b) => (a.kind === "moment") - (b.kind === "moment"))[0];
  for (let x = next(); x; x = next()) {
    tried.add(x.uid);
    off.sending = x.uid;
    const post = (path) => apiFetch(path, { method: "POST", body: JSON.stringify(x.kind === "health" ? { ...x.body, confirm: true } : x.body), child: x.child, timeout: 15000 });
    try {
      // a dose that was given was given, whatever others have recorded since
      const saved = x.kind === "edit" ? await sendEdit(x) : x.kind === "moment" ? await sendMoment(x, post) : await post(x.kind === "event" ? "/api/events" : "/api/health/records");
      if (x.kind !== "edit") off.sent[x.uid] = saved.id;
      answered();
      queueDrop(x.uid);
      done++;
    } catch (err) {
      if (!queueAll().some((q) => q.uid === x.uid)) continue; // another tab has sent it
      if (err.offline) {
        // a file that never gets through (too big for a proxy?) must not be tried forever
        const reachable = err.file && (await apiFetch("/api/people", { timeout: 9000 }).then(() => true, () => false));
        if (reachable) {
          const tries = (x.tries || 0) + 1;
          queuePut({ ...x, tries, error: tries < 3 ? undefined : t("Could not upload") });
          continue;
        }
        lost();
        break;
      }
      answered();
      if (err.status === 401 || err.status === 429) break; // after signing in again
      queuePut({ ...x, error: err.message });
    }
  }
  off.sending = null;
  return done;
}

// First its photos, then the moment itself.
async function sendMoment(x, post) {
  const waiting = (x.files || []).filter((f) => !f.sent && (x.body.media || []).includes(f.uid));
  for (const f of waiting) {
    const arrived = await apiFetch(`/api/media/${f.uid}/info`, { timeout: 15000 }).catch((err) => {
      if (err.status === 404) return null;
      throw err;
    });
    const blob = (!arrived || (f.kind === "video" && !arrived.thumb_url)) && (await keptFile(f.uid));
    if (!arrived) {
      if (!blob) throw new Error(`${t("This file is no longer on the phone")}: ${f.name}`);
      await sendFile({ uid: f.uid, name: f.name, file: blob }).catch((err) => {
        throw err.offline ? err : Object.assign(err, { message: `${f.name}: ${err.message}` });
      });
    }
    if (blob && f.kind === "video") await uploadPoster({ uid: f.uid, file: blob }).catch(() => null);
  }
  const saved = await post("/api/moments").catch(async (err) => {
    // someone else recorded the same milestone: keep this one as a memory
    if (err.status !== 409 || !x.body.catalog_key) throw err;
    mc.miles ||= await apiFetch("/api/milestones", { child: x.child, timeout: 15000 }); // right after opening the app
    const typical = typicalByKey()[x.body.catalog_key];
    x.body = { ...x.body, catalog_key: null, kind: "memory", title: typical ? typicalTitle(typical) : x.body.catalog_key };
    return apiFetch("/api/moments", { method: "POST", body: JSON.stringify(x.body), child: x.child, timeout: 15000 });
  });
  if (waiting.length) dropFiles(waiting.map((f) => f.uid));
  return saved;
}

// Somebody may have changed the same entry meanwhile: only what was changed
// here is applied to how it is now.
async function sendEdit(x) {
  let fresh;
  try {
    fresh = await apiFetch(`/api/events/${x.id}`, { child: x.child, timeout: 15000 });
  } catch (err) {
    throw err.status === 404 ? Object.assign(new Error(t("This entry was deleted in the meantime")), { status: 404 }) : err;
  }
  const body = { ...x.body };
  if (body.data && x.base) body.data = mergeData(x.base, body.data, fresh.data);
  return apiFetch(`/api/events/${x.id}`, { method: "PUT", body: JSON.stringify(body), child: x.child, timeout: 15000 });
}

function mergeData(base, mine, now) {
  const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
  const out = { ...now };
  for (const key of new Set([...Object.keys(base), ...Object.keys(mine)])) {
    if (same(base[key], mine[key])) continue;
    if (Array.isArray(mine[key]) && Array.isArray(now[key]) && !same(base[key], now[key])) {
      // both sides added steps to the same feeding
      const known = (base[key] || []).concat(now[key]);
      out[key] = [...now[key], ...mine[key].filter((e) => !known.some((k) => same(k, e)))].sort((a, b) => String(a?.timestamp || "").localeCompare(String(b?.timestamp || "")));
    } else if (mine[key] === undefined) delete out[key];
    else out[key] = mine[key];
  }
  return out;
}

// ---------- the bar at the top ----------

function renderOfflineBar() {
  const bar = document.getElementById("offline-bar");
  const mine = queued();
  const failedOnes = mine.filter((x) => x.error).length;
  const waiting = mine.length - failedOnes;
  bar.classList.toggle("hidden", !off.down && !mine.length);
  bar.classList.toggle("bad", !!failedOnes);
  const text = [
    off.down && (off.seenAt ? fill("No connection - showing what was known at {time}.", { time: hTime(new Date(off.seenAt).toISOString()) }) : t("No connection.")),
    off.down && !waiting && canEdit() && t("New entries are kept on this phone."),
    waiting && fill("Waiting to be sent: {n}", { n: waiting }),
    failedOnes && fill("Could not be sent: {n}", { n: failedOnes }),
  ].filter(Boolean);
  bar.innerHTML = `<span>${off.down ? "📴 " : ""}${esc(text.join(" "))}</span>${mine.length ? `<button type="button" class="link-btn">${t("Show")}</button>` : ""}`;
  bar.querySelector("button")?.addEventListener("click", showQueue);
}

function queueTitle(x) {
  const r = x.kind === "edit" ? { ...x.was, ...x.body, chore_type: x.was?.chore_type } : shown(x);
  const when = new Date(r.at || r.timestamp || x.at).toLocaleString(locale(), { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
  const child = state.children.length > 1 ? state.children.find((c) => c.id === x.child) : null;
  let what;
  if (x.kind === "moment") {
    const files = (x.body.media || []).length;
    const title = momentTitle(r) || (r.story || "").slice(0, 60);
    return [`${momentIcon(r)} ${title}`.trim(), dateText(r), files && nFiles(files), child && childName(child)].filter(Boolean).join(" · ");
  }
  if (x.kind === "health") {
    const parent = hl.data?.records.find((p) => p.uid === x.body.parent_uid)?.name;
    what = [HEALTH_KINDS[x.body.kind].icon, parent, x.body.kind === "temperature" ? celsius(x.body) : x.body.data?.amount].filter(Boolean).join(" ");
  } else {
    const ct = choreType(r.chore_type);
    what = `${ct?.icon || ""} ${t(ct?.label || "")}${x.kind === "edit" ? ` (${t("change")})` : ""}`;
  }
  return [what, when, child && childName(child)].filter(Boolean).join(" · ");
}

async function showQueue() {
  const rows = queued().map(
    (x) => `<div class="deleted-row"><span>${esc(queueTitle(x))}${x.error ? `<small class="bad">${esc(x.error)}</small>` : ""}</span><button type="button" class="btn secondary" data-unqueue="${x.uid}">${t("Remove")}</button></div>`
  );
  const asked = askModal(t("Kept on this phone"), `${t("They are sent by themselves as soon as the server can be reached.")}${rows.join("")}`, [
    { label: t("Try again now"), value: true, primary: true },
    { label: t("Close"), value: false },
  ]);
  onAll(document.getElementById("ask-modal-body"), "[data-unqueue]", (b) => {
    queueDrop(b.dataset.unqueue);
    b.closest(".deleted-row").remove();
    refreshCurrentView();
  });
  if (!(await asked)) return;
  queueSave(queueAll().map((x) => (x.account === state.me.id ? { ...x, error: undefined } : x)));
  refreshCurrentView(); // finds out whether the server answers, and then sends
}

// Looks again on its own: the phone says "online" for any network, also one
// from which the server can't be reached.
async function lookAgain() {
  if (!state.me || document.hidden || !(off.down || queued().some((x) => !x.error))) return;
  const was = off.down;
  await api("/api/people").catch(() => {}); // on an answer, reached() sends what is waiting
  if (was && !off.down && !queued().length) refreshCurrentView();
}
window.addEventListener("online", lookAgain);
document.addEventListener("visibilitychange", lookAgain);
setInterval(lookAgain, 20000);
