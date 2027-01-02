// Statistics: everything ever recorded, added up.

Object.assign(I18N.uk, {
  "All together": "Усе разом",
  "since {date}": "з {date}",
  "Times": "Разів",
  "Since the beginning": "Від самого початку",
  "This month": "Цей місяць",
  "Last month": "Минулий місяць",
  "The last 30 days": "Останні 30 днів",
  "This year": "Цей рік",
  "before: {x}": "раніше: {x}",
  "Compared with {from} – {to}": "Порівняно з {from} – {to}",
  "Nothing recorded in this time.": "За цей час нічого не записано.",
  "Lately": "Останнім часом",
  "Month by month": "Місяць за місяцем",
  "What to show": "Що показати",
  "Compare with": "Порівняти з",
  "compared with": "порівняно з",
  "nothing": "нічим",
  "Calendar years": "Календарні роки",
  "Years of life": "Роки життя",
  "month {n}": "{n}-й місяць",
  "so far": "дотепер",
  "Nothing was recorded in these years.": "За ці роки нічого не записано.",
  "Statistics": "Статистика",
  "Diapers": "Підгузки",
  "Feeds": "Годування",
  "Sleeps": "Сни",
  "about {n} a day": "близько {n} на день",
  "{n} days": "днів: {n}",
});

const TOTAL_COUNT_LABELS = { diaper: "Diapers", feeding: "Feeds", sleep: "Sleeps" };

const fmtCount = (n, digits = 0) => Number(n).toLocaleString(locale(), { maximumFractionDigits: digits });

const totalUnit = (unit) => esc((state.lang === "uk" && { ml: "мл", g: "г" }[unit]) || t(unit));

// Large sums in units one can picture: litres, kilograms, hours.
function fmtTotal(field, v) {
  const uk = state.lang === "uk";
  if (field?.display === "duration") return v < 600 ? fmtDurationMinutes(v) : `${fmtCount(v / 60)} ${uk ? "год" : "h"}`;
  const unit = field?.unit || "";
  if (unit === "ml" && v >= 1000) return `${fmtCount(v / 1000, 1)} ${uk ? "л" : "l"}`;
  if (unit === "g" && v >= 1000) return `${fmtCount(v / 1000, 1)} ${uk ? "кг" : "kg"}`;
  return `${fmtCount(v, 1)}${unit ? ` ${totalUnit(unit)}` : ""}`;
}

// {v, l, from, to, before: [from, to]}: a span, and the same length of time of
// the one before it, so that half a month is never held against a whole one.
function totalPeriods() {
  const today = todayIso();
  const month = (n) => {
    const d = parseDay(today);
    return isoDay(new Date(d.getFullYear(), d.getMonth() + n, 1));
  };
  const [first, prev, prev2] = [month(0), month(-1), month(-2)];
  const earlier = (a, b) => (a < b ? a : b);
  const gone = (from) => Math.round((parseDay(today) - parseDay(from)) / DAY_MS);
  const jan = `${today.slice(0, 4)}-01-01`;
  const out = [
    { v: "all", l: t("Since the beginning") },
    { v: "month", l: t("This month"), from: first, to: today, before: [prev, earlier(addDays(prev, gone(first)), addDays(first, -1))] },
    { v: "last", l: t("Last month"), from: prev, to: addDays(first, -1), before: [prev2, addDays(prev, -1)] },
    { v: "30", l: t("The last 30 days"), from: addDays(today, -29), to: today, before: [addDays(today, -59), addDays(today, -30)] },
    { v: "year", l: t("This year"), from: jan, to: today, before: [addYears(jan, -1), addYears(today, -1)] },
  ];
  const birth = birthIso();
  for (let n = 0; birth && addYears(birth, n) <= today; n++) {
    const from = addYears(birth, n);
    const end = addDays(addYears(birth, n + 1), -1);
    const last = addYears(birth, n - 1);
    out.push({
      v: `life-${n}`, l: n ? fill("The {n}. year", { n: n + 1 }) : t("The first year"), from, to: earlier(end, today),
      before: n ? [last, end <= today ? addDays(from, -1) : earlier(addDays(last, gone(from)), addDays(from, -1))] : null,
    });
  }
  return out;
}

const totals = { period: "all", request: 0, ever: [], of: null, a: null, b: null, drawing: 0 };

// "+12 % · before: 1,234"
function changeText(now, before, show) {
  if (!before) return "";
  const pct = Math.round((now / before - 1) * 100);
  return `<em>${pct > 0 ? "+" : pct < 0 ? "−" : "±"}${fmtCount(Math.abs(pct))} %</em> · ${fill("before: {x}", { x: show(before) })}`;
}

function totalCardHtml(ct, x, was, since = totals.period === "all") {
  const days = Math.max(1, Math.round((new Date(x.last) - new Date(x.first)) / DAY_MS) + 1);
  // rounded as far as it stays readable, and only where there is an every day
  const aDay = (v, field) => {
    const n = v / days;
    if (days < 7 || n < 0.95) return "";
    const text = field?.display === "duration" ? fmtDurationMinutes(n) : `${fmtCount(n, n < 20 ? 1 : 0)}${field?.unit ? ` ${totalUnit(field.unit)}` : ""}`;
    return fill("about {n} a day", { n: text });
  };
  const rows = [[t(TOTAL_COUNT_LABELS[ct.key] || "Times"), fmtCount(x.count), aDay(x.count), changeText(x.count, was?.count, fmtCount)]];
  for (const f of ct.fields) {
    const v = x.sums[f.name];
    if (!v) continue;
    // as good as the whole total: would say the same twice
    if (ct.key === "feeding" && /^total_(breast|formula)_amount/.test(f.name) && v === x.sums.total_amount_ml) continue;
    const nights = f.display === "duration" && v > 2880 ? fill("{n} days", { n: fmtCount(v / 1440) }) : "";
    rows.push([esc(t(f.label)), fmtTotal(f, v), [nights, aDay(v, f)].filter(Boolean).join(" · "), changeText(v, was?.sums[f.name], (b) => fmtTotal(f, b))]);
  }
  return `<button type="button" ${catAttr(ct.key, "total-card")} data-total="${esc(ct.key)}">
    <span class="total-head">${badgeHtml(ct.key, ct.icon)}<span>${esc(t(ct.label))}${since ? `<small>${fill("since {date}", { date: monthYear(x.first) })}</small>` : ""}</span></span>
    ${rows.map(([label, value, sub, change]) => `<span class="total-row"><span>${label}${sub ? `<small>${sub}</small>` : ""}${change ? `<small>${change}</small>` : ""}</span><b>${value}</b></span>`).join("")}
  </button>`;
}

async function loadTotals() {
  const box = $("totals-box");
  const request = ++totals.request;
  const periods = totalPeriods();
  const p = periods.find((x) => x.v === totals.period) || periods[0];
  const span = (from, to) => api(`/api/totals${from ? `?start=${from}&end=${to}` : ""}`).then((list) => new Map(list.map((x) => [x.key, x])));
  let all, before, ever;
  try {
    [all, before, ever] = await Promise.all([span(p.from, p.to), p.before ? span(...p.before) : new Map(), p.from ? span() : null]);
  } catch (err) {
    return; // what was there stays
  }
  if (request !== totals.request) return;
  const cards = trackedTypes().filter((ct) => all.has(ct.key)).map((ct) => totalCardHtml(ct, all.get(ct.key), before.get(ct.key)));
  if (!cards.length && p.v === "all") return void (box.innerHTML = "");
  const focused = document.activeElement?.id === "total-period";
  box.innerHTML = `<div class="totals-head"><h3 class="totals-title">${t("All together")}</h3><select id="total-period" aria-label="${t("Period")}">${periods.map((x) => `<option value="${x.v}" ${x === p ? "selected" : ""}>${esc(x.l)}</option>`).join("")}</select></div>
    ${p.before && before.size ? `<p class="push-note">${fill("Compared with {from} – {to}", { from: dayWithYear(`${p.before[0]}T12:00`), to: dayWithYear(`${p.before[1]}T12:00`) })}</p>` : ""}
    ${cards.length ? `<div class="total-grid">${cards.join("")}</div>` : `<p class="muted-note">${t("Nothing recorded in this time.")}</p>`}<section id="month-chart" class="month-chart"></section><h3 class="totals-title">${t("Lately")}</h3>`;
  $("total-period").onchange = (e) => {
    totals.period = e.target.value;
    loadTotals();
  };
  if (focused) $("total-period").focus({ preventScroll: true });
  totals.ever = ever || all;
  drawMonths();
  onAll(box, "[data-total]", (b) => showStatsDetail(b.dataset.total));
}

// ---------- month by month, two years side by side ----------

// Everything that can be added up: how often, and each of its amounts.
function monthMeasures() {
  const out = [];
  for (const ct of trackedTypes()) {
    const x = totals.ever.get(ct.key);
    if (!x) continue;
    out.push({ v: `${ct.key}|`, ct, label: t(TOTAL_COUNT_LABELS[ct.key] || "Times") });
    for (const f of ct.fields) if (x.sums[f.name]) out.push({ v: `${ct.key}|${f.name}`, ct, field: f, label: t(f.label) });
  }
  return out;
}

// Calendar years with something in them, then years of life; the newest first.
function monthYears() {
  const today = todayIso();
  const firsts = [...totals.ever.values()].map((x) => new Date(x.first).getFullYear());
  const calendar = [];
  for (let y = Number(today.slice(0, 4)); y >= Math.min(...firsts); y--) calendar.push({ v: String(y), l: String(y), by: "month", now: y === Number(today.slice(0, 4)) ? Number(today.slice(5, 7)) - 1 : 12 });
  const life = [];
  const age = birthIso() && birthIso() <= today ? ageParts(birthIso(), today).months : -1;
  for (let n = Math.floor(age / 12); age >= 0 && n >= 0; n--) life.push({ v: `life-${n}`, l: n ? fill("The {n}. year", { n: n + 1 }) : t("The first year"), by: "age", life: n, now: Math.min(12, age - n * 12) });
  return [...calendar, ...life];
}

// Steps of 1, 2 or 5 that give about four lines.
function niceStep(peak) {
  const base = 10 ** Math.floor(Math.log10(peak / 4 || 1));
  return [1, 2, 5, 10].map((n) => n * base).find((s) => peak / s <= 4.5);
}

// `cols`: {name, tick, words, values: [a, b]}; a bar that isn't there is null.
function pairColumnsHtml(cols, labels, unit, width) {
  const [left, top, plot] = [40, 22, 150];
  const slot = Math.max(24, Math.min(64, (width - left) / cols.length));
  const many = labels.length;
  const bar = Math.min(20, (slot - 6) / many - 2);
  const peak = Math.max(...cols.flatMap((c) => c.values.map((v) => v || 0)));
  const step = niceStep(peak);
  const max = Math.ceil(peak / step - 1e-9) * step;
  const y = (v) => top + plot * (1 - v / max);
  const w = left + slot * cols.length;
  let svg = `<text x="${left - 6}" y="10" text-anchor="end">${esc(unit)}</text>`;
  for (let i = 0; i * step <= max * 1.001; i++) svg += `<line x1="${left}" x2="${w}" y1="${y(i * step)}" y2="${y(i * step)}" stroke="currentColor" opacity="0.12"></line><text x="${left - 6}" y="${y(i * step) + 4}" text-anchor="end">${fmtCount(i * step, 2)}</text>`;
  cols.forEach((c, i) => {
    const x0 = left + slot * i + (slot - many * (bar + 2) + 2) / 2;
    const bars = c.values.map((v, k) => {
      if (!v) return "";
      const h = Math.max(1, plot * (v / max));
      const r = Math.min(4, h, bar / 2);
      const x = x0 + k * (bar + 2);
      return `<path class="${labels[k].cls}" d="M${x} ${top + plot}V${y(v) + r}q0 ${-r} ${r} ${-r}H${x + bar - r}q${r} 0 ${r} ${r}V${top + plot}Z"></path>`;
    });
    svg += `<g data-col="${i}" tabindex="0" role="img" aria-label="${esc(`${c.name}: ${c.words}`)}"><rect class="hit" x="${left + slot * i}" y="${top}" width="${slot}" height="${plot}"></rect>${bars.join("")}<text x="${left + slot * (i + 0.5)}" y="${top + plot + 16}" text-anchor="middle">${esc(c.tick)}</text></g>`;
  });
  return `<div class="cols-chart" data-cols="${esc(JSON.stringify(cols.map((c) => [c.name, c.words])))}">
    ${many > 1 ? `<div class="chart-legend">${labels.map((s) => `<span><i class="dot ${s.cls}"></i>${esc(s.l)}</span>`).join("")}</div>` : ""}
    <div class="cols-scroll"><svg viewBox="0 0 ${w} ${top + plot + 22}" width="${w}" height="${top + plot + 22}">${svg}</svg></div><p class="cols-read" aria-hidden="true"></p></div>`;
}

async function drawMonths() {
  const box = $("month-chart");
  if (!box) return;
  const measures = monthMeasures();
  if (!measures.length) return void (box.innerHTML = "");
  const years = monthYears();
  const m = measures.find((x) => x.v === totals.of) || measures.find((x) => x.v === "feeding|total_amount_ml") || measures[0];
  // a year that has hardly begun shows nothing yet
  const a = years.find((y) => y.v === totals.a) || years.find((y) => y.by === "month" && y.now > 1) || years[0];
  const others = years.filter((y) => y.by === a.by && y !== a);
  const b = totals.b === "" ? null : others.find((y) => y.v === totals.b) || others.find((y) => years.indexOf(y) > years.indexOf(a)) || null;
  const drawing = ++totals.drawing;
  let list;
  try {
    list = await api(`/api/totals/months?key=${encodeURIComponent(m.ct.key)}&by=${a.by}`);
  } catch (err) {
    return; // what was there stays
  }
  if (drawing !== totals.drawing || !box.isConnected) return;
  const got = new Map(list.map((x) => [String(x.month), m.field ? x.sums[m.field.name] || 0 : x.count]));
  const value = (y, i) => (y ? got.get(y.by === "age" ? String(y.life * 12 + i) : `${y.v}-${String(i + 1).padStart(2, "0")}`) || 0 : 0);
  const show = (v) => (m.field ? fmtTotal(m.field, v) : fmtCount(v));
  const shown = [a, b].filter(Boolean);
  const raw = Array.from({ length: 12 }, (_, i) => shown.map((y) => value(y, i)));
  const peak = Math.max(...raw.flat());
  const uk = state.lang === "uk";
  const [per, unit] = m.field?.display === "duration" ? [60, uk ? "год" : "h"] : m.field?.unit === "ml" && peak >= 1000 ? [1000, uk ? "л" : "l"] : m.field?.unit === "g" && peak >= 1000 ? [1000, uk ? "кг" : "kg"] : [1, m.field?.unit ? totalUnit(m.field.unit) : ""];
  const monthName = (i, style) => new Date(2001, i, 1).toLocaleDateString(locale(), { month: style });
  const cols = raw.map((v, i) => ({
    name: a.by === "age" ? fill("month {n}", { n: i + 1 }) : monthName(i, "long"),
    tick: a.by === "age" ? String(i + 1) : monthName(i, "short").replace(".", "").slice(0, 3),
    words: shown.map((y, k) => `${shown.length > 1 ? `${y.l}: ` : ""}${i > y.now ? "–" : show(v[k])}${i === y.now ? ` (${t("so far")})` : ""}`).join(" · "),
    values: v.map((x) => x / per),
  }));
  const option = (y, on) => `<option value="${y.v}" ${y === on ? "selected" : ""}>${esc(y.l)}</option>`;
  const group = (by, l) => (years.some((y) => y.by === by) ? `<optgroup label="${t(l)}">${years.filter((y) => y.by === by).map((y) => option(y, a)).join("")}</optgroup>` : "");
  const kinds = [...new Set(measures.map((x) => x.ct))];
  const focused = box.contains(document.activeElement) && document.activeElement.id;
  box.innerHTML = `<h3 class="totals-title">${t("Month by month")}</h3>
    <div class="month-set"><select id="month-of" aria-label="${t("What to show")}">${kinds.map((ct) => `<optgroup label="${esc(t(ct.label))}">${measures.filter((x) => x.ct === ct).map((x) => `<option value="${esc(x.v)}" ${x === m ? "selected" : ""}>${esc(x.label === t("Times") ? t(ct.label) : x.label)}</option>`).join("")}</optgroup>`).join("")}</select>
      <select id="month-a" aria-label="${t("Period")}">${group("month", "Calendar years")}${group("age", "Years of life")}</select>
      <label>${t("compared with")} <select id="month-b" aria-label="${t("Compare with")}"><option value="">${t("nothing")}</option>${others.map((y) => option(y, b)).join("")}</select></label></div>
    ${
      peak
        ? `${pairColumnsHtml(cols, shown.map((y, i) => ({ l: y.l, cls: i ? "was" : "now" })), unit, $("totals-box").clientWidth - 36)}
      ${tableHtml(["Month", ...shown.map((y) => y.l)], cols.map((c, i) => [c.name, ...shown.map((y, k) => (i > y.now ? null : show(raw[i][k])))]))}`
        : `<p class="muted-note">${t("Nothing was recorded in these years.")}</p>`
    }`;
  const chart = box.querySelector(".cols-chart");
  if (chart) readColumn(chart, Math.min(11, a.now));
  const pick = (id, change) => {
    $(id).onchange = (e) => {
      change(e.target.value);
      drawMonths();
    };
  };
  pick("month-of", (v) => (totals.of = v));
  pick("month-a", (v) => {
    totals.a = v;
    if (totals.b) totals.b = null; // the year before it; "nothing" stays
  });
  pick("month-b", (v) => (totals.b = v));
  if (focused) $(focused)?.focus({ preventScroll: true });
}

for (const event of ["pointerover", "click", "focusin"])
  $("totals-box").addEventListener(event, (e) => {
    const g = e.target.closest("[data-col]");
    if (g) readColumn(g.closest(".cols-chart"), Number(g.dataset.col));
  });
