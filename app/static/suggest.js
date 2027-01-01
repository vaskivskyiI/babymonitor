// Suggestions from Immich: what was taken on the day of a moment or milestone
// that has no photo, and days with photos for which nothing is recorded.

Object.assign(I18N.uk, {
  "Photos you could add": "Фото, які можна додати",
  "Suggestions from Immich": "Пропозиції з Immich",
  "Moments without a photo: {n}. See what was taken on those days.": "Моментів без фото: {n}. Подивіться, що знято в ті дні.",
  "Find days with photos but no moment.": "Знайдіть дні, коли є фото, але немає моменту.",
  "Moments without a photo": "Моменти без фото",
  "Days without a moment": "Дні без моменту",
  "Choose your child here, or you'll see everything that was photographed that day.": "Виберіть тут свою дитину, інакше побачите все, що знято того дня.",
  "Special days": "Особливі дні",
  "Not needed": "Не потрібно",
  "No suggestions: birthdays, holidays and traditions with photos in Immich are all recorded.": "Пропозицій немає: усі дні народження, свята й традиції, з яких є фото в Immich, уже записано.",
  "No photo needed": "Фото не потрібне",
  "Add photos: {n}": "Додати фото: {n}",
  "Next: dates and titles ({n})": "Далі: дати й назви ({n})",
  "No suggestions: there are no photos in Immich from days of moments without one.": "Пропозицій немає: в Immich немає фото з днів, коли є моменти без фото.",
  "No suggestions: every day with photos already has a moment.": "Пропозицій немає: усі дні з фото вже мають момент.",
  "Discard your selection?": "Скинути вибір?",
  "Photos added: {n}": "Додано фото: {n}",
});

let sug = null; // while the window is open

const withoutPhoto = (rows) => rows.filter((m) => m.date_precision === "day" && !m.media.length && !m.pending).length;

function suggestHintHtml(moments) {
  if (!immich.connected || !canEdit()) return "";
  const n = withoutPhoto(moments);
  return `<button type="button" class="sug-hint"><span aria-hidden="true" style="flex:none">✨</span><span>${t("Suggestions from Immich")}<small>${
    n ? fill("Moments without a photo: {n}. See what was taken on those days.", { n }) : t("Find days with photos but no moment.")
  }</small></span><span aria-hidden="true" style="flex:none">›</span></button>`;
}
const bindSuggestHint = (root) => onAll(root, ".sug-hint", () => openSuggestions());

const sugPersonKey = () => `mc_immich_person_${state.child.id}`;

async function openSuggestions() {
  const s = (sug = { mode: withoutPhoto(mc.moments) ? "moments" : "days", person: null, rows: [], next: null, chosen: new Map(), request: 0, all: new Set(), from: document.activeElement });
  $("suggest-modal-backdrop").classList.remove("hidden");
  document.body.classList.add("modal-open");
  $("suggest-list").innerHTML = `<p class="muted-note" role="status">${t("Loading…")}</p>`;
  $("suggest-filters").innerHTML = "";
  syncSuggest();
  $("suggest-modal-close").focus();
  immich.people ||= await api("/api/immich/people").catch(() => null); // without that permission: no filter
  if (sug !== s) return;
  const people = immich.people || [];
  let saved = null;
  try {
    saved = localStorage.getItem(sugPersonKey());
  } catch (err) {
    // no storage: choose again next time
  }
  const name = (state.child.name || "").trim().toLowerCase();
  const guess = people.find((p) => name && p.name.trim().toLowerCase() === name) || people.find((p) => name && p.name.trim().toLowerCase().split(/\s+/)[0] === name);
  s.person = saved === "" || people.some((p) => p.id === saved) ? saved : guess?.id || "";
  renderSuggestFilters();
  loadSuggestions(true);
}

function renderSuggestFilters() {
  const s = sug;
  const people = immich.people || [];
  $("suggest-filters").innerHTML = `<div class="segmented" role="group">${[["moments", "Moments without a photo"], ["days", "Days without a moment"], ["occasions", "Special days"]]
    .map(([v, l]) => `<button type="button" data-mode="${v}" class="${s.mode === v ? "active" : ""}" aria-pressed="${s.mode === v}">${t(l)}</button>`)
    .join("")}</div>
    ${people.length ? `<div class="imm-row"><select id="sug-person" aria-label="${t("Person")}"><option value="">${t("Everyone")}</option>${people.map((p) => `<option value="${p.id}" ${p.id === s.person ? "selected" : ""}>${esc(p.name)}</option>`).join("")}</select></div>` : ""}
    ${people.length && !s.person ? `<p class="field-help">${t("Choose your child here, or you'll see everything that was photographed that day.")}</p>` : ""}
    <p class="field-help">${t("Press and hold a picture to see it larger.")}</p>`;
  const mayLeave = () => !s.saving && (!s.chosen.size || confirm(t("Discard your selection?")));
  onAll($("suggest-filters"), "[data-mode]", (b) => {
    if (b.dataset.mode === s.mode || !mayLeave()) return;
    s.mode = b.dataset.mode;
    renderSuggestFilters();
    loadSuggestions(true);
  });
  if (!people.length) return;
  $("sug-person").onchange = (e) => {
    if (!mayLeave()) return (e.target.value = s.person);
    s.person = e.target.value;
    try {
      localStorage.setItem(sugPersonKey(), s.person);
    } catch (err) {
      // just not remembered
    }
    renderSuggestFilters();
    loadSuggestions(true);
  };
}

async function loadSuggestions(fresh) {
  const s = sug;
  const mine = ++s.request;
  const gone = () => sug !== s || mine !== s.request;
  if (fresh) {
    Object.assign(s, { rows: [], next: null });
    s.chosen.clear();
    s.all.clear();
    $("suggest-list").innerHTML = `<p class="muted-note" role="status">${t("Loading…")}</p>`;
    syncSuggest();
  }
  const count = () => s.rows.reduce((n, r) => n + r.photos.length, 0);
  const before = count();
  try {
    // a stretch without any result isn't worth a click
    for (let i = 0; i < 10 && (i === 0 || (s.next && count() === before)); i++) {
      const query = new URLSearchParams();
      if (s.person) query.set("person", s.person);
      if (s.next) query.set(s.mode === "days" ? "page" : "before", s.next);
      const found = await api(`/api/immich/${s.mode === "moments" ? "suggestions" : s.mode}?${query}`);
      if (gone()) return;
      s.next = found.next;
      if (s.mode === "moments") {
        for (const x of found.items) {
          const m = momentById(x.moment_id);
          if (m) s.rows.push({ key: String(m.id), moment: m, day: m.date, photos: x.photos });
        }
      } else if (s.mode === "occasions") for (const x of found.items) s.rows.push({ key: `${x.key}:${x.year}`, occasion: x, day: x.date, photos: x.photos });
      else
        for (const p of found.items) {
          const day = p.taken_at.slice(0, 10);
          let row = s.rows.find((r) => r.key === day);
          if (!row) s.rows.push((row = { key: day, day, photos: [] }));
          if (!row.photos.some((x) => x.id === p.id)) row.photos.push(p);
        }
    }
  } catch (err) {
    if (gone()) return;
    renderSuggestions();
    $("suggest-list").insertAdjacentHTML("beforeend", `<p class="field-help bad" role="alert">${esc(err.message)}</p>`);
    return;
  }
  renderSuggestions();
}

const SUG_SHOWN = 8;

const occasionTitle = (x) => `${x.icon} ${x.milestone ? typicalTitle(typicalByKey()[x.milestone]) : inLang(x)} ${x.year}`;

function suggestRowHtml(r) {
  const age = ageText(birthIso(), r.day);
  const title = r.moment && momentTitle(r.moment);
  const when = parseDay(r.day).toLocaleDateString(locale(), { day: "numeric", month: "long", year: "numeric" });
  const shown = sug.all.has(r.key) ? r.photos : r.photos.slice(0, SUG_SHOWN);
  return `<section class="sug-row" data-row="${r.key}"><div class="sug-head">
      <div><strong>${r.occasion ? esc(occasionTitle(r.occasion)) : r.moment ? `${momentIcon(r.moment)} ${esc(title || (r.moment.story || "").slice(0, 80))}` : esc(when)}</strong><small>${esc([(r.moment || r.occasion) && when, age, r.occasion?.idea].filter(Boolean).join(" · "))}</small></div>
      ${r.moment || r.occasion ? `<button type="button" class="link-btn" data-dismiss>${t(r.moment ? "No photo needed" : "Not needed")}</button>` : ""}</div>
    <div class="imm-grid">${shown
      .map((p, i) => {
        const label = [t(p.kind === "video" ? "Video" : "Photo"), p.filename, r.occasion ? p.taken_at?.replace("T", " ") : p.taken_at?.slice(11)].filter(Boolean).join(", ");
        return `<button type="button" class="imm-tile" data-i="${i}" aria-pressed="${sug.chosen.has(`${r.key}/${p.id}`)}" aria-label="${esc(label)}" title="${esc(label)}"><img src="${immichThumb(p.id)}" alt="" loading="lazy" decoding="async">${videoMark(p)}</button>`;
      })
      .join("")}${r.photos.length > shown.length ? `<button type="button" class="sug-more">+${r.photos.length - shown.length}</button>` : ""}</div></section>`;
}

function bindSuggestRow(el) {
  const s = sug;
  const r = s.rows.find((x) => x.key === el.dataset.row);
  onAll(el, "[data-i]", (b) => {
    if (s.saving) return;
    const p = r.photos[b.dataset.i];
    const key = `${r.key}/${p.id}`;
    if (!s.chosen.delete(key)) s.chosen.set(key, { row: r, photo: p, uid: newUid() });
    b.setAttribute("aria-pressed", s.chosen.has(key));
    syncSuggest();
  });
  onAll(el, ".sug-more", () => {
    s.all.add(r.key);
    el.outerHTML = suggestRowHtml(r);
    bindSuggestRow(document.querySelector(`[data-row="${r.key}"]`));
  });
  onAll(el, "[data-dismiss]", async (b) => {
    if (s.saving) return;
    b.disabled = true;
    try {
      if (r.moment) await api(`/api/immich/suggestions/${r.moment.id}/dismiss`, { method: "POST" });
      else await api("/api/immich/occasions/dismiss", { method: "POST", body: JSON.stringify({ key: r.occasion.key, year: r.occasion.year }) });
    } catch (err) {
      b.disabled = false;
      return failed(err);
    }
    if (sug !== s) return;
    dropSuggestRow(r);
    el.remove();
    if (!s.rows.length) renderSuggestions();
    syncSuggest();
  });
}

function dropSuggestRow(r) {
  sug.rows = sug.rows.filter((x) => x !== r);
  for (const [key, c] of sug.chosen) if (c.row === r) sug.chosen.delete(key);
}

function renderSuggestions() {
  const s = sug;
  const box = $("suggest-list");
  const scroll = box.scrollTop;
  box.innerHTML =
    s.rows.map(suggestRowHtml).join("") ||
    (s.next ? "" : `<p class="muted-note">${t(s.mode === "moments" ? "No suggestions: there are no photos in Immich from days of moments without one." : s.mode === "occasions" ? "No suggestions: birthdays, holidays and traditions with photos in Immich are all recorded." : "No suggestions: every day with photos already has a moment.")}</p>`);
  if (s.next) {
    box.insertAdjacentHTML("beforeend", `<button type="button" class="btn secondary" id="sug-next">${t("Load more")}</button>`);
    $("sug-next").onclick = (e) => {
      e.target.disabled = true;
      loadSuggestions(false);
    };
  }
  box.querySelectorAll("[data-row]").forEach(bindSuggestRow);
  box.scrollTop = scroll;
  syncSuggest();
}

function syncSuggest() {
  const go = $("suggest-go");
  go.textContent = fill(sug.mode === "moments" ? "Add photos: {n}" : "Next: dates and titles ({n})", { n: sug.chosen.size });
  go.disabled = !sug.chosen.size || !!sug.saving;
}

async function saveSuggestions() {
  const s = sug;
  if (s.mode !== "moments") {
    const chosen = [...s.chosen.values()].map((c) => (c.row.occasion ? { ...c.photo, occasion: c.row.occasion } : c.photo)).sort((a, b) => a.taken_at.localeCompare(b.taken_at));
    hideSuggestions();
    return startImport([], chosen); // one moment per day or occasion, to check and name
  }
  s.saving = true;
  syncSuggest();
  let added = 0;
  try {
    for (const r of [...s.rows]) {
      const mine = [...s.chosen.values()].filter((c) => c.row === r).sort((a, b) => a.photo.taken_at.localeCompare(b.photo.taken_at));
      if (!mine.length) continue;
      for (const c of mine) await linkImmich({ immich: c.photo.id, uid: c.uid });
      // somebody may have added one in the meantime: keep it
      const now = await api(`/api/moments/${r.moment.id}`);
      const media = [...new Set([...now.media.map((f) => f.uid), ...mine.map((c) => c.uid)])];
      await api(`/api/moments/${r.moment.id}`, { method: "PUT", body: JSON.stringify({ media }) });
      added += mine.length;
      dropSuggestRow(r);
    }
  } catch (err) {
    failed(err); // what is left stays selected
  }
  s.saving = false;
  if (added) {
    if (!s.chosen.size) toast(`✓ ${fill("Photos added: {n}", { n: added })}`);
    await momentsChanged().catch(() => {});
  }
  if (sug !== s) return;
  if (!s.rows.length && s.next) loadSuggestions(false);
  else renderSuggestions();
}

function hideSuggestions() {
  const from = sug.from;
  sug = null;
  $("suggest-modal-backdrop").classList.add("hidden");
  $("suggest-list").innerHTML = "";
  document.body.classList.remove("modal-open");
  if (from?.isConnected) from.focus();
}

function closeSuggestions() {
  if (!sug || sug.saving || (sug.chosen.size && !confirm(t("Discard your selection?")))) return;
  hideSuggestions();
}

peekOnHold($("suggest-list"), (tile) => sug?.rows.find((r) => r.key === tile.closest("[data-row]").dataset.row)?.photos[tile.dataset.i]);
$("suggest-go").addEventListener("click", saveSuggestions);
$("suggest-modal-close").addEventListener("click", closeSuggestions);
document.addEventListener("keydown", (e) => e.key === "Escape" && closeSuggestions());
