// Days one under the other as strips, to see the rhythm of sleep and feeds,
// two days side by side, what a day is usually like, and the entries of one
// day to correct or complete them. The strip itself is drawn by dayMarks(), which
// the Today page (shell.js) uses as well.

Object.assign(I18N.uk, {
  "Days": "Дні",
  "1 week": "1 тиждень",
  "2 weeks": "2 тижні",
  "4 weeks": "4 тижні",
  "Earlier": "Раніше",
  "Later": "Пізніше",
  "Tap two days to compare them, or the arrow to open a day.": "Торкніться двох днів, щоб порівняти їх, або стрілки, щоб відкрити день.",
  "Open this day's entries": "Відкрити записи цього дня",
  "Entries": "Записи",
  "Add to this day": "Додати до цього дня",
  "Began the evening before": "Почалося напередодні ввечері",
  "{x} a day": "{x} на день",
  "Usually {times}": "Зазвичай {times}",
  "No usual time.": "Без сталого часу.",
  "{time} · on {n} of {m} days": "{time} · {n} з {m} днів",
  "from {n} days": "за {n} дн.",
  "The stronger the colour, the more often at that time. Today is not counted.": "Що насиченіший колір, то частіше це буває в цей час. Сьогоднішній день не враховано.",
  "A typical day appears once three full days have entries.": "Типова доба з'явиться, коли будуть записи за три повні дні.",
  "Compare": "Порівняння",
  "Difference": "Різниця",
  "Both days until {time}.": "Обидва дні до {time}.",
  "First day": "Перший день",
  "Second day": "Другий день",
  "longest": "найдовше",
  "times": "разів",
  "Nothing recorded on these days.": "За ці дні нічого не записано.",
});

const NEXT_DAY = (d) => new Date(d.getFullYear(), d.getMonth(), d.getDate() + 1);
const SLEEP_BEFORE_MS = 16 * 3600000; // a sleep that began the evening before

// What happened from `day` until `until`: bands and marks for the strip, and
// the sums per kind {n, minutes, longest, sums: {field: amount}}.
function dayMarks(events, day, until, skip = new Set()) {
  const end = NEXT_DAY(day);
  const at = (ms) => `${(((ms - day) / (end - day)) * 100).toFixed(3)}%`;
  const totals = new Map();
  const total = (key) => totals.get(key) || totals.set(key, { n: 0, minutes: 0, longest: 0, sums: {} }).get(key);
  let bands = "";
  let ticks = "";
  for (const ev of events) {
    const ct = choreType(ev.chore_type);
    const start = +new Date(ev.timestamp);
    if (!ct || start >= until) continue;
    const words = () => (ev.summary ? plainSummary(ev, ct.icon) : [t(ct.label), ...ct.fields.filter((f) => f.type === "number" && ev.data[f.name] && f.display !== "duration").map((f) => fmtFieldValue(f, ev.data[f.name]))].join(" · "));
    if (ct.has_start_end) {
      const stop = ev.data.ended_at ? +new Date(ev.data.ended_at) : Date.now();
      const from = Math.max(start, +day);
      const to = Math.min(stop, +until);
      if (to <= from || (!ev.data.ended_at && Date.now() - start > DAY_MS)) continue; // never ended: says nothing about this day
      const sum = total(ev.chore_type);
      const minutes = (to - from) / 60000;
      sum.n += 1;
      sum.minutes += minutes;
      sum.longest = Math.max(sum.longest, minutes);
      if (skip.has(ev.chore_type)) continue;
      bands += `<span ${catAttr(ev.chore_type, `rb-sleep ${ev.data.ended_at ? "" : "open"}`, `left:${at(from)};width:${(((to - from) / (end - day)) * 100).toFixed(3)}%`)} title="${esc(
        `${fmtClockTime(ev.timestamp)}–${ev.data.ended_at ? fmtClockTime(ev.data.ended_at) : ""} · ${words()}`
      )}"></span>`;
    } else if (start >= +day) {
      const sum = total(ev.chore_type);
      sum.n += 1;
      for (const f of ct.fields) if (f.numeric_stat && f.type === "number" && f.stat_agg === "sum" && f.display !== "duration" && ev.data[f.name]) sum.sums[f.name] = (sum.sums[f.name] || 0) + ev.data[f.name];
      if (skip.has(ev.chore_type)) continue;
      ticks += `<span ${catAttr(ev.chore_type, "rb-tick", `left:${at(start)}`)} title="${esc(`${fmtClockTime(ev.timestamp)} · ${words()}`)}"></span>`;
    }
  }
  return { html: bands + ticks, totals, now: at(Math.min(until, +end)) };
}

const HOURS_HTML = [0, 6, 12, 18, 24].map((h) => `<span class="rb-hour ${h === 24 ? "end" : ""}" style="left:${(h / 24) * 100}%">${String(h).padStart(2, "0")}</span>`).join("");

// ---------- the page ----------

const DAY_RANGES = [[7, "1 week"], [14, "2 weeks"], [28, "4 weeks"]];
const dv = {
  range: Number(localStorage.getItem("mc_days_range")) || 7,
  off: new Set(JSON.parse(localStorage.getItem("mc_days_off") || "[]")), // kinds not drawn
  back: 0, // how many ranges before the newest one
  events: null,
  first: null,
  pair: null, // the two days compared, ISO
  more: new Map(), // compared days outside the range
  request: 0,
};

const shiftDay = (iso, n) => {
  const d = parseDay(iso);
  return isoDay(new Date(d.getFullYear(), d.getMonth(), d.getDate() + n));
};

const dayEvents = (first, last) =>
  api(`/api/day-events?since=${new Date(parseDay(first) - SLEEP_BEFORE_MS).toISOString()}&until=${new Date(NEXT_DAY(parseDay(last)) - 1).toISOString()}`, { keep: false });

async function loadDays() {
  const request = ++dv.request;
  const last = shiftDay(todayIso(), -dv.back * dv.range);
  const first = shiftDay(last, 1 - dv.range);
  dv.pair ||= [shiftDay(todayIso(), -1), todayIso()];
  const outside = [...new Set(dv.pair)].filter((d) => d < first || d > last);
  try {
    const [events, ...others] = await Promise.all([dayEvents(first, last), ...outside.map((d) => dayEvents(d, d))]);
    if (request !== dv.request) return; // a later tap won
    Object.assign(dv, { events, first, more: new Map(outside.map((d, i) => [d, others[i]])) });
  } catch (err) {
    if (request === dv.request) {
      if (!dv.events) $("days-body").innerHTML = `<p class="muted-note">${esc(err.message)}</p>`;
      else failed(err);
    }
    return;
  }
  renderDays();
}

const eventsOfDay = (iso) => dv.more.get(iso) || dv.events;
const untilOf = (iso) => Math.min(NEXT_DAY(parseDay(iso)), Date.now());

function renderDays() {
  const days = Array.from({ length: dv.range }, (_, i) => shiftDay(dv.first, i));
  const last = days[days.length - 1];
  const short = (iso, o) => parseDay(iso).toLocaleDateString(locale(), { day: "numeric", month: "short", ...o });
  const seen = new Set();
  const rows = days.map((iso) => {
    const { html, totals, now } = dayMarks(eventsOfDay(iso), parseDay(iso), untilOf(iso), dv.off);
    totals.forEach((_, key) => seen.add(key));
    const sleep = totals.get("sleep")?.minutes;
    const slot = dv.pair.indexOf(iso);
    const d = parseDay(iso);
    return `<div class="day-line"><button type="button" class="day-row ${[0, 6].includes(d.getDay()) ? "weekend" : ""}" data-day="${iso}" aria-pressed="${slot >= 0}" aria-label="${esc(d.toLocaleDateString(locale(), { weekday: "long", day: "numeric", month: "long" }))}">
      <span class="day-name"><b>${esc(d.toLocaleDateString(locale(), { weekday: "short" }))}</b> ${esc(short(iso))}</span>
      <span class="rb-sky">${html}${iso === todayIso() ? `<span class="rb-ahead" style="left:${now}"></span>` : ""}</span>
      <span class="day-sum">${sleep ? fmtDurationMinutes(sleep) : ""}</span></button>${openDayButton(iso)}</div>`;
  });
  setHtml(
    $("days-body"),
    `<section class="ribbon days-box">
      <div class="rb-head"><h2>${esc(`${short(days[0])} – ${short(last, { year: "numeric" })}`)}</h2>
        <button type="button" class="icon-btn" data-days-back="1" aria-label="${t("Earlier")}" title="${t("Earlier")}">${icon("left")}</button>
        <button type="button" class="icon-btn" data-days-back="-1" ${dv.back ? "" : "disabled"} aria-label="${t("Later")}" title="${t("Later")}">${icon("right")}</button></div>
      <div class="segmented" role="group">${DAY_RANGES.map(([n, l]) => `<button type="button" data-days-range="${n}" class="${n === dv.range ? "active" : ""}" aria-pressed="${n === dv.range}">${t(l)}</button>`).join("")}</div>
      <div class="chip-row kind-chips" role="group" aria-label="${t("Type")}">${state.knownTypes
        .filter((ct) => seen.has(ct.key))
        .map((ct) => `<button type="button" ${catAttr(ct.key, "chip kind-chip")} data-kind-off="${esc(ct.key)}" aria-pressed="${!dv.off.has(ct.key)}"><i></i>${esc(t(ct.label))}</button>`)
        .join("")}</div>
      <div class="day-rows ${dv.range > 7 ? "dense" : ""}"><div class="day-line" aria-hidden="true"><div class="day-row day-hours"><span></span><span class="rb-hours">${HOURS_HTML}</span><span class="day-sum">${seen.has("sleep") ? esc(t(choreType("sleep").label)) : ""}</span></div><i></i></div>${rows.join("")}</div>
      <p class="field-help">${t(seen.size ? "Tap two days to compare them, or the arrow to open a day." : "Nothing recorded on these days.")}</p>
    </section>${typicalHtml(days)}${compareHtml()}`
  );
}

const openDayButton = (iso) => `<button type="button" class="icon-btn" data-entries="${iso}" title="${t("Open this day's entries")}" aria-label="${t("Open this day's entries")}: ${esc(parseDay(iso).toLocaleDateString(locale(), { day: "numeric", month: "long" }))}">${icon("right")}</button>`;

// ---------- a typical day ----------
// For every quarter of an hour: on how many of the days it happened then.

const SLOT = 15;
const SLOTS = 1440 / SLOT;
const NEAR_SLOTS = 2; // a feed counts for the half hour around it
const clockOf = (min) => fmtClockTime(new Date(2001, 0, 1, 0, min)).replace(/\s/g, "\u00a0"); // "4:20 PM" stays together

// Map of kind -> {days, slots, times, n, minutes} over the full days given.
function usualDay(events, days) {
  const kinds = new Map();
  const spans = days.map((iso) => [iso, +parseDay(iso), +NEXT_DAY(parseDay(iso))]);
  const minuteOf = (ms) => {
    const d = new Date(ms);
    return d.getHours() * 60 + d.getMinutes();
  };
  for (const [iso, from, to] of spans) {
    const marked = new Map(); // kind -> its slots on this day, so that two in one slot count once
    for (const ev of events) {
      const ct = choreType(ev.chore_type);
      const start = +new Date(ev.timestamp);
      if (!ct || start >= to) continue;
      let first, last, minutes = 0;
      if (ct.has_start_end) {
        const end = ev.data.ended_at ? +new Date(ev.data.ended_at) : Date.now();
        if (end <= from || (!ev.data.ended_at && end - start > DAY_MS)) continue;
        const [a, b] = [Math.max(start, from), Math.min(end, to)];
        minutes = (b - a) / 60000;
        first = Math.round(minuteOf(a) / SLOT);
        last = (b === to ? SLOTS : Math.round(minuteOf(b) / SLOT)) - 1;
      } else {
        if (start < from) continue;
        const slot = Math.floor(minuteOf(start) / SLOT);
        first = slot - NEAR_SLOTS;
        last = slot + NEAR_SLOTS;
      }
      const k = kinds.get(ct.key) || kinds.set(ct.key, { ct, days: new Set(), slots: new Array(SLOTS).fill(0), times: [], n: 0, minutes: 0 }).get(ct.key);
      k.days.add(iso);
      k.n += 1;
      k.minutes += minutes;
      if (!ct.has_start_end) k.times.push(minuteOf(start));
      const mine = marked.get(ct.key) || marked.set(ct.key, new Set()).get(ct.key);
      for (let i = Math.max(0, first); i <= Math.min(SLOTS - 1, last); i++) mine.add(i);
    }
    marked.forEach((slots, key) => slots.forEach((i) => (kinds.get(key).slots[i] += 1)));
  }
  return kinds;
}

// "20:15–06:45": when it goes on on at least half of the days.
function usualSpans({ slots, days }) {
  const on = slots.map((n) => n * 2 >= days.size);
  for (let i = 1; i < SLOTS - 1; i++) if (!on[i] && on[i - 1] && on[i + 1]) on[i] = true; // a short break
  if (on.every(Boolean)) return [];
  const spans = [];
  for (let i = 0; i < SLOTS; i++) {
    if (!on[i] || on[(i + SLOTS - 1) % SLOTS]) continue; // not where one begins; over midnight is one
    let n = 1;
    while (on[(i + n) % SLOTS]) n += 1;
    if (n > 1) spans.push([i, n]);
  }
  return spans.map(([i, n]) => `${clockOf(i * SLOT)}–${clockOf(((i + n) % SLOTS) * SLOT)}`);
}

// The times it happens around on most days, from the clearest on.
function usualTimes({ slots, days, times }) {
  const enough = days.size * (days.size < 10 ? 0.75 : 0.6); // few days agree by chance more easily
  const left = slots.map((n, i) => [n, i]).filter(([n]) => n >= enough);
  const found = [];
  while (left.length) {
    const top = Math.max(...left.map(([n]) => n));
    const best = left.filter(([n]) => n === top);
    const middle = best[Math.floor(best.length / 2)][1];
    const around = times.filter((m) => Math.abs(m / SLOT - middle - 0.5) <= NEAR_SLOTS + 0.5).sort((a, b) => a - b);
    found.push(Math.round(around[Math.floor(around.length / 2)] / 5) * 5);
    for (let i = left.length - 1; i >= 0; i--) if (Math.abs(left[i][1] - middle) <= NEAR_SLOTS * 2) left.splice(i, 1);
  }
  return found.sort((a, b) => a - b).map(clockOf);
}

function typicalHtml(days) {
  const full = days.filter((iso) => iso < todayIso());
  const kinds = usualDay(dv.events, full);
  const withEntries = new Set([...kinds.values()].flatMap((k) => [...k.days])).size;
  const number = (v) => v.toLocaleString(locale(), { maximumFractionDigits: 1 });
  const rows = state.knownTypes
    .map((ct) => kinds.get(ct.key))
    .filter((k) => k && k.days.size >= 3 && k.days.size * 2 >= withEntries && !dv.off.has(k.ct.key))
    .map((k) => {
      const size = k.days.size;
      let strip = "";
      for (let i = 0, n; i < SLOTS; i += n) {
        for (n = 1; k.slots[i + n] === k.slots[i]; ) n += 1;
        if (k.slots[i])
          strip += `<span style="left:${(i / SLOTS) * 100}%;width:${(n / SLOTS) * 100}%;background:color-mix(in srgb, var(--cat) ${Math.round((k.slots[i] / size) * 100)}%, transparent)" title="${esc(
            fill("{time} · on {n} of {m} days", { time: `${clockOf(i * SLOT)}–${clockOf(((i + n) % SLOTS) * SLOT)}`, n: k.slots[i], m: size })
          )}"></span>`;
      }
      const usual = k.ct.has_start_end ? usualSpans(k) : usualTimes(k);
      const much = k.ct.has_start_end ? fmtDurationMinutes(k.minutes / size) : `${number(k.n / size)}×`;
      return `<div ${catAttr(k.ct.key, "typ-row")}><div class="typ-head"><span class="cmp-name"><i></i>${esc(t(k.ct.label))}</span><b>${esc(fill("{x} a day", { x: much }))}</b></div>
        <div class="typ-strip">${strip}</div><p>${esc(usual.length ? fill("Usually {times}", { times: usual.join(", ") }) : t("No usual time."))}</p></div>`;
    });
  return `<details class="ribbon typ-box" ${localStorage.getItem("mc_days_typical") === "closed" ? "" : "open"}><summary><h2>${t("Typical day")}</h2>${rows.length ? `<small>${fill("from {n} days", { n: withEntries })}</small>` : ""}${icon("down")}</summary>
    ${rows.length ? `<div class="typ-rows">${rows.join("")}</div><p class="field-help">${t("The stronger the colour, the more often at that time. Today is not counted.")}</p>` : `<p class="muted-note">${t("A typical day appears once three full days have entries.")}</p>`}</details>`;
}
$("days-body").addEventListener("toggle", (e) => e.target.matches(".typ-box") && localStorage.setItem("mc_days_typical", e.target.open ? "open" : "closed"), true); // does not bubble

// ---------- the entries of one day ----------

const sheetDay = { iso: null, events: [], request: 0 };
const daySheetOpen = () => !$("sheet-backdrop").classList.contains("hidden") && $("sheet-backdrop").classList.contains("of-day");

function openDay(iso) {
  sheetDay.iso = iso;
  openSheet("The day", `<p class="muted-note">${t("Loading…")}</p>`);
  $("sheet-backdrop").classList.add("of-day");
  return loadDaySheet();
}

// After a change, and when another day is chosen.
function refreshDaySheet() {
  if (daySheetOpen()) loadDaySheet();
}

async function loadDaySheet() {
  const { iso } = sheetDay;
  const request = ++sheetDay.request;
  const day = parseDay(iso);
  $("sheet-title").textContent = day.toLocaleDateString(locale(), { weekday: "long", day: "numeric", month: "long" });
  try {
    const since = new Date(day - SLEEP_BEFORE_MS).toISOString();
    const events = await api(`/api/events?since=${since}&until=${new Date(NEXT_DAY(day) - 1).toISOString()}&limit=500`, { keep: false });
    if (request !== sheetDay.request || !daySheetOpen()) return;
    sheetDay.events = events.filter((ev) => {
      const start = +new Date(ev.timestamp);
      if (start >= +day) return true;
      if (!choreType(ev.chore_type)?.has_start_end) return false;
      return ev.data.ended_at ? new Date(ev.data.ended_at) > day : Date.now() - start < DAY_MS;
    });
    sheetDay.events.sort((a, b) => new Date(a.timestamp) - new Date(b.timestamp));
  } catch (err) {
    if (request === sheetDay.request && daySheetOpen()) $("sheet-body").innerHTML = `<p class="muted-note">${esc(err.message)}</p>`;
    return;
  }
  const today = iso === todayIso();
  const { html, now } = dayMarks(sheetDay.events, day, untilOf(iso));
  const before = sheetDay.events.filter((ev) => new Date(ev.timestamp) < day);
  const list = (events) => (events.length ? `<div class="history-rows">${events.map(historyRowHtml).join("")}</div>` : "");
  const step = (by, name, label, off) => `<button type="button" class="icon-btn" data-sheet-day="${by}" ${off ? "disabled" : ""} title="${t(label)}" aria-label="${t(label)}">${icon(name)}</button>`;
  $("sheet-body").innerHTML = `<div class="day-nav">${step(-1, "left", "Day before")}<div class="rb-track"><div class="rb-sky">${html}${today ? `<span class="rb-ahead" style="left:${now}"></span>` : ""}</div>${HOURS_HTML}</div>${step(1, "right", "Day after", today)}</div>
    <div class="day-list">${before.length ? `<p class="day-note">${t("Began the evening before")}</p>${list(before)}<p class="day-note"></p>` : ""}${list(sheetDay.events.slice(before.length))}</div>
    ${sheetDay.events.length ? "" : `<p class="muted-note">${t("Nothing recorded on this day.")}</p>`}
    ${canEdit() ? `<p class="day-note">${t("Add to this day")}</p><div class="day-add">${state.choreTypes.map((ct) => `<button type="button" class="chip" data-day-add="${esc(ct.key)}">${esc(ct.icon)} ${esc(t(ct.label))}</button>`).join("")}</div>` : ""}
    <button type="button" class="link-btn" data-day-history>${t("Open this day in the history")}</button>`;
}

$("sheet-body").addEventListener("click", (e) => {
  const b = e.target.closest("button");
  if (!b || !daySheetOpen()) return;
  const { iso } = sheetDay;
  if (b.dataset.sheetDay) {
    sheetDay.iso = shiftDay(iso, Number(b.dataset.sheetDay));
    loadDaySheet().then(() => $("sheet-body").querySelector(`[data-sheet-day="${b.dataset.sheetDay}"]`)?.focus());
  } else if (b.dataset.dayAdd) {
    // midday for a day gone by: the time has to be set anyway
    const d = parseDay(iso);
    openForm(b.dataset.dayAdd, "new", null, iso === todayIso() ? new Date() : new Date(d.getFullYear(), d.getMonth(), d.getDate(), 12));
    $("modal-form").querySelector('[type="datetime-local"]')?.focus();
  } else if (b.matches("[data-day-history]")) {
    closeSheet();
    hist.date = iso === todayIso() ? "" : iso;
    $("history-date").value = hist.date;
    hist.events = [];
    showTab("history");
  } else {
    const id = b.closest("[data-event]")?.dataset.event;
    const ev = id && sheetDay.events.find((x) => String(x.id) === id);
    if (!ev) return;
    if (b.matches(".del-btn")) deleteEvent(ev.id, ev);
    else if (choreType(ev.chore_type)) openForm(ev.chore_type, "edit", ev);
  }
});

// "+1h 20m", "−3", or a dash when they are the same
function differenceText(a, b, words) {
  const d = b - a;
  return Math.abs(d) < 0.5 ? "–" : `${d > 0 ? "+" : "−"}${words(Math.abs(d))}`;
}

function compareHtml() {
  const today = todayIso();
  const now = new Date();
  const partial = dv.pair.includes(today) && dv.pair[0] !== dv.pair[1];
  const until = (iso) => {
    const d = parseDay(iso);
    return partial ? +new Date(d.getFullYear(), d.getMonth(), d.getDate(), now.getHours(), now.getMinutes(), now.getSeconds()) : untilOf(iso);
  };
  const [a, b] = dv.pair.map((iso) => {
    const day = parseDay(iso);
    // the strip shows the whole day, the sums only what both days have had
    return { iso, strip: dayMarks(eventsOfDay(iso), day, untilOf(iso), dv.off).html, totals: dayMarks(eventsOfDay(iso), day, until(iso)).totals, at: dayMarks([], day, until(iso)).now };
  });
  const rows = [];
  for (const ct of state.knownTypes) {
    const [x, y] = [a.totals.get(ct.key), b.totals.get(ct.key)];
    if (!x && !y) continue;
    const row = (label, get, words, main) => {
      const [v, w] = [x ? get(x) : 0, y ? get(y) : 0];
      rows.push(`<tr class="${main ? "main" : ""}"><th scope="row">${label}</th><td>${v ? words(v) : "–"}</td><td>${w ? words(w) : "–"}</td><td class="diff">${differenceText(v, w, words)}</td></tr>`);
    };
    const name = `<span ${catAttr(ct.key, "cmp-name")}><i></i>${esc(t(ct.label))}</span>`;
    const count = (v) => String(Math.round(v));
    if (ct.has_start_end) {
      row(name, (s) => s.minutes, fmtDurationMinutes, true);
      row(t("longest"), (s) => s.longest, fmtDurationMinutes);
      row(t("times"), (s) => s.n, count);
    } else {
      row(name, (s) => s.n, (v) => `${count(v)}×`, true);
      for (const f of ct.fields) if (x?.sums[f.name] || y?.sums[f.name]) row(esc(t(f.label)), (s) => s.sums[f.name] || 0, (v) => esc(fmtFieldValue(f, round1(v))));
    }
  }
  const head = (d, i) => `<div class="cmp-day"><div class="cmp-top"><input type="date" value="${d.iso}" max="${today}" data-pair="${i}" aria-label="${t(i ? "Second day" : "First day")}"><button type="button" class="link-btn" data-entries="${d.iso}">${t("Entries")}</button></div>
    <div class="rb-track"><div class="rb-sky">${d.strip}</div>${HOURS_HTML}${partial ? `<span class="rb-now" style="left:${d.at}"></span>` : ""}</div></div>`;
  const dayWord = (d) => esc(parseDay(d.iso).toLocaleDateString(locale(), { weekday: "short", day: "numeric", month: "short" }));
  return `<section class="ribbon cmp-box"><h2>${t("Compare")}</h2><div class="cmp-days">${head(a, 0)}${head(b, 1)}</div>
    ${
      rows.length
        ? `<table class="cmp-table"><thead><tr><td></td><th scope="col">${dayWord(a)}</th><th scope="col">${dayWord(b)}</th><th scope="col">${t("Difference")}</th></tr></thead><tbody>${rows.join("")}</tbody></table>`
        : `<p class="muted-note">${t("Nothing recorded on these days.")}</p>`
    }${partial ? `<p class="field-help">${fill("Both days until {time}.", { time: fmtClockTime(now) })}</p>` : ""}</section>`;
}

$("days-body").addEventListener("click", (e) => {
  const b = e.target.closest("button");
  if (!b) return;
  const { daysBack, daysRange, kindOff, day, entries } = b.dataset;
  if (entries) openDay(entries);
  else if (daysBack) {
    dv.back = Math.max(0, dv.back + Number(daysBack));
    loadDays();
  } else if (daysRange) {
    Object.assign(dv, { range: Number(daysRange), back: 0 });
    localStorage.setItem("mc_days_range", daysRange);
    loadDays();
  } else if (kindOff) {
    dv.off[dv.off.has(kindOff) ? "delete" : "add"](kindOff);
    localStorage.setItem("mc_days_off", JSON.stringify([...dv.off]));
    renderDays();
    $("days-body").querySelector(`[data-kind-off="${CSS.escape(kindOff)}"]`)?.focus();
  } else if (day && !dv.pair.includes(day)) {
    dv.pair = [dv.latest || todayIso(), day].sort(); // the one chosen just before stays
    dv.latest = day;
    loadDays().then(() => $("days-body").querySelector(`[data-day="${day}"]`)?.focus({ preventScroll: true }));
  }
});
$("days-body").addEventListener("change", (e) => {
  const i = e.target.dataset.pair;
  if (i == null || !e.target.value || e.target.value > todayIso()) return;
  dv.pair = dv.pair.map((d, n) => (n === Number(i) ? e.target.value : d));
  dv.latest = e.target.value;
  loadDays();
});
