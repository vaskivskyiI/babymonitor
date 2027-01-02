// A page to print (or save as PDF) for a doctor's visit, made of the health
// records. Loaded after health.js and shares its helpers.

Object.assign(I18N.uk, {
  "Health summary": "Довідка про здоров'я",
  "Period": "Період",
  "last 30 days": "останні 30 днів",
  "last 3 months": "останні 3 місяці",
  "last year": "останній рік",
  "everything": "усе",
  "Print or save as PDF": "Друкувати або зберегти PDF",
  "Born": "Дата народження",
  "Length at birth": "Зріст при народженні",
  "Birth weight": "Вага при народженні",
  "Made on": "Складено",
  "Illnesses and medicines": "Хвороби та ліки",
  "percentile": "перцентиль",
  "Questions to ask": "Запитання до лікаря",
  "Reactions to food": "Реакції на їжу",
  "Growth": "Ріст",
  "Grey: -2 to +2 standard deviations for this age, dashed: median (WHO Child Growth Standards).": "Сіре: від -2 до +2 стандартних відхилень для цього віку, пунктир: медіана (стандарти росту дітей ВООЗ).",
  "Nothing recorded.": "Нічого не записано.",
  "Nothing recorded in this period.": "За цей період нічого не записано.",
  "By the calendar, not recorded yet": "За календарем, ще не записано",
  "on": "від",
  "last": "останні",
  "Typical day, last 4 weeks": "Типова доба, останні 4 тижні",
  "A day, on average": "На день у середньому",
  "Usual times": "Звичний час",
  "What": "Що",
  "{n} doses recorded": "записано доз: {n}",
  "Recorded by the family in MyChild. Not a medical document.": "Записала родина в MyChild. Це не медичний документ.",
});

const PERIODS = [["30", "last 30 days"], ["90", "last 3 months"], ["365", "last year"], ["all", "everything"]];
const summary = { period: "90", growth: null, charts: [], daily: new Map(), from: null };

async function openSummary() {
  summary.from = document.activeElement;
  summary.growth = [];
  summary.charts = [];
  for (const key of ["weight", "height", "head"]) {
    const ct = choreType(key);
    try {
      const { latest, days } = await api(`/api/stats/${key}?all_time=true`);
      for (const f of ct.fields.filter((x) => x.stat_agg === "last")) summary.charts.push({ ct, field: f, days });
      for (const [name, x] of Object.entries(latest)) {
        const p = x.percentile == null ? "" : ` (${t("percentile")} ${Math.round(x.percentile)})`;
        summary.growth.push([t(ct.label), `${fmtFieldValue(ct.fields.find((f) => f.name === name), x.value)}${p}, ${hDay(x.date)}`]);
      }
    } catch (err) {
      return failed(err); // a sheet that silently lacks the weight is worse than none
    }
  }
  try {
    const days = Array.from({ length: 28 }, (_, i) => shiftDay(todayIso(), i - 28)); // full days only
    summary.daily = dailyKinds(await dayEvents(days[0], days.at(-1)), days).daily;
  } catch (err) {
    return failed(err);
  }
  renderSummary();
  $("print-sheet").classList.remove("hidden");
  document.body.classList.add("modal-open", "sheet-open");
  $("print-sheet").scrollTop = 0;
  $("sheet-print").focus();
}

function closeSummary() {
  $("print-sheet").classList.add("hidden");
  $("print-sheet").classList.remove("of-book");
  $("print-sheet").innerHTML = ""; // hundreds of photos, and the page size for printing
  document.body.classList.remove("modal-open", "sheet-open");
  summary.from?.focus?.();
}

const sheetFact = ([label, value]) => `<div><dt>${esc(label)}</dt><dd>${esc(value)}</dd></div>`;
const sheetWhen = (iso) => new Date(iso).toLocaleString(locale(), { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });

// Drawn for paper: black line, grey band, no colours to lose.
function growthChartHtml({ ct, field, days }) {
  const kg = field.unit === "g";
  const scale = kg ? 1000 : 1;
  const ref = (d, which) => d[`${field.name}_ref_${which}`];
  const birth = state.profile.birth_date;
  let points = days.filter((d) => d[field.name] != null).map((d) => ({ date: d.date, v: d[field.name] / scale }));
  const atBirth = state.profile[{ weight_g: "birth_weight_g", height_cm: "birth_length_cm" }[field.name]];
  if (atBirth && birth && points[0]?.date !== birth) points = [{ date: birth, v: atBirth / scale }, ...points];
  if (points.length < 2) return "";
  const x0 = parseDay(points[0].date).getTime();
  const last = points[points.length - 1].date;
  // a band point per week at most is plenty at this size
  const inside = days.filter((d) => d.date >= points[0].date && d.date <= last && ref(d, "min") != null);
  const step = Math.ceil(inside.length / 60);
  const band = inside.filter((d, i) => i % step === 0 || i === inside.length - 1);
  const values = [...points.map((p) => p.v), ...band.flatMap((d) => [ref(d, "min") / scale, ref(d, "max") / scale])];
  const ticks = niceTicks(Math.min(...values), Math.max(...values), 5);
  const [lo, hi] = [Math.min(ticks[0], ...values), Math.max(ticks[ticks.length - 1], ...values)];
  const [W, H, L, R, T, B] = [360, 210, 34, 8, 8, 22];
  const span = Math.max(1, parseDay(last) - x0);
  const x = (iso) => (L + ((parseDay(iso) - x0) / span) * (W - L - R)).toFixed(1);
  const y = (v) => (T + (1 - (v - lo) / (hi - lo || 1)) * (H - T - B)).toFixed(1);
  const path = (list) => list.map(([a, b]) => `${a},${b}`).join(" ");
  const edge = (which) => band.map((d) => [x(d.date), y(ref(d, which) / scale)]);
  const marks = [0, 1 / 3, 2 / 3, 1].map((part) => {
    const iso = isoDay(new Date(x0 + part * span));
    const age = birth ? (exactMonths(birth, iso) < 24 ? `${Math.round(exactMonths(birth, iso))} ${t("mo")}` : `${round1(exactMonths(birth, iso) / 12)} ${t("years")}`) : fmtShortDate(iso);
    return `<text x="${x(iso)}" y="${H - 6}" text-anchor="${part === 0 ? "start" : part === 1 ? "end" : "middle"}">${esc(age)}</text>`;
  });
  const label = `${t(ct.label)}, ${kg ? "kg" : field.unit}`;
  return `<figure><figcaption>${esc(label)}</figcaption><svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(label)}">
    ${band.length > 1 ? `<polygon class="band" points="${path([...edge("min"), ...edge("max").reverse()])}"/><polyline class="mid" points="${path(band.filter((d) => ref(d, "mid") != null).map((d) => [x(d.date), y(ref(d, "mid") / scale)]))}"/>` : ""}
    ${ticks.map((v) => `<line class="grid" x1="${L}" x2="${W - R}" y1="${y(v)}" y2="${y(v)}"/><text x="${L - 5}" y="${y(v)}" dy="3" text-anchor="end">${round1(v)}</text>`).join("")}
    <polyline class="line" points="${path(points.map((p) => [x(p.date), y(p.v)]))}"/>
    ${points.length <= 60 ? points.map((p) => `<circle cx="${x(p.date)}" cy="${y(p.v)}" r="2"/>`).join("") : ""}${marks.join("")}</svg></figure>`;
}

function sheetGrowth() {
  const charts = summary.charts.map(growthChartHtml).join("");
  if (!charts) return "";
  const note = charts.includes('class="band"') ? `<p class="sheet-sub">${t("Grey: -2 to +2 standard deviations for this age, dashed: median (WHO Child Growth Standards).")}</p>` : "";
  return `<section><h2>${t("Growth")}</h2><div class="sheet-charts">${charts}</div>${note}</section>`;
}

function sheetTypicalDay() {
  const rows = state.knownTypes.map((ct) => summary.daily.get(ct.key)).filter(Boolean).map((k) => {
    const sums = k.ct.fields.filter((f) => k.sums[f.name]).map((f) => `${t(f.label)}: ${fmtFieldValue(f, Math.round(k.sums[f.name] / k.days.size))}`);
    return `<tr><td>${esc(t(k.ct.label))}</td><td>${esc([perDay(k), ...sums].join("; "))}</td><td>${esc(usualText(k) || t("No usual time."))}</td></tr>`;
  });
  return rows.length ? `<section><h2>${t("Typical day, last 4 weeks")}</h2><table class="typ-table"><thead><tr><th>${t("What")}</th><th>${t("A day, on average")}</th><th>${t("Usual times")}</th></tr></thead><tbody>${rows.join("")}</tbody></table></section>` : "";
}

function sheetVaccines() {
  const all = hRecords("vaccine");
  const byKey = Object.fromEntries((schedule()?.doses || []).map((d) => [d.key, d]));
  const given = all.filter((r) => !r.data.planned).sort((a, b) => (a.date < b.date ? -1 : 1));
  const name = (r) => {
    const local = byKey[r.data.schedule_key]?.name.local; // what the doctor here calls it
    return `${esc(r.name)}${local && local !== r.name ? ` <i>(${esc(local)})</i>` : ""}`;
  };
  const rows = given.map(
    (r) => `<tr><td>${esc(hDay(r.date))}</td><td>${name(r)}</td><td>${r.data.dose_no || ""}</td><td>${esc([r.data.product, r.data.batch].filter(Boolean).join(", "))}</td></tr>`
  );
  const planned = plannedVaccines().map((r) => `${vaccineTitle(r)}: ${hDay(r.date)}`);
  const next = openDoses().filter((d) => d.from && daysBetween(hl.data.today, d.from) <= 180).map((d) => `${doseTitle(d)}: ${doseWhen(d)}`);
  const list = (title, items) => (items.length ? `<h3>${t(title)}</h3><ul>${items.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>` : "");
  return `<h2>${t("Vaccines")}</h2>
    ${rows.length ? `<table><thead><tr><th>${t("Date")}</th><th>${t("Vaccine")}</th><th>${t("Dose")}</th><th>${t("Product name")}, ${t("batch")}</th></tr></thead><tbody>${rows.join("")}</tbody></table>` : `<p>${t("Nothing recorded.")}</p>`}
    ${list("Planned", planned)}${list("By the calendar, not recorded yet", next)}`;
}

function sheetMedicine(m) {
  const doses = hChildren(m, "dose");
  const days = `${m.date ? hDay(m.date) : "?"} – ${m.end_date ? hDay(m.end_date) : t("ongoing")}`;
  const given = doses.length ? `${fill("{n} doses recorded", { n: doses.length })}; ${t("last")}: ${doses.slice(0, 5).map((d) => sheetWhen(d.at)).join(", ")}` : "";
  return `<li><b>${esc(m.name)}</b> ${esc([m.data.dose, m.data.every_hours && fill("every {n} h", { n: m.data.every_hours }), days].filter(Boolean).join(" · "))}
    ${given ? `<br>${esc(given)}` : ""}${m.notes ? `<br>${esc(m.notes)}` : ""}</li>`;
}

function sheetIllnesses(since) {
  const inPeriod = (r) => !r.end_date || r.end_date >= since;
  const medicines = hRecords("medicine").filter(inPeriod);
  const ill = hRecords("illness").filter(inPeriod);
  const own = medicines.filter((m) => !ill.some((r) => r.uid === m.parent_uid));
  const html = ill.map((r) => {
    const temps = hChildren(r, "temperature").slice().reverse();
    const meds = medicines.filter((m) => m.parent_uid === r.uid);
    const lines = [
      r.data.symptoms.length && `${t("Symptoms")}: ${r.data.symptoms.map(t).join(", ")}`,
      temps.length && `${t("Temperature")}: ${temps.map((x) => `${celsius(x)} (${sheetWhen(x.at)})`).join(", ")}`,
      r.data.doctor && `${t("Doctor's visit, diagnosis")}: ${r.data.doctor}`,
      r.notes,
    ].filter(Boolean);
    return `<section><h3>${esc(r.name)} · ${esc(hDay(r.date))} – ${esc(r.end_date ? hDay(r.end_date) : t("ongoing"))}</h3>
      ${lines.map((l) => `<p>${esc(l)}</p>`).join("")}${feverChartHtml(r)}${meds.length ? `<ul>${meds.map(sheetMedicine).join("")}</ul>` : ""}</section>`;
  });
  return `<h2>${t("Illnesses and medicines")}</h2>${html.join("")}${own.length ? `${ill.length ? `<h3>${t("Medicines")}</h3>` : ""}<ul>${own.map(sheetMedicine).join("")}</ul>` : ""}
    ${html.length || own.length ? "" : `<p>${t("Nothing recorded in this period.")}</p>`}`;
}

function sheetAllergies() {
  const now = hRecords("allergy").filter((r) => !r.end_date);
  if (!now.length) return "";
  return `<h2>${t("Allergies")}</h2><ul>${now
    .map((r) => `<li><b>${esc(r.name)}</b> ${esc([r.data.severity && t(r.data.severity), r.data.reaction, r.data.confirmed && t("Confirmed by a doctor")].filter(Boolean).join(" · "))}</li>`)
    .join("")}</ul>`;
}

function sheetVisits(since) {
  const next = openVisits()[0];
  const ask = next ? linesOf(next.data.questions) : [];
  const past = visits().filter((r) => r.data.done && r.date >= since).reverse();
  return `${ask.length ? `<section><h2>${t("Questions to ask")}</h2><p class="sheet-sub">${esc(`${next.name}, ${visitWhen(next)}`)}</p><ul>${ask.map((q) => `<li>${esc(q)}</li>`).join("")}</ul></section>` : ""}
    ${past.length ? `<h2>${t("Past visits")}</h2>${past.map((r) => `<section><h3>${esc([r.name, hDay(r.date), r.data.doctor].filter(Boolean).join(" · "))}</h3>${[r.data.answers, r.notes].filter(Boolean).map((x) => `<p>${esc(x)}</p>`).join("")}</section>`).join("")}` : ""}`;
}

function sheetFoods() {
  const bad = hRecords("food").filter((f) => f.data.reaction);
  return bad.length ? `<h2>${t("Reactions to food")}</h2><ul>${bad.map((f) => `<li><b>${esc(f.name)}</b> (${esc(hDay(f.date))}): ${esc(f.data.reaction)}</li>`).join("")}</ul>` : "";
}

function sheetTeeth() {
  const teeth = hRecords("tooth");
  if (!teeth.length) return "";
  const info = Object.fromEntries(hl.data.teeth.map((x) => [x.code, x]));
  const rows = teeth
    .slice()
    .sort((a, b) => ((a.date || "9") < (b.date || "9") ? -1 : 1))
    .map((r) => `${toothName(info[r.data.code])}${r.date ? ` (${hDay(r.date)})` : ""}${r.data.lost ? `, ${t("fell out")}` : ""}`);
  return `<h2>${t("Teeth")} (${teeth.filter((r) => !r.data.lost).length})</h2><p>${esc(rows.join("; "))}</p>`;
}

function renderSummary() {
  const p = state.profile;
  const today = hl.data.today;
  const since = summary.period === "all" ? "" : isoDay(new Date(parseDay(today).getTime() - summary.period * 86400000));
  const facts = [
    p.birth_date && [t("Born"), `${hDay(p.birth_date)}${p.birth_time ? `, ${p.birth_time}` : ""} (${hAge(today)})`],
    p.sex && [t("Sex"), t(p.sex === "girl" ? "Girl" : "Boy")],
    p.birth_weight_g && [t("Birth weight"), `${p.birth_weight_g} g`],
    p.birth_length_cm && [t("Length at birth"), `${p.birth_length_cm} ${state.lang === "uk" ? "см" : "cm"}`],
    ...summary.growth,
  ].filter(Boolean);
  const box = $("print-sheet");
  box.setAttribute("aria-label", t("Health summary"));
  box.innerHTML = `<div class="sheet-bar">
      <label>${t("Period")} <select id="sheet-period">${PERIODS.map(([v, l]) => `<option value="${v}" ${v === summary.period ? "selected" : ""}>${t(l)}</option>`).join("")}</select></label>
      <button type="button" class="btn" id="sheet-print">${t("Print or save as PDF")}</button>
      <button type="button" class="btn secondary sheet-quit">${t("Close")}</button></div>
    <article class="sheet">
      <h1>${esc(p.name || t("Health summary"))}</h1><p class="sheet-sub">${p.name ? `${t("Health summary")} · ` : ""}${t("Made on")} ${esc(hDay(today))}</p>
      <dl>${facts.map(sheetFact).join("")}</dl>
      ${sheetAllergies()}${sheetVisits(since)}${sheetGrowth()}${sheetTypicalDay()}${sheetIllnesses(since)}${sheetFoods()}${sheetVaccines()}${sheetTeeth()}
      <p class="sheet-sub">${t("Recorded by the family in MyChild. Not a medical document.")}</p>
    </article>`;
  $("sheet-period").onchange = (e) => {
    summary.period = e.target.value;
    renderSummary();
    $("sheet-period").focus();
  };
  $("sheet-print").onclick = () => window.print();
  box.querySelector(".sheet-quit").onclick = closeSummary;
}

document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && !$("print-sheet").classList.contains("hidden")) closeSummary();
});
