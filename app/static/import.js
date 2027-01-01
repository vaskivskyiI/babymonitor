// Many old photos and videos at once: sorted into days by the date they were
// taken, checked by the user, then uploaded as one moment per day. Dates are
// read here, before anything is sent. Every day is saved as soon as its files
// are up, so an interruption loses nothing, and choosing the same files again
// skips what is here already.

Object.assign(I18N.uk, {
  "Import photos": "Імпорт фото",
  "Import photos for {name}": "Імпорт фото: {name}",
  "Reading the dates… {n} of {all}": "Читаємо дати… {n} з {all}",
  "Photos and videos: {n}, days: {days}.": "Фото й відео: {n}, днів: {days}.",
  "Already here, left out: {n}.": "Вже є, пропущено: {n}.",
  "Not a photo or video, left out: {n}.": "Не фото й не відео, пропущено: {n}.",
  "Everything you chose is already here.": "Усе вибране вже тут.",
  "There is no photo or video among these files.": "Серед цих файлів немає фото чи відео.",
  "Each day becomes one moment. Check the dates, add a title if you like, and untick what you don't want.": "Кожен день стане одним моментом. Перевірте дати, за бажання додайте назву та зніміть позначку з зайвого.",
  "These photos have no date in them; this is the date of the file, which can be wrong.": "У цих фото немає дати зйомки; це дата файлу, вона може бути хибною.",
  "No date found. Enter one, or leave it empty to save them as \"date unknown\".": "Дату не знайдено. Введіть її або залиште порожньою, щоб зберегти як «дата невідома».",
  "Title (optional)": "Назва (необов'язково)",
  "Include this day": "Додати цей день",
  "Leave this one out": "Не додавати це",
  "Save moments: {n}": "Зберегти моменти: {n}",
  "Uploading {n} of {all}…": "Завантаження {n} з {all}…",
  "Stop": "Зупинити",
  "Continue": "Продовжити",
  "Keep this page open until it is done.": "Не закривайте сторінку до завершення.",
  "The connection was lost. What is saved stays saved - continue when it is back.": "Зв'язок втрачено. Збережене залишиться – продовжте, коли зв'язок відновиться.",
  "Stopped. What is saved stays saved.": "Зупинено. Збережене залишиться.",
  "Saved moments: {n}, photos and videos: {files}.": "Збережено моментів: {n}, фото й відео: {files}.",
  "Could not be added:": "Не вдалося додати:",
  "Stop importing? The days already saved stay.": "Припинити імпорт? Уже збережені дні залишаться.",
  "saved": "збережено",
  "The date is in the future": "Дата в майбутньому",
});

const imp = { groups: [], running: false, stop: false, child: null, note: "", saved: 0, savedFiles: 0, failed: [] };

// ---------- when was it taken? ----------

const TIFF_DATE = /^((?:19|20)\d\d):(\d\d):(\d\d) \d\d:\d\d/;
const realDay = (y, m, d) => {
  const day = new Date(Number(y), Number(m) - 1, Number(d));
  return day.getMonth() === Number(m) - 1 && day.getDate() === Number(d) ? isoDay(day) : null;
};

// The camera's date (EXIF), wherever in the file its block starts - in a JPEG
// near the beginning, in an iPhone's HEIC anywhere.
function exifDay(buffer) {
  const bytes = new Uint8Array(buffer);
  const view = new DataView(buffer);
  for (let i = bytes.indexOf(0x45); i >= 0 && i < bytes.length - 20; i = bytes.indexOf(0x45, i + 1)) {
    if (bytes[i + 1] !== 0x78 || bytes[i + 2] !== 0x69 || bytes[i + 3] !== 0x66 || bytes[i + 4] || bytes[i + 5]) continue; // "Exif\0\0"
    try {
      const day = tiffDay(view, i + 6);
      if (day) return day;
    } catch (err) {
      // cut off or damaged: look further
    }
  }
  return null;
}

function tiffDay(view, base) {
  const little = view.getUint16(base) === 0x4949;
  if (!little && view.getUint16(base) !== 0x4d4d) return null;
  const u16 = (o) => view.getUint16(base + o, little);
  const u32 = (o) => view.getUint32(base + o, little);
  const find = (dir, tag) => {
    for (let n = u16(dir), i = 0; i < n; i++) if (u16(dir + 2 + i * 12) === tag) return u32(dir + 2 + i * 12 + 8);
    return null;
  };
  const day = (offset) => {
    if (!offset) return null;
    let s = "";
    for (let i = 0; i < 19; i++) s += String.fromCharCode(view.getUint8(base + offset + i));
    const m = s.match(TIFF_DATE);
    return m && realDay(m[1], m[2], m[3]);
  };
  const main = u32(4);
  const exif = find(main, 0x8769);
  return (exif && day(find(exif, 0x9003))) || day(find(main, 0x0132)); // taken, else last changed
}

// MP4 and MOV: the creation time in moov > mvhd, in seconds since 1904.
async function videoDay(file) {
  for (let pos = 0, i = 0; pos + 16 <= file.size && i < 50; i++) {
    const head = new DataView(await file.slice(pos, pos + 16).arrayBuffer());
    const type = head.getUint32(4);
    let size = head.getUint32(0);
    const start = pos + (size === 1 ? 16 : 8);
    if (size === 1) size = head.getUint32(8) * 2 ** 32 + head.getUint32(12);
    if (type === 0x6d6f6f76) {
      const v = new DataView(await file.slice(start, start + 24).arrayBuffer());
      if (v.getUint32(4) !== 0x6d766864) return null;
      const seconds = v.getUint8(8) === 1 ? v.getUint32(12) * 2 ** 32 + v.getUint32(16) : v.getUint32(12);
      const at = new Date((seconds - 2082844800) * 1000);
      return at.getFullYear() >= 1990 ? isoDay(at) : null; // 0: the camera didn't know
    }
    if (size < 8) return null;
    pos += size;
  }
  return null;
}

// IMG_20240503_101112.jpg, IMG-20240503-WA0001.jpg, 2024-05-03 10.11.12.jpg
function nameDay(name) {
  const m = name.match(/(?:^|\D)((?:19|20)\d\d)([-_.]?)(0[1-9]|1[0-2])\2([0-2]\d|3[01])(?:\d{6})?(?!\d)/);
  return m && realDay(m[1], m[3], m[4]);
}

async function takenOn(file) {
  let day = null;
  try {
    if (isVideo(file)) day = await videoDay(file);
    else {
      day = exifDay(await file.slice(0, 262144).arrayBuffer());
      if (!day && /\.(heic|heif|avif)$/i.test(file.name) && file.size < 40e6) day = exifDay(await file.arrayBuffer());
    }
  } catch (err) {
    // unreadable: the other ways are left
  }
  day = day || nameDay(file.name);
  if (day && day <= todayIso()) return { day, sure: true };
  // a file saved just now says nothing about the photo in it
  if (Date.now() - file.lastModified > 2 * 86400000) return { day: isoDay(new Date(file.lastModified)), sure: false };
  return { day: "", sure: false };
}

// ---------- choosing and checking ----------

const isVideo = (f) => f.type.startsWith("video/") || /\.(mp4|mov|m4v|webm)$/i.test(f.name);
const isPicture = (f) => (f.type.startsWith("image/") && !/svg/.test(f.type)) || /\.(jpe?g|png|gif|webp|heic|heif|avif)$/i.test(f.name);

const importOpen = () => !$("import-modal-backdrop").classList.contains("hidden");

// `linked`: photos chosen in Immich instead of files from this device
async function startImport(files, linked = []) {
  if (!files.length && !linked.length) return;
  Object.assign(imp, { groups: [], running: true, stop: false, child: state.child, note: "", saved: 0, savedFiles: 0, failed: [] });
  $("import-modal-title").textContent = fill("Import photos for {name}", { name: childName(imp.child) });
  $("import-modal-backdrop").classList.remove("hidden");
  document.body.classList.add("modal-open");
  const body = $("import-body");
  const usable = files.filter((f) => isVideo(f) || isPicture(f));
  const other = files.length - usable.length;
  const seen = new Set();
  const once = usable.filter((f) => !seen.has(`${f.size}/${f.name}`) && seen.add(`${f.size}/${f.name}`));
  const fresh = [];
  try {
    for (let i = 0; i < once.length; i += 2000) {
      const part = once.slice(i, i + 2000);
      const { known } = await api("/api/media/known", { method: "POST", body: JSON.stringify({ files: part.map((f) => ({ name: f.name.slice(0, 300), size: f.size })) }) });
      const here = new Set(known);
      fresh.push(...part.filter((_, k) => !here.has(k)));
    }
    const groups = new Map();
    const put = (day, sure, f) => {
      const key = `${day}${sure}`;
      if (!groups.has(key)) groups.set(key, { uid: newUid(), day, sure, title: "", on: true, files: [] });
      groups.get(key).files.push({ uid: newUid(), ...f });
    };
    for (const x of linked) {
      if (x.occasion) {
        // all of one occasion together, on its main day if there is a photo of it
        const { key, year, date, milestone } = x.occasion;
        const id = `${key}:${year}`;
        if (!groups.has(id)) {
          const same = linked.filter((y) => y.occasion === x.occasion).map((y) => y.taken_at.slice(0, 10));
          const what = milestone ? { catalog_key: milestone } : { kind: "celebration", occasion: key };
          groups.set(id, { uid: newUid(), day: same.includes(date) ? date : same[0], sure: true, label: occasionTitle(x.occasion), title: milestone ? "" : `${inLang(x.occasion)} ${year}`, what, on: true, files: [] });
        }
        groups.get(id).files.push({ uid: newUid(), immich: x.id, name: x.filename || "", kind: x.kind });
        continue;
      }
      const day = (x.taken_at || "").slice(0, 10);
      put(day <= todayIso() ? day : "", !!day && day <= todayIso(), { immich: x.id, name: x.filename || "", kind: x.kind });
    }
    for (const [i, file] of fresh.entries()) {
      if (imp.stop) return;
      if (i % 10 === 0) body.innerHTML = `<p class="muted-note" role="status">${fill("Reading the dates… {n} of {all}", { n: i + 1, all: fresh.length })}</p>`;
      const { day, sure } = await takenOn(file);
      put(day, sure, { file, name: file.name, kind: isVideo(file) ? "video" : "image" });
    }
    // the ones to check come first
    imp.groups = [...groups.values()].sort((a, b) => a.sure - b.sure || a.day.localeCompare(b.day));
  } catch (err) {
    hideImport();
    return failed(err);
  } finally {
    imp.running = false;
  }
  const facts = [
    fill("Photos and videos: {n}, days: {days}.", { n: fresh.length + linked.length, days: imp.groups.length }),
    once.length > fresh.length && fill("Already here, left out: {n}.", { n: once.length - fresh.length }),
    other && fill("Not a photo or video, left out: {n}.", { n: other }),
  ];
  if (fresh.length + linked.length) imp.note = facts.filter(Boolean).join(" ");
  else imp.note = t(once.length ? "Everything you chose is already here." : "There is no photo or video among these files.");
  renderImport();
}

function renderImport() {
  const body = $("import-body");
  const open = imp.groups.filter((g) => !g.saved);
  const failedNames = imp.failed.length ? `<p class="field-help bad">${t("Could not be added:")} ${esc(imp.failed.join(", "))}</p>` : "";
  body.innerHTML = `<p role="status">${esc(imp.note)}</p>${failedNames}
    ${open.length ? `<p class="field-help">${t("Each day becomes one moment. Check the dates, add a title if you like, and untick what you don't want.")}</p>` : ""}
    <div id="import-groups">${open.map((g) => importGroupHtml(g)).join("")}</div>
    <div class="form-actions"><button type="button" class="btn secondary" id="import-cancel">${t(open.length ? "Cancel" : "Close")}</button>
      ${open.length ? `<button type="button" class="btn" id="import-go"></button>` : ""}</div>`;
  $("import-cancel").onclick = closeImport;
  if (open.length) $("import-go").onclick = runImport;
  body.querySelectorAll("[data-group]").forEach(bindImportGroup);
  syncImport();
}

const importAge = (g) => (g.day ? [ageText(imp.child.birth_date, g.day, "day"), nFiles(g.files.length)] : [nFiles(g.files.length)]).filter(Boolean).join(" · ");

function importGroupHtml(g) {
  const shownFiles = g.all ? g.files : g.files.slice(0, 8);
  const hint = g.sure ? "" : g.day ? "These photos have no date in them; this is the date of the file, which can be wrong." : 'No date found. Enter one, or leave it empty to save them as "date unknown".';
  return `<section class="imp-day ${g.on ? "" : "off"}" data-group="${g.uid}">
    <div class="imp-head"><input type="checkbox" ${g.on ? "checked" : ""} aria-label="${t("Include this day")}">
      <input type="date" value="${g.day}" max="${todayIso()}" aria-label="${t("Date")}"><small class="imp-age">${esc(importAge(g))}</small></div>
    ${g.label ? `<p class="imp-label">${esc(g.label)}</p>` : ""}
    ${hint ? `<p class="field-help">⚠ ${t(hint)}</p>` : ""}
    <input type="text" maxlength="300" value="${esc(g.title)}" placeholder="${t("Title (optional)")}" aria-label="${t("Title (optional)")}">
    <div class="mf-files">${shownFiles
      .map((f) => `<div class="mf-file" data-file="${f.uid}"><span class="tile-file">${f.kind === "video" ? "🎞️" : "🖼️"}<small>${esc(f.name)}</small></span><button type="button" class="mf-remove" title="${t("Leave this one out")}" aria-label="${t("Leave this one out")}: ${esc(f.name)}">✕</button></div>`)
      .join("")}${g.files.length > shownFiles.length ? `<button type="button" class="mf-add small imp-all">+${g.files.length - shownFiles.length}</button>` : ""}</div></section>`;
}

function bindImportGroup(el) {
  const g = imp.groups.find((x) => x.uid === el.dataset.group);
  const redraw = () => {
    el.outerHTML = importGroupHtml(g);
    bindImportGroup(document.querySelector(`[data-group="${g.uid}"]`));
  };
  el.querySelector("[type=checkbox]").onchange = (e) => {
    g.on = e.target.checked;
    el.classList.toggle("off", !g.on);
    syncImport();
  };
  el.querySelector("[type=date]").onchange = (e) => {
    g.day = e.target.value;
    el.querySelector(".imp-age").textContent = importAge(g);
  };
  el.querySelector("[type=text]").oninput = (e) => (g.title = e.target.value);
  el.querySelector(".imp-all")?.addEventListener("click", () => {
    g.all = true;
    redraw();
  });
  el.querySelectorAll("[data-file]").forEach((tile) => {
    const f = g.files.find((x) => x.uid === tile.dataset.file);
    tile.querySelector(".mf-remove").onclick = () => {
      g.files = g.files.filter((x) => x !== f);
      forgetUpload(f);
      if (!g.files.length) {
        imp.groups = imp.groups.filter((x) => x !== g);
        el.remove();
        syncImport();
      } else redraw();
    };
    previewWhenSeen.observe(tile);
  });
}

function syncImport() {
  const n = imp.groups.filter((g) => g.on && !g.saved).length;
  const go = $("import-go");
  if (!go) return;
  go.textContent = imp.saved || imp.stop ? t("Continue") : fill("Save moments: {n}", { n });
  go.disabled = !n;
}

// Small previews, and only of what is on screen: hundreds of full-size photos
// would be too much for a phone's memory.
const previewWhenSeen = new IntersectionObserver((entries) => {
  for (const e of entries) {
    if (!e.isIntersecting) continue;
    previewWhenSeen.unobserve(e.target);
    const f = imp.groups.flatMap((g) => g.files).find((x) => x.uid === e.target.dataset.file);
    if (f?.immich) {
      const img = new Image();
      img.alt = "";
      img.src = immichThumb(f.immich);
      img.onload = () => {
        e.target.querySelector(".tile-file")?.replaceWith(img);
        img.insertAdjacentHTML("afterend", videoMark(f));
      };
    } else if (f?.kind === "image") previewChain = previewChain.then(() => drawPreview(e.target, f)).catch(() => {}); // not every browser can show HEIC
  }
});
let previewChain = Promise.resolve();

async function drawPreview(tile, f) {
  if (!tile.isConnected) return;
  const picture = await createImageBitmap(f.file, { resizeWidth: 220, resizeQuality: "medium" });
  const canvas = document.createElement("canvas");
  canvas.width = picture.width;
  canvas.height = picture.height;
  canvas.getContext("2d").drawImage(picture, 0, 0);
  picture.close();
  tile.querySelector(".tile-file")?.replaceWith(canvas);
}

// ---------- uploading ----------

async function runImport() {
  const todo = imp.groups.filter((g) => g.on && !g.saved);
  if (todo.some((g) => g.day > todayIso())) return toast(t("The date is in the future"));
  const all = todo.reduce((n, g) => n + g.files.length, 0);
  let n = 0;
  Object.assign(imp, { running: true, stop: false });
  const body = $("import-body");
  body.innerHTML = `<p id="import-step" role="status"></p><progress id="import-progress" max="${all}" value="0"></progress>
    <p class="field-help">${t("Keep this page open until it is done.")}</p>
    <div class="form-actions"><button type="button" class="btn secondary" id="import-stop">${t("Stop")}</button></div>`;
  $("import-stop").onclick = () => {
    imp.stop = true;
    $("import-stop").disabled = true;
  };
  const awake = await navigator.wakeLock?.request("screen").catch(() => null); // HTTPS only
  let lostIt = false;
  try {
    for (const g of todo) {
      for (const f of g.files) {
        if (imp.stop) break;
        $("import-step").textContent = fill("Uploading {n} of {all}…", { n: n + 1, all });
        if (!f.sent && !f.bad) {
          try {
            if (f.immich) await linkImmich(f);
            else await sendFile(f, (p) => ($("import-progress").value = n + p));
            f.sent = true;
            if (f.kind === "video" && !f.immich) await uploadPoster(f).catch(() => null);
          } catch (err) {
            if (err.offline || off.down || err.status === 401 || (f.immich && err.status === 502)) throw err; // not about this file
            f.bad = true;
            imp.failed.push(`${f.name} (${err.message})`);
          }
        }
        $("import-progress").value = ++n;
      }
      if (imp.stop) break;
      const media = g.files.filter((f) => f.sent).map((f) => f.uid);
      if (!media.length) {
        g.on = false;
        continue;
      }
      await apiFetch("/api/moments", {
        method: "POST",
        child: imp.child.id,
        timeout: 30000,
        body: JSON.stringify({ uid: g.uid, title: g.title.trim() || null, date: g.day || todayIso(), date_precision: g.day ? "day" : "unknown", person_id: currentPersonId(), media, ...g.what }),
      });
      g.saved = true;
      imp.saved++;
      imp.savedFiles += media.length;
    }
  } catch (err) {
    if (err.offline || off.down) lostIt = true;
    else failed(err);
    imp.stop = true;
  }
  awake?.release().catch(() => {});
  imp.running = false;
  imp.note = [
    lostIt ? t("The connection was lost. What is saved stays saved - continue when it is back.") : imp.stop ? t("Stopped. What is saved stays saved.") : "",
    fill("Saved moments: {n}, photos and videos: {files}.", { n: imp.saved, files: imp.savedFiles }),
  ]
    .filter(Boolean)
    .join(" ");
  if (!imp.stop) imp.groups.filter((g) => !g.on).flatMap((g) => g.files).forEach(forgetUpload);
  if (!imp.stop) imp.groups = imp.groups.filter((g) => g.saved);
  renderImport();
  if (imp.saved) await momentsChanged().catch(() => {});
}

// Uploaded, but in the end not wanted.
function forgetUpload(f) {
  if (f.sent) api(`/api/media/${f.uid}`, { method: "DELETE" }).catch(() => {});
  f.sent = false;
}

function hideImport() {
  $("import-modal-backdrop").classList.add("hidden");
  document.body.classList.remove("modal-open");
  $("import-body").innerHTML = "";
}

function closeImport() {
  const open = imp.groups.some((g) => !g.saved);
  if ((imp.running || open) && !confirm(t("Stop importing? The days already saved stay."))) return;
  imp.stop = true;
  if (imp.running && imp.groups.length) return; // closes with "Cancel" once the current file is through
  imp.groups.filter((g) => !g.saved).flatMap((g) => g.files).forEach(forgetUpload);
  imp.groups = [];
  hideImport();
}

$("import-modal-close").addEventListener("click", closeImport);
$("import-files").addEventListener("change", (e) => {
  const files = [...e.target.files];
  e.target.value = "";
  startImport(files);
});
document.addEventListener("keydown", (e) => e.key === "Escape" && importOpen() && closeImport());
window.addEventListener("beforeunload", (e) => {
  if (imp.running && imp.groups.length) e.preventDefault();
});
