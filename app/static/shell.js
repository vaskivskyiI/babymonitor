// The frame around the pages: light or dark, adding anything from any page,
// the day at a glance and keyboard shortcuts. The styles are in style.css.

Object.assign(I18N.uk, {
  "More": "Ще",
  "Light or dark": "Світла чи темна тема",
  "Appearance": "Вигляд",
  "Auto": "Авто",
  "Light": "Світла",
  "Dark": "Темна",
  "Close": "Закрити",
  "Type": "Тип",
  "Search the notes": "Пошук у нотатках",
  "Jump to a date": "Перейти до дати",
  "Show everything": "Показати все",
  "What would you like to add?": "Що додати?",
  "The day": "День",
  "Day before": "Попередній день",
  "Day after": "Наступний день",
  "Open this day in the history": "Відкрити цей день в історії",
  "ahead": "попереду",
  "Keyboard shortcuts": "Клавіші швидкого доступу",
  "add anything": "додати будь-що",
  "add a moment": "додати момент",
  "search the history": "пошук в історії",
  "open a page": "відкрити сторінку",
  "show this list": "показати цей список",
});

// ---------- light and dark ----------
// Each device has its own choice; without one it follows the system. What is
// stored here is applied before the first paint by the script in index.html.

const systemDark = matchMedia("(prefers-color-scheme: dark)");

function themeChoice() {
  const choice = localStorage.getItem("mc_theme");
  return ["light", "dark"].includes(choice) ? choice : "auto";
}

function applyTheme() {
  const choice = themeChoice();
  document.documentElement.dataset.theme = choice === "auto" ? (systemDark.matches ? "dark" : "light") : choice;
  document.querySelector('meta[name="theme-color"]').content = getComputedStyle(document.documentElement).getPropertyValue("--bg").trim();
  $("theme-choice").innerHTML = [["auto", "Auto"], ["light", "Light"], ["dark", "Dark"]]
    .map(([v, l]) => `<button type="button" data-theme-choice="${v}" class="${v === choice ? "active" : ""}" aria-pressed="${v === choice}">${t(l)}</button>`)
    .join("");
}

function chooseTheme(choice) {
  if (choice === "auto") localStorage.removeItem("mc_theme");
  else localStorage.setItem("mc_theme", choice);
  applyTheme();
}

systemDark.addEventListener("change", applyTheme);
$("theme-toggle").addEventListener("click", () => chooseTheme(document.documentElement.dataset.theme === "dark" ? "light" : "dark"));
$("theme-choice").addEventListener("click", (e) => {
  const b = e.target.closest("[data-theme-choice]");
  if (b) chooseTheme(b.dataset.themeChoice);
});
$("lang-switcher").addEventListener("change", applyTheme); // its words
applyTheme();

// ---------- the sheet ----------

let sheetOpener = null;

function openSheet(title, html) {
  sheetOpener = document.activeElement;
  $("sheet-title").textContent = t(title);
  $("sheet-body").innerHTML = html;
  $("sheet-backdrop").classList.remove("hidden");
  $("sheet-backdrop").querySelector(".modal").scrollTop = 0;
  $("sheet-close").focus({ preventScroll: true, focusVisible: false });
}

function closeSheet() {
  if ($("sheet-backdrop").classList.contains("hidden")) return;
  $("sheet-backdrop").classList.add("hidden");
  sheetOpener?.focus?.({ preventScroll: true });
}

$("sheet-close").addEventListener("click", closeSheet);
$("sheet-backdrop").addEventListener("click", (e) => e.target.id === "sheet-backdrop" && closeSheet());

function openMore() {
  const pages = [["milestones", "star", "Milestones"], ["health", "health", "Health"], ["competition", "trophy", "Competition"], ["settings", "sliders", "Settings"]];
  openSheet(
    "More",
    `<div class="more-list">${pages.map(([tab, i, l]) => `<button type="button" class="tab-btn ${state.tab === tab ? "active" : ""}" data-tab="${tab}">${icon(i)}<span>${t(l)}</span></button>`).join("")}</div>`
  );
}
$("more-btn").addEventListener("click", openMore);

// ---------- add anything ----------

const ADD_TILES = {
  moment: ["📷", "Moment", () => startMoment()],
  milestone: ["⭐", "Milestone", () => startMoment({ kind: "milestone" })],
  temperature: ["🌡️", "Temperature", () => startHealth("temperature")],
  medicine: ["💊", "Medicine", () => startHealth("medicine")],
};

async function startMoment(preset) {
  if (!mc.miles) await fetchMoments().catch(failed);
  openMomentForm(null, preset);
}

async function startHealth(kind) {
  if (!hl.data) await loadHealth();
  if (hl.data) openHealthForm(kind);
  else toast("Could not reach the server.");
}

function openAdd() {
  if (!canEdit() || !state.choreTypes.length) return;
  openSheet(
    "What would you like to add?",
    `<div class="add-tiles">${Object.entries(ADD_TILES)
      .map(([k, [emoji, label]]) => `<button type="button" class="add-tile" data-add="${k}"><span aria-hidden="true">${emoji}</span>${t(label)}</button>`)
      .join("")}</div>
    <div>${state.choreTypes
      .map((ct) => `<div ${catAttr(ct.key, "add-row")} data-card="${esc(ct.key)}"><div class="add-name">${badgeHtml(ct.key, ct.icon)}<span>${esc(t(ct.label))}</span></div>${actionsHtml(statusOf(ct.key), ct)}</div>`)
      .join("")}</div>`
  );
}

$("sheet-body").addEventListener("click", (e) => {
  const tile = e.target.closest("[data-add]");
  if (tile) {
    closeSheet();
    ADD_TILES[tile.dataset.add][2]();
  } else if (e.target.closest("[data-tab]")) closeSheet();
  else onActionClick(e);
});
document.querySelectorAll("[data-quick-add]").forEach((b) => b.addEventListener("click", openAdd));

// ---------- the day on one line ----------
// Sleep as bands, everything else as marks, midnight to midnight.

const ribbon = { back: 0, events: null, request: 0, shownFor: null };

const ribbonDay = () => {
  const now = new Date();
  return new Date(now.getFullYear(), now.getMonth(), now.getDate() - ribbon.back);
};
const dayAfter = (d) => new Date(d.getFullYear(), d.getMonth(), d.getDate() + 1);

// Never fails: the page works without it.
async function loadRibbon() {
  const day = ribbonDay();
  const request = ++ribbon.request;
  const since = new Date(+day - 16 * 3600000); // a sleep that began the evening before
  try {
    const events = await api(`/api/events?since=${since.toISOString()}&until=${new Date(+dayAfter(day) - 1).toISOString()}&limit=500`, { keep: false });
    if (request === ribbon.request) Object.assign(ribbon, { events, shownFor: +day });
    $("ribbon").classList.remove("hidden");
  } catch (err) {
    if (!ribbon.events) $("ribbon").classList.add("hidden"); // else what was there stays
  }
}

function renderRibbon() {
  const box = $("ribbon");
  const day = ribbonDay();
  if (!ribbon.events || ribbon.shownFor !== +day) return;
  const end = dayAfter(day);
  const now = ribbon.back ? +end : Date.now();
  const at = (ms) => `${((Math.min(Math.max(ms, +day), +end) - day) / (end - day)) * 100}%`;
  const width = (a, b) => `${((Math.min(b, +end) - Math.max(a, +day)) / (end - day)) * 100}%`;
  const totals = new Map();
  let bands = "";
  let ticks = "";
  for (const ev of ribbon.events) {
    const ct = choreType(ev.chore_type);
    const start = +new Date(ev.timestamp);
    if (ct?.has_start_end) {
      const stop = ev.data.ended_at ? +new Date(ev.data.ended_at) : Math.min(now, Date.now());
      const from = Math.max(start, +day);
      const to = Math.min(stop, +end);
      if (to <= from || (!ev.data.ended_at && Date.now() - start > 86400000)) continue; // never ended: says nothing about this day
      totals.set(ev.chore_type, (totals.get(ev.chore_type) || 0) + (to - from) / 60000);
      bands += `<span ${catAttr(ev.chore_type, `rb-sleep ${ev.data.ended_at ? "" : "open"}`, `left:${at(from)};width:${width(from, to)}`)} title="${esc(
        `${fmtClockTime(ev.timestamp)}–${ev.data.ended_at ? fmtClockTime(ev.data.ended_at) : ""} · ${plainSummary(ev, ct.icon)}`
      )}"></span>`;
    } else if (start >= +day) {
      totals.set(ev.chore_type, (totals.get(ev.chore_type) || 0) + 1);
      ticks += `<span ${catAttr(ev.chore_type, "rb-tick", `left:${at(start)}`)} title="${esc(`${fmtClockTime(ev.timestamp)} · ${plainSummary(ev, ct?.icon)}`)}"></span>`;
    }
  }
  const title = ribbon.back === 0 ? t("Today") : ribbon.back === 1 ? t("Yesterday") : day.toLocaleDateString(locale(), { weekday: "long", day: "numeric", month: "long" });
  const legend = state.knownTypes
    .filter((ct) => totals.has(ct.key))
    .map((ct) => `<span ${catAttr(ct.key)}><i></i>${esc(t(ct.label))} <b>${ct.has_start_end ? fmtDurationMinutes(totals.get(ct.key)) : totals.get(ct.key)}</b></span>`);
  const hours = [0, 6, 12, 18, 24].map((h) => `<span class="rb-hour ${h === 24 ? "end" : ""}" style="left:${(h / 24) * 100}%">${String(h).padStart(2, "0")}</span>`);
  setHtml(
    box,
    `<div class="rb-head"><h2>${esc(title)}</h2>
      <button type="button" class="icon-btn" data-day-step="1" aria-label="${t("Day before")}" title="${t("Day before")}">${icon("left")}</button>
      <button type="button" class="icon-btn" data-day-step="-1" ${ribbon.back ? "" : "disabled"} aria-label="${t("Day after")}" title="${t("Day after")}">${icon("right")}</button></div>
    <div class="rb-track" data-day-open title="${t("Open this day in the history")}">${hours.join("")}<div class="rb-sky">${bands}${ticks}${
      ribbon.back ? "" : `<span class="rb-ahead" style="width:${100 - parseFloat(at(now))}%"></span>`
    }</div>${ribbon.back ? "" : `<span class="rb-now" style="left:${at(now)}"></span>`}</div>
    <div class="rb-legend">${legend.join("") || `<span class="muted">${t("Nothing recorded on this day.")}</span>`}</div>`
  );
}

$("ribbon").addEventListener("click", async (e) => {
  const step = e.target.closest("[data-day-step]");
  if (step) {
    ribbon.back = Math.max(0, ribbon.back + Number(step.dataset.dayStep));
    await loadRibbon();
    renderRibbon();
  } else if (e.target.closest("[data-day-open]")) {
    hist.date = ribbon.back ? isoDay(ribbonDay()) : "";
    $("history-date").value = hist.date;
    hist.events = [];
    showTab("history");
  }
});

// ---------- keyboard ----------
// By the place on the keyboard, so they work in any layout.

const SHORTCUT_PAGES = ["dashboard", "tracking", "story", "milestones", "health", "competition", "settings"];

document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") return closeSheet();
  const typing = e.target.closest?.("input, textarea, select, [contenteditable]");
  const covered = document.querySelector(".modal-backdrop:not(.hidden), .lightbox:not(.hidden), .print-sheet:not(.hidden)");
  if (typing || covered || e.ctrlKey || e.metaKey || e.altKey || e.repeat || document.body.classList.contains("signed-out")) return;
  const page = /^Digit([1-7])$/.exec(e.code);
  if (page) showTab(SHORTCUT_PAGES[page[1] - 1]);
  else if (e.key === "?") {
    openSheet(
      "Keyboard shortcuts",
      `<dl class="keys">${[["N", "add anything"], ["M", "add a moment"], ["/", "search the history"], ["1–7", "open a page"], ["?", "show this list"]].map(([k, l]) => `<dt>${k}</dt><dd>${t(l)}</dd>`).join("")}</dl>`
    );
  } else if (e.code === "KeyN") openAdd();
  else if (e.code === "KeyM" && canEdit()) startMoment();
  else if (e.key === "/" || (e.code === "Slash" && !e.shiftKey)) {
    showTab("history");
    $("history-search").focus();
  } else return;
  e.preventDefault();
});

applyStaticTranslations(); // once more, now with the strings above
