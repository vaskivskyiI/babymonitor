// What the child eats, from the feeding entries: foods in Health that nobody
// had to write down twice, a question after something new, and on the
// feeding statistics the variety, the favourites and how milk gives way to
// meals. Worked out in app/foods.py.

Object.assign(I18N.uk, {
  "Also eaten, from feeding": "Також їли, за записами годувань",
  "Tap one to note how it went, or a reaction.": "Торкніться, щоб записати, чи сподобалося, або реакцію.",
  "Show all ({n})": "Показати всі ({n})",
  "{food} was eaten. Was it that?": "Їли: {food}. Це воно?",
  "eaten {n}×, last on {day}": "їли {n}×, востаннє {day}",
  "First time: {food}": "Уперше: {food}",
  "Note how it went": "Записати, як пішло",
  "⚠ {food}: allergy noted ({allergy})": "⚠ {food}: записано алергію ({allergy})",
  "⚠ {food}: there was a reaction before ({reaction})": "⚠ {food}: раніше була реакція ({reaction})",
  "Food": "Їжа",
  "different foods this week": "різних продуктів цього тижня",
  "different foods in the last week written down": "різних продуктів за останній записаний тиждень",
  "tried so far": "скуштовано загалом",
  "new in 30 days": "нових за 30 днів",
  "Different foods per week": "Різних продуктів за тиждень",
  "Week of {day}": "Тиждень від {day}",
  "{n} foods, {new} new": "продуктів: {n}, нових: {new}",
  "Favourites": "Улюблене", "Most often": "Найчастіше", "Often left": "Часто лишається", "New lately": "Нове останнім часом",
  "From how much was eaten in the last 60 days.": "За тим, скільки з'їдали протягом останніх 60 днів.",
  "eaten of {n}": "з'їли з {n}",
  "From milk to meals": "Від молока до звичайної їжі",
  "Milk feeds": "Молоко", "Meals and snacks": "Їжа та перекуси",
  "Times a day, averaged over the days with entries.": "Разів на день, у середньому за дні із записами.",
  "milk": "молоко", "meals": "їжа", "snacks": "перекуси",
  "As a table": "Таблицею", "Month": "Місяць", "Milk, ml a day": "Молоко, мл на день", "Week": "Тиждень", "Foods": "Продукти", "New": "Нові",
});

async function loadFoods() {
  hl.foods = (await api("/api/foods").catch(() => ({ foods: [] }))).foods;
}

const timesEaten = (f) => f?.times && fill("eaten {n}×, last on {day}", { n: f.times, day: hDay(f.last) });

// ---------- in Health ----------

const FOODS_AT_ONCE = 30;

function eatenHtml(eaten) {
  if (!eaten.length) return "";
  const chip = (f) => foodChip(f.name, `${f.allergy ? "⚠ " : ""}`, `${f.times}×`);
  const more = eaten.slice(FOODS_AT_ONCE);
  return `<h3 class="h-title">${t("Also eaten, from feeding")}</h3>${canEdit() ? `<p class="field-help">${t("Tap one to note how it went, or a reaction.")}</p>` : ""}
    <div class="h-tags">${eaten.slice(0, FOODS_AT_ONCE).map(chip).join("")}</div>
    ${more.length ? `<details><summary class="link-btn">${fill("Show all ({n})", { n: eaten.length })}</summary><div class="h-tags">${more.map(chip).join("")}</div></details>` : ""}`;
}

const foodChip = (name, mark, facts) => `<button type="button" data-eaten="${esc(name)}" ${canEdit() ? "" : "disabled"}>${mark}${esc(name)}${facts ? ` <small>${esc(facts)}</small>` : ""}</button>`;

// The health record about a food: the one there is, or a new one filled in.
async function noteFood(f) {
  if (!f || !canEdit()) return;
  if (!hl.data) await loadHealth();
  if (!hl.data) return toast("Could not reach the server.");
  const rec = f.record_id && hById(f.record_id);
  openHealthForm("food", rec || null, rec ? {} : { name: f.name, date: f.first || hl.data.today, data: f.allergen_guess ? { allergen: f.allergen_guess } : {} });
}

// ---------- after a feeding was saved ----------

const ASK_ABOUT_NEW_UNTIL = 24; // months: later nobody wants to be asked about each new dish

async function foodsLogged(eventId) {
  const res = await api("/api/foods").catch(() => null);
  if (!res) return;
  hl.foods = res.foods;
  const mine = res.foods.filter((f) => f.last_event_id === eventId);
  const bad = mine.find((f) => f.allergy || f.reaction);
  if (bad)
    return actionToast(
      bad.allergy ? fill("⚠ {food}: allergy noted ({allergy})", { food: bad.name, allergy: bad.allergy }) : fill("⚠ {food}: there was a reaction before ({reaction})", { food: bad.name, reaction: bad.reaction }),
      t("Note how it went"),
      () => noteFood(bad)
    );
  const fresh = mine.filter((f) => f.first_event_id === eventId && f.times === 1 && !f.record_id);
  if (!fresh.length || res.age_months == null || res.age_months > ASK_ABOUT_NEW_UNTIL) return;
  actionToast(fill("First time: {food}", { food: fresh.map((f) => f.name).join(", ") }), t("Note how it went"), () => {
    if (fresh.length === 1) return noteFood(fresh[0]);
    hl.view = "food";
    showTab("health");
  });
}

// ---------- on the feeding statistics ----------

// Columns from one baseline, stacked if there are several series. The values
// of the one touched, pointed at or focused are written below.
function columnsHtml(cols, series) {
  const [slot, left, top, plot] = [Math.max(30, Math.min(56, 620 / cols.length)), 26, 8, 130];
  const sum = (c) => series.reduce((s, x) => s + c[x.key], 0);
  const peak = Math.max(...cols.map(sum), 1);
  const step = [1, 2, 5, 10, 20, 50, 100].find((s) => peak / s <= 4) || 200;
  const max = Math.ceil(peak / step) * step;
  const y = (v) => top + plot * (1 - v / max);
  const w = left + slot * cols.length;
  const bar = Math.min(24, slot - 10);
  let svg = "";
  for (let v = 0; v <= max; v += step) svg += `<line x1="${left}" x2="${w}" y1="${y(v)}" y2="${y(v)}" stroke="currentColor" opacity="0.12"></line><text x="${left - 6}" y="${y(v) + 4}" text-anchor="end">${v}</text>`;
  const every = Math.ceil(44 / slot);
  cols.forEach((c, i) => {
    const x = left + slot * i + (slot - bar) / 2;
    let base = 0;
    const drawn = series.filter((s) => c[s.key] > 0);
    const parts = drawn.map((s, k) => {
      const [y0, y1] = [y(base) - (k ? 2 : 0), y((base += c[s.key]))];
      const h = Math.max(1, y0 - y1);
      const r = k === drawn.length - 1 ? Math.min(4, h) : 0; // only the end of the data is round
      return `<path class="${s.cls}" d="M${x} ${y1 + h}V${y1 + r}q0 ${-r} ${r} ${-r}H${x + bar - r}q${r} 0 ${r} ${r}V${y1 + h}Z"></path>`;
    });
    svg += `<g data-col="${i}" tabindex="0" role="img" aria-label="${esc(`${c.name}: ${c.words}`)}"><rect class="hit" x="${left + slot * i}" y="${top}" width="${slot}" height="${plot}"></rect>${parts.join("")}
      ${(cols.length - 1 - i) % every ? "" : `<text x="${x + bar / 2}" y="${top + plot + 16}" text-anchor="middle">${esc(c.tick)}</text>`}</g>`;
  });
  return `<div class="cols-chart" data-cols="${esc(JSON.stringify(cols.map((c) => [c.name, c.words])))}">
    ${series.length > 1 ? `<div class="chart-legend">${series.map((s) => `<span><i class="dot ${s.cls}"></i>${t(s.label)}</span>`).join("")}</div>` : ""}
    <div class="cols-scroll"><svg viewBox="0 0 ${w} ${top + plot + 22}" width="${w}" height="${top + plot + 22}">${svg}</svg></div><p class="cols-read" aria-hidden="true"></p></div>`;
}

function readColumn(chart, i) {
  const all = JSON.parse(chart.dataset.cols);
  chart.querySelectorAll("[data-col]").forEach((g) => g.classList.toggle("on", Number(g.dataset.col) === i));
  chart.querySelector(".cols-read").innerHTML = `<b>${esc(all[i][0])}</b> · ${esc(all[i][1])}`;
}

for (const event of ["pointerover", "click", "focusin"])
  $("food-box").addEventListener(event, (e) => {
    const g = e.target.closest("[data-col]");
    if (g) readColumn(g.closest(".cols-chart"), Number(g.dataset.col));
  });
$("food-box").addEventListener("click", async (e) => {
  const name = e.target.closest("[data-eaten]")?.dataset.eaten;
  if (!name) return;
  await loadFoods();
  noteFood(hl.foods.find((f) => f.name === name));
});

const tableHtml = (head, rows) =>
  `<details class="food-table"><summary>${t("As a table")}</summary><table><thead><tr>${head.map((h) => `<th>${t(h)}</th>`).join("")}</tr></thead><tbody>${rows.map(([a, ...r]) => `<tr><th>${esc(a)}</th>${r.map((v) => `<td>${v ?? "–"}</td>`).join("")}</tr>`).join("")}</tbody></table></details>`;

async function showFoodStats(current) {
  const s = await api("/api/foods/stats").catch(() => null);
  if (!s || !current()) return;
  const box = $("food-box");
  box.innerHTML = (s.total ? varietyHtml(s) : "") + (s.months.length > 1 ? milkToMealsHtml(s.months) : "");
  box.querySelectorAll(".cols-chart").forEach((c) => {
    readColumn(c, JSON.parse(c.dataset.cols).length - 1);
    c.querySelector(".cols-scroll").scrollLeft = 9999;
  });
}

function varietyHtml(s) {
  const num = (n) => n.toLocaleString(locale());
  const weeks = s.weeks.map((w) => ({
    n: w.foods, name: fill("Week of {day}", { day: fmtShortDate(w.monday) }), tick: fmtShortDate(w.monday), words: fill("{n} foods, {new} new", { n: w.foods, new: w.new }),
  }));
  const list = (title, foods, facts) => (foods.length ? `<h4>${t(title)}</h4><div class="h-tags">${foods.map((f) => foodChip(f.name, "", facts(f))).join("")}</div>` : "");
  const share = (f) => `${Math.round(f.eaten * 100)}% · ${f.offered}×`;
  const now = s.until >= addDaysIso(todayIso(), -1);
  return `<div class="chart-block food-list"><h3>${t("Food")}</h3>
    <div class="food-tiles">${[[s.weeks.at(-1).foods, now ? "different foods this week" : "different foods in the last week written down"], [s.total, "tried so far"], [s.new.length, "new in 30 days"]].map(([n, l]) => `<div><b>${num(n)}</b><span>${t(l)}</span></div>`).join("")}</div>
    ${weeks.length > 1 ? `<h4>${t("Different foods per week")}</h4>${columnsHtml(weeks, [{ key: "n", cls: "one" }])}${tableHtml(["Week", "Foods", "New"], s.weeks.map((w) => [fmtShortDate(w.monday), w.foods, w.new]))}` : ""}
    ${s.favourites.length ? list("Favourites", s.favourites, share) : list("Most often", s.often, (f) => `${f.times}×`)}
    ${list("Often left", s.left, share)}
    ${list("New lately", s.new, (f) => fmtShortDate(f.first))}
    ${s.favourites.length || s.left.length ? `<div class="chart-ref-note">${t("From how much was eaten in the last 60 days.")}</div>` : ""}</div>`;
}

function milkToMealsHtml(months) {
  const one = (v) => v.toLocaleString(locale(), { maximumFractionDigits: 1 });
  const cols = months.map((m) => {
    const at = new Date(`${m.month}-15T12:00`);
    return {
      milk: m.milk, food: m.meals + m.snacks,
      name: at.toLocaleDateString(locale(), { month: "long", year: "numeric" }),
      tick: at.toLocaleDateString(locale(), { month: "short" }),
      words: [`${t("milk")} ${one(m.milk)}×${m.milk_ml ? ` (${m.milk_ml} ml)` : ""}`, `${t("meals")} ${one(m.meals)}×`, m.snacks && `${t("snacks")} ${one(m.snacks)}×`].filter(Boolean).join(", "),
    };
  });
  return `<div class="chart-block"><h3>${t("From milk to meals")}</h3>${columnsHtml(cols, [{ key: "milk", cls: "milk", label: "Milk feeds" }, { key: "food", cls: "food", label: "Meals and snacks" }])}
    <div class="chart-ref-note">${t("Times a day, averaged over the days with entries.")}</div>
    ${tableHtml(["Month", "Milk feeds", "Meals", "Snacks", "Milk, ml a day"], months.map((m, i) => [cols[i].name, one(m.milk), one(m.meals), one(m.snacks), m.milk_ml]))}</div>`;
}
