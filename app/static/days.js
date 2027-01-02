// Days one under the other as strips, to see the rhythm of sleep and feeds,
// and two days side by side. The strip itself is drawn by dayMarks(), which
// the Today page (shell.js) uses as well.

Object.assign(I18N.uk, {
  "Days": "Дні",
  "1 week": "1 тиждень",
  "2 weeks": "2 тижні",
  "4 weeks": "4 тижні",
  "Earlier": "Раніше",
  "Later": "Пізніше",
  "Tap two days to compare them.": "Торкніться двох днів, щоб порівняти їх.",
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
    return `<button type="button" class="day-row ${[0, 6].includes(d.getDay()) ? "weekend" : ""}" data-day="${iso}" aria-pressed="${slot >= 0}" aria-label="${esc(d.toLocaleDateString(locale(), { weekday: "long", day: "numeric", month: "long" }))}">
      <span class="day-name"><b>${esc(d.toLocaleDateString(locale(), { weekday: "short" }))}</b> ${esc(short(iso))}</span>
      <span class="rb-sky">${html}${iso === todayIso() ? `<span class="rb-ahead" style="left:${now}"></span>` : ""}</span>
      <span class="day-sum">${sleep ? fmtDurationMinutes(sleep) : ""}</span></button>`;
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
      <div class="day-rows ${dv.range > 7 ? "dense" : ""}"><div class="day-row day-hours" aria-hidden="true"><span></span><span class="rb-hours">${HOURS_HTML}</span><span class="day-sum">${seen.has("sleep") ? esc(t(choreType("sleep").label)) : ""}</span></div>${rows.join("")}</div>
      <p class="field-help">${t(seen.size ? "Tap two days to compare them." : "Nothing recorded on these days.")}</p>
    </section>${compareHtml()}`
  );
}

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
  const head = (d, i) => `<div class="cmp-day"><input type="date" value="${d.iso}" max="${today}" data-pair="${i}" aria-label="${t(i ? "Second day" : "First day")}">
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
  const { daysBack, daysRange, kindOff, day } = b.dataset;
  if (daysBack) {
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
