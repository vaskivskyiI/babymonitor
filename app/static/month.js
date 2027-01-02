// A month or a year of life to look back on, in the story: what was new, the
// best photos and the totals beside those of the one before. A push opens it,
// on the 1st and on the birthday. The family can write a few words about it
// and choose the photos.

Object.assign(I18N.uk, {
  "📅 The month: what was new, totals and the best photos, on the 1st at 9:30": "📅 Місяць: що нового, підсумки й найкращі фото, 1-го числа о 9:30",
  "🎂 The year: the same on the birthday, at 9:15": "🎂 Рік: те саме в день народження, о 9:15",
  "Month or year": "Місяць чи рік",
  "Year of life": "Рік життя",
  "Previous month": "Попередній місяць",
  "Next month": "Наступний місяць",
  "Previous year": "Попередній рік",
  "Next year": "Наступний рік",
  "This month isn't over yet.": "Цей місяць ще триває.",
  "This year isn't over yet.": "Цей рік ще триває.",
  "Tasted for the first time": "Скуштовано вперше",
  "The best photos": "Найкращі фото",
  "Measured": "Виміряно",
  "Favorites and milestones come first.": "Спершу улюблені та досягнення.",
  "Chosen by you.": "Вибрано вами.",
  "Nothing was recorded this month.": "За цей місяць нічого не записано.",
  "Nothing was recorded this year.": "За цей рік нічого не записано.",
  "In our words": "Нашими словами",
  "Write a few words about this month": "Напишіть кілька слів про цей місяць",
  "Write a few words about this year": "Напишіть кілька слів про цей рік",
  "They also appear in the electronic book.": "Вони з'являться й в електронній книзі.",
  "Choose the photos": "Вибрати фото",
  "Tap the photos in the order you want them, up to {n}.": "Торкайтеся фото в бажаному порядку, до {n}.",
  "Let them be chosen by themselves": "Нехай вибираються самі",
  "That is the most that fits: {n}": "Більше не поміститься: {n}",
  "See it as a book": "Переглянути як книгу",
  "All {n}": "Усі: {n}",
});

const lastMonth = () => {
  const d = parseDay(todayIso());
  return isoDay(new Date(d.getFullYear(), d.getMonth() - 1, 1)).slice(0, 7);
};
const MOST_CHOSEN = 30;
const monthly = { month: lastMonth(), request: 0, choosing: null, writing: false };

const lifeYear = () => (birthIso() && birthIso() <= todayIso() ? Math.floor(ageParts(birthIso(), todayIso()).months / 12) : -1);

// Photos as large as they fit, none of them cropped; a tap opens one.
const galleryHtml = (photos, alt) =>
  collageChunks(photos)
    .map((part) => {
      const shape = collage(part, innerWidth > 760 ? 1.6 : 1);
      return `<div class="gallery" style="--r:${shape.ratio.toFixed(4)}">${part.map((f, i) => `<button type="button" data-file="${f.uid}" style="${collageSpot(shape.places[i])}"><img src="${shape.places[i].w > 45 ? f.view_url : f.thumb_url}" alt="${esc(alt(f) || t("Photo"))}" loading="lazy" decoding="async"></button>`).join("")}</div>`;
    })
    .join("");

async function renderMonth() {
  const body = $("story-body");
  const mine = ++monthly.request;
  if (!body.querySelector(".the-month")) body.innerHTML = `<p class="muted-note">${t("Loading…")}</p>`;
  const year = monthly.month.startsWith("life-") ? Number(monthly.month.slice(5)) : null;
  if (year == null ? monthly.month > todayIso().slice(0, 7) : year > lifeYear()) monthly.month = lastMonth();
  let s;
  try {
    s = await api(`/api/month?month=${monthly.month}`);
  } catch (err) {
    return failed(err);
  }
  if (mine !== monthly.request || mc.view !== "month") return;
  monthly.choosing = null;
  monthly.writing = false;
  drawMonth(s);
}

function drawMonth(s) {
  const body = $("story-body");
  const ofYear = s.year != null;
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
  const title = ofYear ? yearName(s.year) : parseDay(s.from).toLocaleDateString(locale(), { month: "long", year: "numeric" });
  const empty = !cards.length && !s.moments && !s.growth.length;
  const last = lifeYear();
  const words = monthly.writing
    ? `<form class="month-words" id="month-form"><label>${t("In our words")}<textarea id="month-words" rows="5" maxlength="5000">${esc(s.words)}</textarea></label><p class="field-help">${t("They also appear in the electronic book.")}</p><div class="form-actions"><button type="button" class="btn secondary" id="month-unsaid">${t("Cancel")}</button><button type="submit" class="btn">${t("Save")}</button></div></form>`
    : s.words
      ? `<figure class="month-words"><p>${esc(s.words)}</p>${canEdit() ? `<button type="button" class="link-btn" id="month-write">${icon("edit")} ${t("Edit")}</button>` : ""}</figure>`
      : canEdit() && !empty
        ? `<button type="button" class="link-btn month-write" id="month-write">${icon("edit")} ${t(ofYear ? "Write a few words about this year" : "Write a few words about this month")}</button>`
        : "";
  const files = s.photos.map((p) => p.file);
  const momentOf = new Map(s.photos.map((p) => [p.file.uid, p.moment_id]));
  const name = (f) => momentTitle(momentById(momentOf.get(f.uid)) || { kind: "memory" });
  body.innerHTML = `<div class="the-month">${last >= 0 ? `<div class="segmented month-or-year" role="group" aria-label="${t("Month or year")}"><button type="button" data-of="${ofYear ? lastMonth() : ""}" class="${ofYear ? "" : "active"}" aria-pressed="${!ofYear}">${t("Month")}</button><button type="button" data-of="${ofYear ? "" : `life-${Math.max(0, last - 1)}`}" class="${ofYear ? "active" : ""}" aria-pressed="${ofYear}">${t("Year of life")}</button></div>` : ""}
    <div class="week-head">
      <button type="button" class="icon-btn" id="month-prev" aria-label="${t(ofYear ? "Previous year" : "Previous month")}" ${ofYear && !s.year ? "disabled" : ""}>‹</button>
      <h3>${esc(title)}${s.moments ? ` <span>${nMoments(s.moments)}</span>` : ""}</h3>
      <button type="button" class="icon-btn" id="month-next" aria-label="${t(ofYear ? "Next year" : "Next month")}" ${s.complete ? "" : "disabled"}>›</button></div>
    ${s.complete ? "" : `<p class="field-help">${t(ofYear ? "This year isn't over yet." : "This month isn't over yet.")}</p>`}
    ${empty ? `<p class="muted-note">${t(ofYear ? "Nothing was recorded this year." : "Nothing was recorded this month.")}</p>` : ""}
    ${words}
    ${s.moments ? `<div class="month-actions"><button type="button" class="btn secondary" id="month-book">📖 ${t("See it as a book")}</button>${canEdit() ? `<button type="button" class="btn secondary" id="month-share">${icon("share")} ${t("Share")}</button>` : ""}</div>` : ""}
    ${files.length ? `<h3 class="h-title">${t("The best photos")}</h3>
      ${monthly.choosing ? `<div id="month-choose"></div>` : `<div class="month-photos">${galleryHtml(files, name)}</div><p class="field-help">${t(s.chosen.length ? "Chosen by you." : "Favorites and milestones come first.")}${canEdit() ? ` <button type="button" class="link-btn" id="month-pick">${t("Choose the photos")}</button>` : ""}</p>`}` : ""}
    ${s.milestones.length ? `<h3 class="h-title">${t("What was new")}</h3><div class="month-new">${s.milestones.map((m) => `<button type="button" class="link-btn" data-open="${m.id}">${m.icon} ${esc(inLang(m))} <small>${esc(dateText({ date: m.date, date_precision: m.date_precision }))}</small></button>`).join("")}</div>` : ""}
    ${s.foods.length ? `<h3 class="h-title">${t("Tasted for the first time")}</h3><div class="h-tags">${s.foods.map((f) => `<span class="month-food">🥄 ${esc(f)}</span>`).join("")}</div>` : ""}
    ${grown.length ? `<h3 class="h-title">${t("Measured")}</h3><div class="week-tiles">${grown.join("")}</div>` : ""}
    ${cards.length ? `<h3 class="h-title">${t("All together")}</h3>${was.size ? `<p class="push-note">${fill("Compared with {from} – {to}", { from: day(s.before[0]), to: day(s.before[1]) })}</p>` : ""}<div class="total-grid">${cards.join("")}</div>` : ""}</div>`;
  const show = (key) => {
    monthly.month = key;
    went(); // a step for the browser's Back
    renderMonth();
  };
  const go = (n) => () => {
    const d = parseDay(s.from);
    show(ofYear ? `life-${s.year + n}` : isoDay(new Date(d.getFullYear(), d.getMonth() + n, 1)).slice(0, 7));
  };
  $("month-prev").onclick = go(-1);
  $("month-next").onclick = go(1);
  onAll(body, "[data-of]", (b) => b.dataset.of && show(b.dataset.of));
  onAll(body, "[data-total]", (b) => showTab(`stats/${b.dataset.total}`));
  onAll(body, "[data-open]", (b) => {
    const m = momentById(b.dataset.open);
    if (m) openMomentForm(m);
  });
  if ($("month-book")) $("month-book").onclick = () => (ofYear ? openEbook(s.month) : openMonthBook(s.month));
  if ($("month-share")) $("month-share").onclick = () => openShare(s.month);

  const save = async (change) => {
    try {
      await api(`/api/month?month=${s.month}`, { method: "PUT", body: JSON.stringify(change) });
    } catch (err) {
      return failed(err);
    }
    renderMonth();
  };
  if ($("month-write")) $("month-write").onclick = () => {
    monthly.writing = true;
    drawMonth(s);
    $("month-words").focus();
  };
  if ($("month-form")) {
    $("month-form").onsubmit = (e) => {
      e.preventDefault();
      save({ words: $("month-words").value });
    };
    $("month-unsaid").onclick = () => {
      if ($("month-words").value.trim() !== s.words && !confirm(t("Discard what you wrote?"))) return;
      monthly.writing = false;
      drawMonth(s);
    };
  }
  if ($("month-pick")) $("month-pick").onclick = () => {
    monthly.choosing = s.chosen.length ? files.map((f) => f.uid) : [];
    drawMonth(s);
    drawMonthChoice(s, save);
  };
  if (monthly.choosing) return drawMonthChoice(s, save);
  const photos = s.photos.map((p) => {
    const moment = momentById(p.moment_id);
    return moment ? { file: p.file, moment } : { file: p.file, title, sub: "", open: () => showTab("story/photos") };
  });
  onAll(body, "[data-file]", (b) => openLightbox(photos, b.dataset.file));
}

// The book cut down to one calendar month, as a guest with a link would see it.
async function openMonthBook(month) {
  const whole = ebook.load;
  ebook.load = () => whole(month);
  await openEbook(month);
  ebook.load = whole;
}

function drawMonthChoice(s, save) {
  const box = $("month-choose");
  if (!box) return;
  const files = mc.moments
    .filter((m) => m.kind !== "health" && ["day", "month"].includes(m.date_precision) && m.date >= s.from && m.date <= s.to)
    .sort((a, b) => (a.date + (a.time || "") < b.date + (b.time || "") ? -1 : 1))
    .flatMap((m) => m.media.filter((f) => f.kind === "image" && f.thumb_url));
  const number = (uid) => monthly.choosing.indexOf(uid) + 1;
  box.innerHTML = `<p class="field-help">${fill("Tap the photos in the order you want them, up to {n}.", { n: MOST_CHOSEN })}</p>
    <div class="form-actions month-choice-bar"><button type="button" class="btn secondary" id="choice-cancel">${t("Cancel")}</button>${s.chosen.length ? `<button type="button" class="btn secondary" id="choice-auto">${t("Let them be chosen by themselves")}</button>` : ""}<button type="button" class="btn" id="choice-save">${t("Save")}</button></div>
    <div class="month-choice">${files.map((f) => `<button type="button" data-choice="${f.uid}" aria-pressed="${!!number(f.uid)}"><img src="${f.thumb_url}" alt="" loading="lazy" decoding="async"><i>${number(f.uid) || ""}</i></button>`).join("")}</div>`;
  const mark = () => {
    for (const b of box.querySelectorAll("[data-choice]")) {
      const n = number(b.dataset.choice);
      b.setAttribute("aria-pressed", !!n);
      b.querySelector("i").textContent = n || "";
    }
    $("choice-save").disabled = !monthly.choosing.length;
  };
  onAll(box, "[data-choice]", (b) => {
    const { choice } = b.dataset;
    if (number(choice)) monthly.choosing = monthly.choosing.filter((u) => u !== choice);
    else if (monthly.choosing.length >= MOST_CHOSEN) return toast(fill("That is the most that fits: {n}", { n: MOST_CHOSEN }));
    else monthly.choosing.push(choice);
    mark();
  });
  $("choice-cancel").onclick = () => {
    monthly.choosing = null;
    drawMonth(s);
  };
  if ($("choice-auto")) $("choice-auto").onclick = () => save({ photos: [] });
  $("choice-save").onclick = () => save({ photos: monthly.choosing });
  mark();
}
