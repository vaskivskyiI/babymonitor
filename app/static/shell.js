// The frame around the pages: light or dark, adding anything from any page,
// the day at a glance and keyboard shortcuts. The styles are in style.css.

Object.assign(I18N.uk, {
  "More": "Ще",
  "Light or dark": "Світла чи темна тема",
  "Appearance": "Вигляд",
  "Colours": "Кольори",
  "Navy": "Синя",
  "Forest": "Лісова",
  "Plum": "Сливова",
  "Graphite": "Графітова",
  "😴 Likely next sleep, 15 minutes before": "😴 Імовірний наступний сон, за 15 хвилин",
  "🍼 Likely next feeding, 15 minutes before": "🍼 Імовірне наступне годування, за 15 хвилин",
  "By the usual times of the last two weeks, between 7:00 and 22:00 and not while your child sleeps.": "За звичним часом останніх двох тижнів, з 7:00 до 22:00 і не тоді, коли дитина спить.",
  "🖼️ Show the child's photo instead of the app's icon": "🖼️ Показувати фото дитини замість значка застосунку",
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
  "Compare days": "Порівняти дні",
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

// name, main colour and accent, for the samples in Settings; the themes
// themselves are in style.css
const COLOR_THEMES = { navy: ["Navy", "#2b3c5b", "#b8965a"], forest: ["Forest", "#2a4a3a", "#b08d57"], plum: ["Plum", "#573049", "#b98a6e"], graphite: ["Graphite", "#34363b", "#9a8f7f"] };
const colorChoice = () => (COLOR_THEMES[localStorage.getItem("mc_colors")] ? localStorage.getItem("mc_colors") : "navy");

const systemDark = matchMedia("(prefers-color-scheme: dark)");

function themeChoice() {
  const choice = localStorage.getItem("mc_theme");
  return ["light", "dark"].includes(choice) ? choice : "auto";
}

// Notifications are shown by the service worker, which can't read localStorage.
async function keepPushLook() {
  const look = { icon: themedFile("/static/icon-192.png"), photo: !!localStorage.getItem("mc_push_photo") };
  try {
    await (await caches.open("mychild-look")).put("/look", new Response(JSON.stringify(look)));
  } catch (err) {
    // no caches here: the usual icon
  }
}

function applyTheme() {
  const choice = themeChoice();
  document.documentElement.dataset.theme = choice === "auto" ? (systemDark.matches ? "dark" : "light") : choice;
  const colors = (document.documentElement.dataset.colors = colorChoice());
  useThemedFiles(); // in index.html
  keepPushLook();
  showChildPhoto(); // or the icon, while there is none
  document.querySelector('meta[name="theme-color"]').content = getComputedStyle(document.documentElement).getPropertyValue("--bg").trim();
  $("theme-choice").innerHTML = [["auto", "Auto"], ["light", "Light"], ["dark", "Dark"]]
    .map(([v, l]) => `<button type="button" data-theme-choice="${v}" class="${v === choice ? "active" : ""}" aria-pressed="${v === choice}">${t(l)}</button>`)
    .join("");
  $("color-choice").innerHTML = Object.entries(COLOR_THEMES)
    .map(([v, [l, one, two]]) => `<button type="button" data-colors-choice="${v}" aria-pressed="${v === colors}"><i style="--one:${one};--two:${two}"></i>${t(l)}</button>`)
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
$("color-choice").addEventListener("click", (e) => {
  const choice = e.target.closest("button")?.dataset.colorsChoice;
  if (!choice) return;
  if (choice === "navy") localStorage.removeItem("mc_colors");
  else localStorage.setItem("mc_colors", choice);
  applyTheme();
  $("color-choice").querySelector(`[data-colors-choice="${choice}"]`).focus();
});
$("lang-switcher").addEventListener("change", applyTheme); // its words
applyTheme();

// ---------- the sheet ----------

let sheetOpener = null;

function openSheet(title, html) {
  if ($("sheet-backdrop").classList.contains("hidden")) sheetOpener = document.activeElement; // not when one sheet follows another
  $("sheet-title").textContent = t(title);
  $("sheet-body").innerHTML = html;
  $("sheet-backdrop").classList.remove("hidden", "of-day");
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
      .join("")}</div>${otherKindsHtml()}`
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
  if (todayLayout().hidden.has("ribbon")) return;
  const day = ribbonDay();
  const request = ++ribbon.request;
  const since = new Date(+day - 16 * 3600000); // a sleep that began the evening before
  try {
    const [events] = await Promise.all([api(`/api/events?since=${since.toISOString()}&until=${new Date(+dayAfter(day) - 1).toISOString()}&limit=500`, { keep: false }), ribbon.back ? null : loadLikely()]);
    if (request === ribbon.request) Object.assign(ribbon, { events, shownFor: +day });
    $("ribbon").classList.remove("hidden");
  } catch (err) {
    if (!ribbon.events) $("ribbon").classList.add("hidden"); // else what was there stays
  }
}

function renderRibbon() {
  const day = ribbonDay();
  if (!ribbon.events || ribbon.shownFor !== +day) return;
  const { html, totals, now } = dayMarks(ribbon.events, day, ribbon.back ? dayAfter(day) : Date.now());
  const title = ribbon.back === 0 ? t("Today") : ribbon.back === 1 ? t("Yesterday") : day.toLocaleDateString(locale(), { weekday: "long", day: "numeric", month: "long" });
  const legend = state.knownTypes
    .filter((ct) => totals.has(ct.key))
    .map((ct) => `<span ${catAttr(ct.key)}><i></i>${esc(t(ct.label))} <b>${ct.has_start_end ? fmtDurationMinutes(totals.get(ct.key).minutes) : totals.get(ct.key).n}</b></span>`);
  setHtml(
    $("ribbon"),
    `<div class="rb-head"><h2>${esc(title)}</h2>
      <button type="button" class="link-btn" data-all-days>${t("Compare days")}</button>
      <button type="button" class="icon-btn" data-day-step="1" aria-label="${t("Day before")}" title="${t("Day before")}">${icon("left")}</button>
      <button type="button" class="icon-btn" data-day-step="-1" ${ribbon.back ? "" : "disabled"} aria-label="${t("Day after")}" title="${t("Day after")}">${icon("right")}</button></div>
    <div class="rb-track" data-day-open role="button" tabindex="0" title="${t("Open this day's entries")}" aria-label="${t("Open this day's entries")}">${HOURS_HTML}<div class="rb-sky">${html}${
      ribbon.back ? "" : `<span class="rb-ahead" style="left:${now}"></span>`
    }</div>${ribbon.back ? "" : `<span class="rb-now" style="left:${now}"></span>`}</div>
    <div class="rb-legend">${legend.join("") || `<span class="muted">${t("Nothing recorded on this day.")}</span>`}</div>${ribbon.back ? "" : likelyNextHtml()}`
  );
}

$("ribbon").addEventListener("click", async (e) => {
  const step = e.target.closest("[data-day-step]");
  if (e.target.closest("[data-all-days]")) return showTab("days");
  if (step) {
    ribbon.back = Math.max(0, ribbon.back + Number(step.dataset.dayStep));
    await loadRibbon();
    renderRibbon();
  } else if (e.target.closest("[data-day-open]")) {
    openDay(isoDay(ribbonDay()));
  }
});
$("ribbon").addEventListener("keydown", (e) => {
  if (!e.target.matches("[data-day-open]") || !["Enter", " "].includes(e.key)) return;
  e.preventDefault();
  openDay(isoDay(ribbonDay()));
});

// ---------- keyboard ----------
// By the place on the keyboard, so they work in any layout.

const SHORTCUT_PAGES = ["dashboard", "tracking", "story", "milestones", "health", "competition", "settings"];

document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") return e.defaultPrevented ? undefined : closeSheet(); // a form over it goes first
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
