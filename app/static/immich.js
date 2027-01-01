// Photos from Immich: connecting it in Settings, and a picker that links
// photos to a moment or health record. The originals stay in Immich
// (app/immich.py), so nothing is stored twice.

Object.assign(I18N.uk, {
  "From Immich": "З Immich",
  "Import from Immich": "Імпорт з Immich",
  "Photos from Immich are linked, not copied: the originals stay there and only a small preview is kept here.": "Фото з Immich не копіюються: оригінали залишаються там, а тут зберігається лише невеликий перегляд.",
  "Address of Immich": "Адреса Immich",
  "The address you open Immich with. \"localhost\" won't work from inside a container: use the server's network address.": "Адреса, за якою ви відкриваєте Immich. «localhost» не працює з контейнера: вкажіть мережеву адресу сервера.",
  "An admin has to enter the address of Immich first": "Спершу адміністратор має ввести адресу Immich",
  "Changing the address disconnects everybody. Continue?": "Зміна адреси від'єднає всіх. Продовжити?",
  "Your Immich API key": "Ваш API-ключ Immich",
  "Create it in Immich under Account settings → API keys, with these permissions:": "Створіть його в Immich: Налаштування облікового запису → API-ключі, з такими дозволами:",
  "Only you can browse your library. What you add to a moment is visible to the whole family.": "Вашу бібліотеку можете переглядати лише ви. Додане до моменту бачить уся родина.",
  "Connect": "Під'єднати",
  "Disconnect": "Від'єднати",
  "Connected": "Під'єднано",
  "not connected": "не під'єднано",
  "Connected. Missing permissions:": "Під'єднано. Бракує дозволів:",
  "opening originals": "відкривати оригінали",
  "albums": "альбоми",
  "people in photos": "люди на фото",
  "Disconnect? Photos already added keep their preview, but the original opens only if someone else's key can reach it.": "Від'єднати? Додані фото збережуть перегляд, але оригінал відкриється, лише якщо до нього має доступ чийсь інший ключ.",
  "Own certificate authority": "Власний центр сертифікації",
  "Root certificate": "Кореневий сертифікат",
  "If your certificates come from your own authority (Caddy, mkcert, step-ca, …), choose its root certificate. Renewed ones are then accepted without asking.": "Якщо ваші сертифікати видає власний центр (Caddy, mkcert, step-ca, …), виберіть його кореневий сертифікат. Тоді оновлені прийматимуться без запитань.",
  "Remove this authority? Immich may then ask to confirm its certificate.": "Вилучити цей центр? Тоді, можливо, доведеться підтвердити сертифікат Immich.",
  "This is not the certificate of an authority. Choose its root certificate, e.g. root.crt or rootCA.pem.": "Це не сертифікат центру сертифікації. Виберіть його кореневий сертифікат, напр. root.crt або rootCA.pem.",
  "The certificate of Immich is from your authority, but made out to another address. Enter the address it is made out to.": "Сертифікат Immich видав ваш центр, але для іншої адреси. Введіть адресу, для якої його видано.",
  "The certificate of Immich was not issued by this authority.": "Сертифікат Immich видав не цей центр.",
  "Self-signed certificate": "Самопідписаний сертифікат",
  "The certificate has changed": "Сертифікат змінився",
  "Trust this certificate": "Довіряти цьому сертифікату",
  "No known authority vouches for the certificate of this server. That is normal for one you made yourself.": "Жоден відомий центр не підтверджує сертифікат цього сервера. Це нормально, якщо ви створили його самі.",
  "Immich now shows another certificate than the one confirmed before. That is normal if it was renewed; if nobody did, don't continue.": "Immich тепер показує інший сертифікат, ніж підтверджений раніше. Це нормально, якщо його оновили; якщо ні, не продовжуйте.",
  "Compare its SHA-256 fingerprint with the one your browser shows for Immich (click the lock or warning next to the address):": "Порівняйте його відбиток SHA-256 з тим, який показує браузер для Immich (натисніть замок або попередження біля адреси):",
  "From then on, MyChild accepts only this certificate.": "Після цього MyChild прийматиме лише цей сертифікат.",
  "Confirmed certificate (SHA-256):": "Підтверджений сертифікат (SHA-256):",
  "The certificate changed just now. Nothing was saved.": "Сертифікат щойно змінився. Нічого не збережено.",
  "The certificate of Immich is not trusted or has changed. An admin has to check it: press Save in Settings → Immich.": "Сертифікат Immich не є довіреним або змінився. Адміністратор має перевірити його: Налаштування → Immich → Зберегти.",
  "No secure connection is possible at this address. Does it start with http:// instead?": "За цією адресою немає захищеного з'єднання. Можливо, вона починається з http://?",
  "All albums": "Усі альбоми",
  "Everyone": "Усі люди",
  "Album": "Альбом",
  "Person": "Людина",
  "From day": "Від дати",
  "To day": "До дати",
  "Clear dates": "Без дат",
  "Load more": "Показати ще",
  "Select all shown": "Вибрати всі показані",
  "Select none": "Зняти вибір",
  "Add: {n}": "Додати: {n}",
  "Nothing found.": "Нічого не знайдено.",
  "already here": "вже є",
  "Immich can't be reached": "Не вдається зв'язатися з Immich",
  "Connect Immich in Settings first": "Спершу під'єднайте Immich у налаштуваннях",
  "There is no Immich at this address": "За цією адресою немає Immich",
  "Immich answered with an error": "Immich відповів помилкою",
  "Not found in Immich": "Не знайдено в Immich",
  "The Immich API key lacks the permission": "API-ключу Immich бракує дозволу",
  "This is not an API key": "Це не API-ключ",
  "Immich has no preview of this file yet": "Immich ще не має перегляду цього файлу",
  "Immich doesn't accept the API key. Create a new one there and enter it in Settings.": "Immich не приймає API-ключ. Створіть там новий і введіть його в налаштуваннях.",
  "This address leads to another one. Enter the address Immich itself shows in the browser.": "Ця адреса веде на іншу. Введіть адресу, яку показує браузер у самому Immich.",
  "Enter the address you open Immich with, e.g. http://192.168.1.10:2283": "Введіть адресу, за якою відкриваєте Immich, напр. http://192.168.1.10:2283",
});

const IMMICH_PERMISSIONS = { "asset.download": "opening originals", "album.read": "albums", "person.read": "people in photos" };
const immich = { url: null, connected: false, asked: null, albums: null, people: null, pick: null };

// Asked once per visit; the buttons appear only for who has connected it.
function loadImmich(again = false) {
  if (again) immich.asked = null;
  immich.asked ||= api("/api/immich").then(
    (s) => Object.assign(immich, s),
    () => (immich.asked = null)
  );
  return immich.asked;
}

// ---------- Settings ----------

async function loadImmichSettings() {
  await loadImmich(true);
  const box = $("immich-box");
  const admin = state.me.role === "admin";
  box.innerHTML = `<p class="push-note">${t("Photos from Immich are linked, not copied: the originals stay there and only a small preview is kept here.")}</p>
    ${
      admin
        ? `<form class="account-form" id="immich-url-form"><label>${t("Address of Immich")}<input type="text" inputmode="url" autocapitalize="none" spellcheck="false" maxlength="300" name="url" value="${esc(immich.url || "")}" placeholder="http://192.168.1.10:2283"></label>
      <div class="field-help">${t('The address you open Immich with. "localhost" won\'t work from inside a container: use the server\'s network address.')}</div>
      ${immich.certificate ? `<div class="field-help">🔒 ${t("Confirmed certificate (SHA-256):")} <code class="imm-cert">${fingerprint(immich.certificate)}</code></div>` : ""}
      <details ${immich.authority ? "open" : ""}><summary>${t("Own certificate authority")}</summary>
        <div class="field-help">${t("If your certificates come from your own authority (Caddy, mkcert, step-ca, …), choose its root certificate. Renewed ones are then accepted without asking.")}</div>
        ${immich.authority ? `<div class="token-row"><div>🔒 ${esc(immich.authority)}</div><button type="button" class="btn secondary" id="immich-ca-off">${t("Remove")}</button></div>` : ""}
        <input type="file" id="immich-ca" accept=".pem,.crt,.cer,.der,application/x-x509-ca-cert" aria-label="${t("Root certificate")}"></details>
      <button type="submit" class="btn secondary">${t("Save")}</button></form>`
        : immich.url
          ? ""
          : `<p class="push-note">${t("An admin has to enter the address of Immich first")}</p>`
    }
    ${
      !immich.url
        ? ""
        : immich.connected
          ? `<div class="token-row"><div>✓ ${t("Connected")}<small>${esc(immich.url)}</small></div><button type="button" class="btn secondary" id="immich-off">${t("Disconnect")}</button></div>`
          : `<form class="account-form" id="immich-key-form"><label>${t("Your Immich API key")}<input type="password" name="key" autocomplete="off" maxlength="300" required></label>
      <div class="field-help">${t("Create it in Immich under Account settings → API keys, with these permissions:")} <b>asset.read, asset.view, asset.download, album.read, person.read</b>.
        ${t("Only you can browse your library. What you add to a moment is visible to the whole family.")}</div>
      <button type="submit" class="btn">${t("Connect")}</button></form>`
    }`;
  const submit = (id, work) => {
    const form = $(id);
    if (!form) return;
    form.onsubmit = async (e) => {
      e.preventDefault();
      const button = form.querySelector("[type=submit]");
      button.disabled = true;
      try {
        await work(form);
      } catch (err) {
        failed(err);
      }
      button.disabled = false;
    };
  };
  const put = (what, body) => api(`/api/immich/${what}`, { method: "PUT", body: JSON.stringify(body) });
  submit("immich-url-form", async (form) => {
    const url = form.url.value.trim();
    if (immich.url && url !== immich.url && !confirm(t("Changing the address disconnects everybody. Continue?"))) return;
    const file = $("immich-ca").files[0];
    const ca = file ? { ca: await readCertificate(file) } : {};
    const { untrusted, changed } = await put("url", { url, ...ca });
    if (untrusted) {
      const yes = await askModal(t(changed ? "The certificate has changed" : "Self-signed certificate"), certificateText(untrusted, changed), [
        { label: t("Trust this certificate"), value: true },
        { label: t("Cancel"), value: false, primary: true },
      ]);
      if (!yes) return;
      const again = await put("url", { url, fingerprint: untrusted });
      if (again.untrusted) throw new Error(t("The certificate changed just now. Nothing was saved."));
    }
    toast("Saved");
    await loadImmichSettings();
  });
  if ($("immich-ca-off"))
    $("immich-ca-off").onclick = async () => {
      if (!confirm(t("Remove this authority? Immich may then ask to confirm its certificate."))) return;
      const { untrusted } = await put("url", { url: immich.url, ca: "" }).catch((err) => (failed(err), {}));
      if (untrusted) {
        // it was needed: confirm the current certificate instead, or keep things as they are
        const yes = await askModal(t("Self-signed certificate"), certificateText(untrusted, false), [
          { label: t("Trust this certificate"), value: true },
          { label: t("Cancel"), value: false, primary: true },
        ]);
        if (yes) await put("url", { url: immich.url, ca: "", fingerprint: untrusted }).catch(failed);
      }
      await loadImmichSettings();
    };
  submit("immich-key-form", async (form) => {
    const { missing } = await put("key", { key: form.key.value });
    toast(missing.length ? `${t("Connected. Missing permissions:")} ${missing.map((p) => `${p} (${t(IMMICH_PERMISSIONS[p])})`).join(", ")}` : `✓ ${t("Connected")}`);
    Object.assign(immich, { albums: null, people: null });
    await loadImmichSettings();
  });
  if ($("immich-off"))
    $("immich-off").onclick = async () => {
      if (!confirm(t("Disconnect? Photos already added keep their preview, but the original opens only if someone else's key can reach it."))) return;
      await put("key", { key: "" }).catch(failed);
      Object.assign(immich, { albums: null, people: null });
      await loadImmichSettings();
    };
}

// PEM is text, DER is the same in binary. Only certificates leave this device,
// even if the file holds the private key too.
async function readCertificate(file) {
  if (file.size > 150000) throw new Error(t("This is not the certificate of an authority. Choose its root certificate, e.g. root.crt or rootCA.pem."));
  const bytes = new Uint8Array(await file.arrayBuffer());
  const text = new TextDecoder("latin1").decode(bytes);
  if (text.includes("-----BEGIN")) return (text.match(/-----BEGIN CERTIFICATE-----[^-]+-----END CERTIFICATE-----/g) || ["-"]).join("\n");
  const b64 = btoa(Array.from(bytes, (b) => String.fromCharCode(b)).join(""));
  return `-----BEGIN CERTIFICATE-----\n${b64.match(/.{1,64}/g)?.join("\n") || ""}\n-----END CERTIFICATE-----`;
}

const fingerprint = (hex) => hex.toUpperCase().match(/../g).join(":");
const certificateText = (hex, changed) =>
  `${t(changed ? "Immich now shows another certificate than the one confirmed before. That is normal if it was renewed; if nobody did, don't continue." : "No known authority vouches for the certificate of this server. That is normal for one you made yourself.")}<br><br>
   ${t("Compare its SHA-256 fingerprint with the one your browser shows for Immich (click the lock or warning next to the address):")}<br><code class="imm-cert">${fingerprint(hex)}</code><br><br>
   ${t("From then on, MyChild accepts only this certificate.")}`;

// ---------- the picker ----------

// A play symbol and the length, so a video can't be taken for a photo.
const videoLength = (s) => [...(s >= 3600 ? [Math.floor(s / 3600), String(Math.floor((s % 3600) / 60)).padStart(2, "0")] : [Math.floor(s / 60)]), String(s % 60).padStart(2, "0")].join(":");
const videoMark = (x) => (x.kind === "video" ? `<span class="tile-play" aria-hidden="true">▶</span>${x.seconds ? `<i>${videoLength(x.seconds)}</i>` : ""}` : "");

const immichThumb = (id) => `/api/immich/assets/${id}/thumb`;

// Resolves to the chosen [{id, kind, filename, taken_at}], or [] when closed.
function pickFromImmich({ since = "", until = "" } = {}) {
  return new Promise((resolve) => {
    const p = (immich.pick = { chosen: new Map(), items: [], next: 1, request: 0, since, until, album: "", person: "", resolve, from: document.activeElement });
    $("immich-modal-backdrop").classList.remove("hidden");
    const bar = $("immich-filters");
    bar.innerHTML = `<div class="imm-row"><select id="imm-album" aria-label="${t("Album")}"><option value="">${t("All albums")}</option></select>
        <select id="imm-person" aria-label="${t("Person")}"><option value="">${t("Everyone")}</option></select></div>
      <div class="imm-row"><input type="date" id="imm-since" value="${since}" max="${todayIso()}" aria-label="${t("From day")}"><span>–</span><input type="date" id="imm-until" value="${until}" max="${todayIso()}" aria-label="${t("To day")}">
        <button type="button" class="link-btn" id="imm-clear">${t("Clear dates")}</button></div>`;
    const filter = (key) => (e) => {
      p[key] = e.target.value;
      searchImmich(true);
    };
    $("imm-album").onchange = filter("album");
    $("imm-person").onchange = filter("person");
    $("imm-since").onchange = filter("since");
    $("imm-until").onchange = filter("until");
    $("imm-clear").onclick = () => {
      $("imm-since").value = $("imm-until").value = p.since = p.until = "";
      searchImmich(true);
    };
    const fillSelect = (id, rows, label) => {
      if (immich.pick === p) $(id).insertAdjacentHTML("beforeend", rows.map((r) => `<option value="${r.id}">${esc(label(r))}</option>`).join(""));
      if (!rows.length) $(id).classList.add("hidden");
    };
    const list = async (what) => (immich[what] ||= await api(`/api/immich/${what}`).catch(() => null)) || []; // without the permission: no such filter
    list("albums").then((rows) => fillSelect("imm-album", rows, (a) => `${a.name} (${a.count})`));
    list("people").then((rows) => fillSelect("imm-person", rows, (x) => x.name));
    $("immich-modal-close").focus();
    searchImmich(true);
  });
}

async function searchImmich(fresh) {
  const p = immich.pick;
  const mine = ++p.request;
  if (fresh) Object.assign(p, { items: [], next: 1 });
  const grid = $("immich-grid");
  if (fresh) grid.innerHTML = `<p class="muted-note" role="status">${t("Loading…")}</p>`;
  const query = new URLSearchParams(Object.entries({ page: p.next, album: p.album, person: p.person, since: p.since, until: p.until }).filter(([, v]) => v));
  try {
    const found = await api(`/api/immich/assets?${query}`);
    if (immich.pick !== p || mine !== p.request) return;
    const have = new Set(p.items.map((x) => x.id));
    p.items.push(...found.items.filter((x) => !have.has(x.id)));
    p.next = found.next;
  } catch (err) {
    if (immich.pick !== p || mine !== p.request) return;
    grid.innerHTML = `<p class="field-help bad">${esc(err.message)}</p>`;
    return syncImmich();
  }
  renderImmichGrid();
}

function renderImmichGrid() {
  const p = immich.pick;
  const grid = $("immich-grid");
  let month = null;
  const html = p.items.map((x, i) => {
    const m = (x.taken_at || "").slice(0, 7);
    const head = m !== month ? `<h3>${esc(m ? parseDay(`${m}-01`).toLocaleDateString(locale(), { month: "long", year: "numeric" }) : t("Date unknown"))}</h3>` : "";
    month = m;
    const label = [t(x.kind === "video" ? "Video" : "Photo"), x.filename, x.taken_at && hDay(x.taken_at.slice(0, 10)), x.here && t("already here")].filter(Boolean).join(", ");
    return `${head}<button type="button" class="imm-tile" data-i="${i}" aria-pressed="${p.chosen.has(x.id)}" aria-label="${esc(label)}" title="${esc(label)}">
      <img src="${immichThumb(x.id)}" alt="" loading="lazy" decoding="async">${videoMark(x)}${x.here ? `<small>${t("already here")}</small>` : ""}</button>`;
  });
  grid.innerHTML = p.items.length || p.next ? html.join("") : `<p class="muted-note">${t("Nothing found.")}</p>`;
  if (p.next) {
    grid.insertAdjacentHTML("beforeend", `<button type="button" class="btn secondary imm-more">${t("Load more")}</button>`);
    grid.querySelector(".imm-more").onclick = (e) => {
      e.target.disabled = true;
      searchImmich(false);
    };
  }
  onAll(grid, "[data-i]", (b) => {
    const x = p.items[b.dataset.i];
    if (!p.chosen.delete(x.id)) p.chosen.set(x.id, x);
    b.setAttribute("aria-pressed", p.chosen.has(x.id));
    syncImmich();
  });
  syncImmich();
}

function syncImmich() {
  const p = immich.pick;
  const open = p.items.filter((x) => !x.here && !p.chosen.has(x.id));
  $("immich-add").textContent = fill("Add: {n}", { n: p.chosen.size });
  $("immich-add").disabled = !p.chosen.size;
  $("immich-all").textContent = t(open.length ? "Select all shown" : "Select none");
  $("immich-all").disabled = !open.length && !p.chosen.size;
  $("immich-all").onclick = () => {
    if (open.length) open.forEach((x) => p.chosen.set(x.id, x));
    else p.chosen.clear();
    const scroll = $("immich-grid").scrollTop;
    renderImmichGrid();
    $("immich-grid").scrollTop = scroll;
  };
}

function closeImmich(chosen = []) {
  const p = immich.pick;
  if (!p) return;
  immich.pick = null;
  $("immich-modal-backdrop").classList.add("hidden");
  $("immich-grid").innerHTML = "";
  p.from?.focus?.();
  p.resolve(chosen);
}

$("immich-add").addEventListener("click", () => closeImmich([...immich.pick.chosen.values()]));
$("immich-modal-close").addEventListener("click", () => closeImmich());
document.addEventListener(
  "keydown",
  (e) => {
    if (e.key !== "Escape" || !immich.pick) return;
    e.stopImmediatePropagation(); // the form underneath stays open
    closeImmich();
  },
  true
);

// ---------- using what was picked ----------

// Like sendFile() for an upload, but only tells the server which one it is.
const linkImmich = (f) => api("/api/immich/link", { method: "POST", body: JSON.stringify({ id: f.immich, uid: f.uid }) });

async function addFromImmich() {
  const d = draft;
  // an older moment: most likely the photos of that day are wanted
  const date = d.pre === "mf" && $("mf-precision").value === "day" ? $("mf-date").value : "";
  const near = date && date !== todayIso() ? { since: date, until: date } : {};
  const chosen = await pickFromImmich(near);
  if (d !== draft || !chosen.length) return;
  addFiles(chosen.map((x) => ({ name: x.filename, type: x.kind === "video" ? "video/mp4" : "image/jpeg", immich: x.id })));
}

async function importFromImmich() {
  const chosen = await pickFromImmich();
  if (chosen.length) startImport([], chosen);
}
