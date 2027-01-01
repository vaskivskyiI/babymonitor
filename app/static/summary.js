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
  "Birth weight": "Вага при народженні",
  "Made on": "Складено",
  "Illnesses and medicines": "Хвороби та ліки",
  "percentile": "перцентиль",
  "Nothing recorded.": "Нічого не записано.",
  "Nothing recorded in this period.": "За цей період нічого не записано.",
  "By the calendar, not recorded yet": "За календарем, ще не записано",
  "on": "від",
  "last": "останні",
  "{n} doses recorded": "записано доз: {n}",
  "Recorded by the family in MyChild. Not a medical document.": "Записала родина в MyChild. Це не медичний документ.",
});

const PERIODS = [["30", "last 30 days"], ["90", "last 3 months"], ["365", "last year"], ["all", "everything"]];
const summary = { period: "90", growth: null, from: null };

async function openSummary() {
  summary.from = document.activeElement;
  summary.growth = [];
  for (const key of ["weight", "height"]) {
    const ct = choreType(key);
    try {
      const { latest } = await api(`/api/stats/${key}?all_time=true`);
      for (const [name, x] of Object.entries(latest)) {
        const p = x.percentile == null ? "" : ` (${t("percentile")} ${Math.round(x.percentile)})`;
        summary.growth.push([t(ct.label), `${fmtFieldValue(ct.fields.find((f) => f.name === name), x.value)}${p}, ${hDay(x.date)}`]);
      }
    } catch (err) {
      return failed(err); // a sheet that silently lacks the weight is worse than none
    }
  }
  renderSummary();
  $("print-sheet").classList.remove("hidden");
  document.body.classList.add("modal-open", "sheet-open");
  $("print-sheet").scrollTop = 0;
  $("sheet-print").focus();
}

function closeSummary() {
  $("print-sheet").classList.add("hidden");
  document.body.classList.remove("modal-open", "sheet-open");
  summary.from?.focus?.();
}

const sheetFact = ([label, value]) => `<div><dt>${esc(label)}</dt><dd>${esc(value)}</dd></div>`;
const sheetWhen = (iso) => new Date(iso).toLocaleString(locale(), { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });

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
  const days = `${hDay(m.date)} – ${m.end_date ? hDay(m.end_date) : t("ongoing")}`;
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
      ${lines.map((l) => `<p>${esc(l)}</p>`).join("")}${meds.length ? `<ul>${meds.map(sheetMedicine).join("")}</ul>` : ""}</section>`;
  });
  return `<h2>${t("Illnesses and medicines")}</h2>${html.join("")}${own.length ? `${ill.length ? `<h3>${t("Medicines")}</h3>` : ""}<ul>${own.map(sheetMedicine).join("")}</ul>` : ""}
    ${html.length || own.length ? "" : `<p>${t("Nothing recorded in this period.")}</p>`}`;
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
    p.birth_date && [t("Born"), `${hDay(p.birth_date)} (${hAge(today)})`],
    p.sex && [t("Sex"), t(p.sex === "girl" ? "Girl" : "Boy")],
    p.birth_weight_g && [t("Birth weight"), `${p.birth_weight_g} g`],
    ...summary.growth,
  ].filter(Boolean);
  const box = $("print-sheet");
  box.setAttribute("aria-label", t("Health summary"));
  box.innerHTML = `<div class="sheet-bar">
      <label>${t("Period")} <select id="sheet-period">${PERIODS.map(([v, l]) => `<option value="${v}" ${v === summary.period ? "selected" : ""}>${t(l)}</option>`).join("")}</select></label>
      <button type="button" class="btn" id="sheet-print">${t("Print or save as PDF")}</button>
      <button type="button" class="btn secondary" id="sheet-close">${t("Close")}</button></div>
    <article class="sheet">
      <h1>${esc(p.name || t("Health summary"))}</h1><p class="sheet-sub">${p.name ? `${t("Health summary")} · ` : ""}${t("Made on")} ${esc(hDay(today))}</p>
      <dl>${facts.map(sheetFact).join("")}</dl>
      ${sheetIllnesses(since)}${sheetVaccines()}${sheetTeeth()}
      <p class="sheet-sub">${t("Recorded by the family in MyChild. Not a medical document.")}</p>
    </article>`;
  $("sheet-period").onchange = (e) => {
    summary.period = e.target.value;
    renderSummary();
    $("sheet-period").focus();
  };
  $("sheet-print").onclick = () => window.print();
  $("sheet-close").onclick = closeSummary;
}

document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && !$("print-sheet").classList.contains("hidden")) closeSummary();
});
