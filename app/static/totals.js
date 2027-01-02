// Statistics: everything ever recorded, added up.

Object.assign(I18N.uk, {
  "All together": "Усе разом",
  "since {date}": "з {date}",
  "Times": "Разів",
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

function totalCardHtml(ct, x) {
  const days = Math.max(1, Math.round((new Date(x.last) - new Date(x.first)) / DAY_MS) + 1);
  // rounded as far as it stays readable, and only where there is an every day
  const aDay = (v, field) => {
    const n = v / days;
    if (days < 7 || n < 0.95) return "";
    const text = field?.display === "duration" ? fmtDurationMinutes(n) : `${fmtCount(n, n < 20 ? 1 : 0)}${field?.unit ? ` ${totalUnit(field.unit)}` : ""}`;
    return fill("about {n} a day", { n: text });
  };
  const rows = [[t(TOTAL_COUNT_LABELS[ct.key] || "Times"), fmtCount(x.count), aDay(x.count)]];
  for (const f of ct.fields) {
    const v = x.sums[f.name];
    if (!v) continue;
    // as good as the whole total: would say the same twice
    if (ct.key === "feeding" && /^total_(breast|formula)_amount/.test(f.name) && v === x.sums.total_amount_ml) continue;
    const nights = f.display === "duration" && v > 2880 ? fill("{n} days", { n: fmtCount(v / 1440) }) : "";
    rows.push([esc(t(f.label)), fmtTotal(f, v), [nights, aDay(v, f)].filter(Boolean).join(" · ")]);
  }
  return `<button type="button" ${catAttr(ct.key, "total-card")} data-total="${esc(ct.key)}">
    <span class="total-head">${badgeHtml(ct.key, ct.icon)}<span>${esc(t(ct.label))}<small>${fill("since {date}", { date: monthYear(x.first) })}</small></span></span>
    ${rows.map(([label, value, sub]) => `<span class="total-row"><span>${label}${sub ? `<small>${sub}</small>` : ""}</span><b>${value}</b></span>`).join("")}
  </button>`;
}

async function loadTotals() {
  const box = $("totals-box");
  const all = new Map((await api("/api/totals").catch(() => [])).map((x) => [x.key, x]));
  const cards = trackedTypes().filter((ct) => all.has(ct.key)).map((ct) => totalCardHtml(ct, all.get(ct.key)));
  box.innerHTML = cards.length ? `<h3 class="totals-title">${t("All together")}</h3><div class="total-grid">${cards.join("")}</div><h3 class="totals-title">${t("Lately")}</h3>` : "";
  onAll(box, "[data-total]", (b) => showStatsDetail(b.dataset.total));
}
