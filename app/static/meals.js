// The meal plan: what is planned for today on the feeding card, recorded with
// one tap, and a sheet to fill in the days ahead. See app/meal_plan.py.

Object.assign(I18N.uk, {
  "Plan meals": "Планувати їжу",
  "{n} more today": "сьогодні ще {n}",
  "Meal plan": "План харчування",
  "Breakfast": "Сніданок", "Lunch": "Обід", "Dinner": "Вечеря", "Snack time": "Перекус",
  "Eaten": "З'їли",
  "Record {meal}: {food}": "Записати: {meal}, {food}",
  "allergy noted: {allergy}": "записано алергію: {allergy}",
  "Earlier": "Раніше", "Later": "Далі",
  "Fill in from the week before": "Заповнити з попереднього тижня",
  "Filled in: {n}": "Заповнено: {n}",
  "Nothing to copy from the week before": "Немає що скопіювати з попереднього тижня",
  "Tap a food to add it to the meal you are filling in.": "Торкніться продукту, щоб додати його до страви, яку заповнюєте.",
  "recorded": "записано",
  "This day is too far away": "Цей день надто далеко",
});

// with the hour after which it is no longer the next one
const MEAL_SLOTS = { breakfast: ["🥣", "Breakfast", 11], lunch: ["🍲", "Lunch", 15], dinner: ["🍽️", "Dinner", 24], snack: ["🍎", "Snack time", 24] };
const PLANNED_AT_ONCE = 2;
const plan = { today: null, since: null, aim: null, saving: Promise.resolve() };

const eatsFood = () => choreType("feeding")?.quick_actions?.some((qa) => qa.shown && FOOD_METHODS.has(qa.match_value));

// Never fails: the page works without it.
async function loadTodaysPlan() {
  plan.today = eatsFood() ? ((await api("/api/meal-plan").catch(() => null)) || [])[0] || null : null;
}

// ---------- on Today ----------

function plannedMealsHtml() {
  if (!eatsFood()) return "";
  const open = Object.entries(plan.today?.meals || {}).filter(([, m]) => !m.event_id);
  const over = ([slot]) => new Date().getHours() >= MEAL_SLOTS[slot][2];
  open.sort((a, b) => over(a) - over(b));
  const rows = open.slice(0, PLANNED_AT_ONCE).map(([slot, m]) => {
    const [emoji, label] = MEAL_SLOTS[slot];
    return `<div class="planned-meal"><p><small>${emoji} ${t(label)}</small>${esc(m.food)}${m.allergy ? `<small class="meal-warn">⚠ ${esc(fill("allergy noted: {allergy}", { allergy: m.allergy }))}</small>` : ""}</p>
      ${canEdit() ? `<button type="button" class="btn secondary" data-plan-eat="${slot}" aria-label="${esc(fill("Record {meal}: {food}", { meal: t(label), food: m.food }))}">${t("Eaten")}</button>` : ""}</div>`;
  });
  return `<div class="planned">${rows.join("")}${canEdit() ? `<button type="button" class="link-btn" data-plan>🗓️ ${t("Plan meals")}${open.length > rows.length ? ` · ${fill("{n} more today", { n: open.length - rows.length })}` : ""}</button>` : ""}</div>`;
}

async function recordPlanned(slot) {
  const { date, meals } = plan.today;
  const shown = (method) => choreType("feeding").quick_actions.some((qa) => qa.shown && qa.match_value === method);
  const method = slot === "snack" ? "snack" : shown("puree") && !shown("meal") ? "puree" : "meal";
  const label = { meal: "🍽️ Meal", puree: "🥣 Purée", snack: "🍎 Snack" }[method];
  await runFieldQuickAction(
    "feeding",
    { label, mode: "log", entries_field: "entries", match_field: "method", match_value: method, extra: { food: meals[slot].food, plan: `${date}:${slot}` } },
    statusOf("feeding") || { chore_type: "feeding" }
  );
}

$("cards").addEventListener("click", async (e) => {
  const button = e.target.closest("[data-plan-eat]");
  if (button) {
    button.disabled = true; // not twice
    await recordPlanned(button.dataset.planEat);
    button.disabled = false;
  } else if (e.target.closest("[data-plan]")) openPlan();
});
$("food-box").addEventListener("click", (e) => e.target.closest("[data-plan]") && openPlan());

// ---------- the days ahead ----------

async function openPlan(since = todayIso()) {
  plan.since = since;
  plan.aim = null;
  const [days, stats] = await Promise.all([api(`/api/meal-plan?since=${since}&days=7`), api("/api/foods/stats").catch(() => null)]).catch((err) => {
    failed(err);
    return [];
  });
  if (!days || plan.since !== since) return;
  const ideas = [...new Set([...(stats?.again || []), ...(stats?.favourites || []), ...(stats?.often || [])].filter((f) => !f.warn).map((f) => f.name))].slice(0, 16);
  const input = (d, slot) => {
    const m = d.meals[slot];
    const note = m?.allergy ? `<small class="meal-warn">⚠ ${esc(fill("allergy noted: {allergy}", { allergy: m.allergy }))}</small>` : m?.event_id ? `<small>✓ ${t("recorded")}</small>` : "";
    return `<label><span>${MEAL_SLOTS[slot][0]} ${t(MEAL_SLOTS[slot][1])}</span><input type="text" maxlength="300" autocomplete="off" data-meal="${d.date}/${slot}" value="${esc(m?.food || "")}"><span data-note>${note}</span></label>`;
  };
  const name = (iso) => parseDay(iso).toLocaleDateString(locale(), { weekday: "long", day: "numeric", month: "long" });
  openSheet(
    "Meal plan",
    `<div class="plan-nav"><button type="button" class="btn secondary" data-plan-since="${addDaysIso(since, -7)}">${icon("left")} ${t("Earlier")}</button><button type="button" class="btn secondary" data-plan-since="${addDaysIso(since, 7)}">${t("Later")} ${icon("right")}</button></div>
    ${ideas.length ? `<div class="plan-ideas"><small class="field-help">${t("Tap a food to add it to the meal you are filling in.")}</small><div class="chip-row">${ideas.map((f) => `<button type="button" class="chip" data-idea="${esc(f)}">${esc(f)}</button>`).join("")}</div></div>` : ""}
    ${days.map((d) => `<section class="plan-day"><h4>${esc(name(d.date))}${d.date === todayIso() ? ` · ${t("Today")}` : ""}</h4><div class="meals">${Object.keys(MEAL_SLOTS).map((slot) => input(d, slot)).join("")}</div></section>`).join("")}
    <button type="button" class="link-btn" data-plan-copy>${t("Fill in from the week before")}</button>`
  );
}

// One after the other, so that two quick changes of a day can't cross.
function saveMeal(input) {
  const [day, slot] = input.dataset.meal.split("/");
  const food = input.value;
  plan.saving = plan.saving.then(async () => {
    try {
      await api(`/api/meal-plan/${day}/${slot}`, { method: "PUT", body: JSON.stringify({ food }) });
      const saved = (await api(`/api/meal-plan?since=${day}`))[0].meals[slot];
      const note = input.parentElement.querySelector("[data-note]");
      if (note) note.innerHTML = saved?.allergy ? `<small class="meal-warn">⚠ ${esc(fill("allergy noted: {allergy}", { allergy: saved.allergy }))}</small>` : saved?.event_id ? `<small>✓ ${t("recorded")}</small>` : "";
      if (day === todayIso()) loadDashboard().catch(() => {});
    } catch (err) {
      toast(t("Error: ") + t(err.message));
    }
  });
  return plan.saving;
}

$("sheet-body").addEventListener("change", (e) => e.target.matches("[data-meal]") && saveMeal(e.target));
$("sheet-body").addEventListener("focusin", (e) => {
  if (!e.target.matches("[data-meal]")) return;
  plan.aim?.classList.remove("aim");
  plan.aim = e.target;
  plan.aim.classList.add("aim");
});
$("sheet-body").addEventListener("click", async (e) => {
  const idea = e.target.closest("[data-idea]")?.dataset.idea;
  const since = e.target.closest("[data-plan-since]")?.dataset.planSince;
  if (idea) {
    const input = plan.aim || [...$("sheet-body").querySelectorAll("[data-meal]")].find((x) => !x.value);
    if (!input) return;
    plan.aim = input;
    input.classList.add("aim");
    const has = input.value.split(",").map((x) => x.trim()).filter(Boolean);
    input.value = (has.includes(idea) ? has.filter((x) => x !== idea) : [...has, idea]).join(", ");
    saveMeal(input);
  } else if (since) {
    await plan.saving;
    openPlan(since);
  } else if (e.target.closest("[data-plan-copy]")) {
    await plan.saving;
    try {
      const { filled } = await api("/api/meal-plan/copy", { method: "POST", body: JSON.stringify({ since: plan.since }) });
      toast(filled ? fill("Filled in: {n}", { n: filled }) : t("Nothing to copy from the week before"));
      if (filled) openPlan(plan.since);
      loadDashboard().catch(() => {});
    } catch (err) {
      toast(t("Error: ") + t(err.message));
    }
  }
});
