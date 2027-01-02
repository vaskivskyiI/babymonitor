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

const totals = { period: "all", request: 0 };

// "+12 % · before: 1,234"
function changeText(now, before, show) {
  if (!before) return "";
  const pct = Math.round((now / before - 1) * 100);
  return `<em>${pct > 0 ? "+" : pct < 0 ? "−" : "±"}${fmtCount(Math.abs(pct))} %</em> · ${fill("before: {x}", { x: show(before) })}`;
}

function totalCardHtml(ct, x, was) {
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
    <span class="total-head">${badgeHtml(ct.key, ct.icon)}<span>${esc(t(ct.label))}${totals.period === "all" ? `<small>${fill("since {date}", { date: monthYear(x.first) })}</small>` : ""}</span></span>
    ${rows.map(([label, value, sub, change]) => `<span class="total-row"><span>${label}${sub ? `<small>${sub}</small>` : ""}${change ? `<small>${change}</small>` : ""}</span><b>${value}</b></span>`).join("")}
  </button>`;
}

async function loadTotals() {
  const box = $("totals-box");
  const request = ++totals.request;
  const periods = totalPeriods();
  const p = periods.find((x) => x.v === totals.period) || periods[0];
  const span = (from, to) => api(`/api/totals${from ? `?start=${from}&end=${to}` : ""}`).then((list) => new Map(list.map((x) => [x.key, x])));
  let all, before;
  try {
    [all, before] = await Promise.all([span(p.from, p.to), p.before ? span(...p.before) : new Map()]);
  } catch (err) {
    return; // what was there stays
  }
  if (request !== totals.request) return;
  const cards = trackedTypes().filter((ct) => all.has(ct.key)).map((ct) => totalCardHtml(ct, all.get(ct.key), before.get(ct.key)));
  if (!cards.length && p.v === "all") return void (box.innerHTML = "");
  const focused = document.activeElement?.id === "total-period";
  box.innerHTML = `<div class="totals-head"><h3 class="totals-title">${t("All together")}</h3><select id="total-period" aria-label="${t("Period")}">${periods.map((x) => `<option value="${x.v}" ${x === p ? "selected" : ""}>${esc(x.l)}</option>`).join("")}</select></div>
    ${p.before && before.size ? `<p class="push-note">${fill("Compared with {from} – {to}", { from: dayWithYear(`${p.before[0]}T12:00`), to: dayWithYear(`${p.before[1]}T12:00`) })}</p>` : ""}
    ${cards.length ? `<div class="total-grid">${cards.join("")}</div>` : `<p class="muted-note">${t("Nothing recorded in this time.")}</p>`}<h3 class="totals-title">${t("Lately")}</h3>`;
  $("total-period").onchange = (e) => {
    totals.period = e.target.value;
    loadTotals();
  };
  if (focused) $("total-period").focus({ preventScroll: true });
  onAll(box, "[data-total]", (b) => showStatsDetail(b.dataset.total));
}
