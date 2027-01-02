// A month to look back on, in the story: what was new, the best photos and the
// totals beside those of the month before. The push on the 1st opens it.

Object.assign(I18N.uk, {
  "📅 The month: what was new, totals and the best photos, on the 1st at 9:30": "📅 Місяць: що нового, підсумки й найкращі фото, 1-го числа о 9:30",
  "Previous month": "Попередній місяць",
  "Next month": "Наступний місяць",
  "This month isn't over yet.": "Цей місяць ще триває.",
  "Tasted for the first time": "Скуштовано вперше",
  "The best photos": "Найкращі фото",
  "Measured": "Виміряно",
  "Favorites and milestones come first.": "Спершу улюблені та досягнення.",
  "Nothing was recorded this month.": "За цей місяць нічого не записано.",
});

const lastMonth = () => {
  const d = parseDay(todayIso());
  return isoDay(new Date(d.getFullYear(), d.getMonth() - 1, 1)).slice(0, 7);
};
const monthly = { month: lastMonth(), request: 0 };

async function renderMonth() {
  const body = $("story-body");
  const mine = ++monthly.request;
  if (!body.querySelector(".the-month")) body.innerHTML = `<p class="muted-note">${t("Loading…")}</p>`;
  if (monthly.month > todayIso().slice(0, 7)) monthly.month = lastMonth();
  let s;
  try {
    s = await api(`/api/month?month=${monthly.month}`);
  } catch (err) {
    return failed(err);
  }
  if (mine !== monthly.request || mc.view !== "month") return;
  const was = new Map(s.totals_before.map((x) => [x.key, x]));
  const all = new Map(s.totals.map((x) => [x.key, x]));
  const cards = trackedTypes().filter((ct) => all.has(ct.key)).map((ct) => totalCardHtml(ct, all.get(ct.key), was.get(ct.key), false));
  const day = (iso) => dayWithYear(`${iso}T12:00`);
  const uk = state.lang === "uk";
  const grown = s.growth.map((g) => {
    const ct = choreType(g.key);
    const grams = g.key === "weight";
    const unit = grams ? (uk ? "кг" : "kg") : uk ? "см" : "cm";
    const change = g.change == null ? "" : `<small>${g.change < 0 ? "−" : "+"}${grams ? `${fmtCount(Math.abs(g.change))} ${uk ? "г" : "g"}` : `${fmtCount(Math.abs(g.change), 1)} ${unit}`} ${fill("since {date}", { date: day(g.since) })}</small>`;
    return `<div class="week-tile"><span>${ct.icon} ${esc(t(ct.label))}</span><b>${fmtCount(grams ? g.value / 1000 : g.value, grams ? 2 : 1)} ${unit}</b>${change}</div>`;
  });
  const title = parseDay(s.from).toLocaleDateString(locale(), { month: "long", year: "numeric" });
  const empty = !cards.length && !s.moments && !s.growth.length;
  body.innerHTML = `<div class="the-month"><div class="week-head">
      <button type="button" class="icon-btn" id="month-prev" aria-label="${t("Previous month")}">‹</button>
      <h3>${esc(title)}${s.moments ? ` <span>${nMoments(s.moments)}</span>` : ""}</h3>
      <button type="button" class="icon-btn" id="month-next" aria-label="${t("Next month")}" ${s.complete ? "" : "disabled"}>›</button></div>
    ${s.complete ? "" : `<p class="field-help">${t("This month isn't over yet.")}</p>`}
    ${empty ? `<p class="muted-note">${t("Nothing was recorded this month.")}</p>` : ""}
    ${s.photos.length ? `<h3 class="h-title">${t("The best photos")}</h3><div class="photo-grid month-photos n${s.photos.length}">${s.photos.map((p) => tileHtml(p.file, momentTitle(momentById(p.moment_id) || { kind: "memory" }))).join("")}</div>${s.photos.length === 9 ? `<p class="field-help">${t("Favorites and milestones come first.")}</p>` : ""}` : ""}
    ${s.milestones.length ? `<h3 class="h-title">${t("What was new")}</h3><div class="month-new">${s.milestones.map((m) => `<button type="button" class="link-btn" data-open="${m.id}">${m.icon} ${esc(inLang(m))} <small>${esc(dateText({ date: m.date, date_precision: m.date_precision }))}</small></button>`).join("")}</div>` : ""}
    ${s.foods.length ? `<h3 class="h-title">${t("Tasted for the first time")}</h3><div class="h-tags">${s.foods.map((f) => `<span class="month-food">🥄 ${esc(f)}</span>`).join("")}</div>` : ""}
    ${grown.length ? `<h3 class="h-title">${t("Measured")}</h3><div class="week-tiles">${grown.join("")}</div>` : ""}
    ${cards.length ? `<h3 class="h-title">${t("All together")}</h3>${was.size ? `<p class="push-note">${fill("Compared with {from} – {to}", { from: day(s.before[0]), to: day(s.before[1]) })}</p>` : ""}<div class="total-grid">${cards.join("")}</div>` : ""}</div>`;
  const go = (n) => () => {
    const d = parseDay(s.from);
    monthly.month = isoDay(new Date(d.getFullYear(), d.getMonth() + n, 1)).slice(0, 7);
    went(); // a step for the browser's Back
    renderMonth();
  };
  $("month-prev").onclick = go(-1);
  $("month-next").onclick = go(1);
  onAll(body, "[data-total]", (b) => showTab(`stats/${b.dataset.total}`));
  onAll(body, "[data-open]", (b) => {
    const m = momentById(b.dataset.open);
    if (m) openMomentForm(m);
  });
  const photos = s.photos.map((p) => ({ file: p.file, moment: momentById(p.moment_id), title, sub: "", open: () => showTab("story/photos") })).map((x) => (x.moment ? { file: x.file, moment: x.moment } : x));
  onAll(body, "[data-file]", (b) => openLightbox(photos, b.dataset.file));
}
