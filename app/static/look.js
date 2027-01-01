// Looking at things side by side: the week against the one before (on the
// Stats page) and siblings at the same age (on the Story page).

Object.assign(I18N.uk, {
  "The week": "Тиждень",
  "Previous week": "Попередній тиждень",
  "Next week": "Наступний тиждень",
  "a day": "на день",
  "{x} more than the week before": "на {x} більше, ніж тижнем раніше",
  "{x} less than the week before": "на {x} менше, ніж тижнем раніше",
  "same as the week before": "як тижнем раніше",
  "logged on {n} of 7 days": "записано {n} з 7 днів",
  "since {date}": "від {date}",
  "Nothing was recorded this week.": "За цей тиждень нічого не записано.",
  "This week isn't over yet.": "Цей тиждень ще триває.",
  "Averages count only the days on which something was logged.": "Середнє рахується лише за дні, коли щось записано.",
  // siblings
  "Siblings": "Діти поруч",
  "At the age of": "У віці",
  "same age": "той самий вік",
  "not that old yet": "ще не в цьому віці",
  "No photo from around this age.": "Фото приблизно цього віку немає.",
  "Growth by age": "Ріст за віком",
  "First time": "Уперше",
  "Milestones both have show up here.": "Тут з'являться досягнення, записані щонайменше у двох дітей.",
  "Add the birth dates in Settings to compare your children at the same age.": "Додайте дати народження в налаштуваннях, щоб порівнювати дітей в однаковому віці.",
  "Every child has their own pace - this is for looking back, not for ranking.": "Кожна дитина має свій темп: це для спогадів, а не для змагання.",
});

// ---------- the week ----------

const addDays = (iso, n) => {
  const d = parseDay(iso);
  d.setDate(d.getDate() + n);
  return isoDay(d);
};
const week = { monday: null, request: 0 };

async function loadWeek() {
  const box = $("week-box");
  const mine = ++week.request;
  let s;
  try {
    s = await api(`/api/week${week.monday ? `?monday=${week.monday}` : ""}`);
  } catch (err) {
    if (mine === week.request) box.innerHTML = "";
    return;
  }
  if (mine !== week.request) return;
  week.monday = s.from;
  renderWeek(s);
}

function weekChange(now, before, fmt) {
  if (before == null) return "";
  const diff = now - before;
  if (Math.abs(diff) < Math.abs(before) * 0.02) return `<small>${t("same as the week before")}</small>`;
  return `<small>${diff > 0 ? "▲" : "▼"} ${fill(diff > 0 ? "{x} more than the week before" : "{x} less than the week before", { x: fmt(Math.abs(diff)) })}</small>`;
}

function renderWeek(s) {
  const o = { day: "numeric", month: "short" };
  const day = (iso) => parseDay(iso).toLocaleDateString(locale(), o);
  const tiles = s.tracked.map((x) => {
    const ct = choreType(x.key);
    // the number that says most: time slept, ml drunk, else how often
    const m = x.metrics.find((y) => metricMeta(ct, y.name).unit === "h") || x.metrics.find((y) => y.name.startsWith("total_amount") || y.name === "amount_ml");
    const often = (v) => `${round1(v)}×`;
    const fmt = m ? metricMeta(ct, m.name).fmt : often;
    const extra = m && x.key !== "sleep" ? ` · ${often(x.per_day)}` : "";
    return `<div class="week-tile"><span>${x.icon} ${esc(t(x.label))}</span><b>${fmt(m ? m.value : x.per_day)}${extra} <i>${t("a day")}</i></b>
      ${m ? weekChange(m.value, m.before, fmt) : weekChange(x.per_day, x.per_day_before, often)}${x.days_logged < 7 ? `<small>${fill("logged on {n} of 7 days", { n: x.days_logged })}</small>` : ""}</div>`;
  });
  const growth = s.growth.map((g) => {
    const ct = choreType(g.key);
    const fmt = (v) => (g.key === "weight" ? `${(v / 1000).toFixed(2)} kg` : `${v} cm`);
    const change = g.change == null ? "" : `<small>${g.change < 0 ? "−" : "+"}${g.key === "weight" ? `${Math.abs(g.change)} g` : `${Math.abs(g.change)} cm`} ${fill("since {date}", { date: day(g.since) })}</small>`;
    return `<div class="week-tile"><span>${ct.icon} ${esc(t(ct.label))}</span><b>${fmt(g.value)}${g.percentile == null ? "" : ` <i>P${Math.round(g.percentile)}</i>`}</b>${change}</div>`;
  });
  const news = [
    ...s.milestones.map((m) => `⭐ ${m[state.lang] || m.en}`),
    ...s.health.map((h) => `${HEALTH_KINDS[h.kind].icon} ${h.name}`),
    ...(s.moments ? [`📖 ${nMoments(s.moments)}`] : []),
  ];
  const tilesHtml = [...tiles, ...growth].join("");
  $("week-box").innerHTML = `<section class="week"><div class="week-head">
      <button type="button" class="icon-btn" id="week-prev" aria-label="${t("Previous week")}">‹</button>
      <h3>📊 ${t("The week")} <span>${esc(`${day(s.from)} – ${day(s.to)}`)}</span></h3>
      <button type="button" class="icon-btn" id="week-next" aria-label="${t("Next week")}" ${s.complete ? "" : "disabled"}>›</button></div>
    ${s.complete ? "" : `<p class="field-help">${t("This week isn't over yet.")}</p>`}
    ${tilesHtml ? `<div class="week-tiles">${tilesHtml}</div>` : news.length ? "" : `<p class="muted-note">${t("Nothing was recorded this week.")}</p>`}
    ${news.length ? `<p class="h-fact">${esc(news.join(" · "))}</p>` : ""}
    ${s.tracked.some((x) => x.days_logged < 7) ? `<p class="field-help">${t("Averages count only the days on which something was logged.")}</p>` : ""}</section>`;
  const go = (n) => () => {
    week.monday = addDays(s.from, n);
    loadWeek();
  };
  $("week-prev").onclick = go(-7);
  $("week-next").onclick = go(7);
}

// ---------- siblings ----------

const sib = { data: null, age: null, metric: "weight" };
const SIB_COLORS = ["var(--primary)", "var(--warm)", "var(--ok)", "var(--warn)"];
const SIB_DASH = ["", "6 4", "2 3", "8 3 2 3"];
const monthDays = (m) => Math.round(m * 30.4375);

async function renderSiblings() {
  const body = $("story-body");
  if (!sib.data) body.innerHTML = `<p class="muted-note">${t("Loading…")}</p>`;
  try {
    sib.data = await api("/api/siblings");
  } catch (err) {
    return failed(err);
  }
  if (mc.view !== "siblings") return;
  const kids = sib.data.children.filter((c) => c.age >= 0);
  if (kids.length < 2) {
    body.innerHTML = `<div class="notice">${t("Add the birth dates in Settings to compare your children at the same age.")}</div>`;
    return;
  }
  const oldest = Math.max(1, Math.floor(Math.max(...kids.map((c) => c.age)) / 30.4375));
  // starts where the youngest is now
  if (sib.age == null) sib.age = Math.floor(Math.min(...kids.map((c) => c.age)) / 30.4375);
  sib.age = Math.min(sib.age, oldest);
  body.innerHTML = `<div class="sib-age"><label for="sib-age">${t("At the age of")} <b id="sib-age-text"></b></label>
      <input type="range" id="sib-age" min="0" max="${oldest}" step="1" value="${sib.age}"></div>
    <div id="sib-cols" class="sib-cols"></div>
    <h3 class="h-title">${t("Growth by age")}</h3><div id="sib-growth"></div>
    <h3 class="h-title">${t("First time")}</h3>${sibMilestonesHtml(kids)}
    <p class="field-help ms-note">${t("Every child has their own pace - this is for looking back, not for ranking.")}</p>`;
  const draw = () => {
    $("sib-age-text").textContent = sib.age ? monthsText(sib.age) : t("Newborn").toLowerCase();
    $("sib-age").setAttribute("aria-valuetext", $("sib-age-text").textContent);
    $("sib-cols").innerHTML = kids.map(sibColumnHtml).join("");
    onAll($("sib-cols"), "[data-file]", (b) => {
      const c = kids[Number(b.closest("[data-kid]").dataset.kid)];
      const items = c.photos.map((p) => ({ file: p.file, title: inLang(p.title), sub: `${c.name || ""} · ${hDay(p.date)}`, open: () => switchChild(c.id, "#story") }));
      openLightbox(items, b.dataset.file);
    });
  };
  $("sib-age").oninput = (e) => {
    sib.age = Number(e.target.value);
    draw();
  };
  draw();
  drawSibGrowth(kids);
}

// Between two readings that aren't too far apart, the value in between.
function valueAtAge(list, age) {
  const after = list.findIndex((x) => x.age >= age);
  if (after >= 0 && list[after].age === age) return { v: list[after].value };
  const [a, b] = [list[after < 0 ? list.length - 1 : after - 1], after < 0 ? null : list[after]];
  const near = Math.max(21, age * 0.08); // a few weeks say little at five years, a lot at one month
  if (a && b && b.age - a.age <= near * 5) return { v: a.value + ((b.value - a.value) * (age - a.age)) / (b.age - a.age), about: true };
  const one = [a, b].filter((x) => x && Math.abs(x.age - age) <= near).sort((x, y) => Math.abs(x.age - age) - Math.abs(y.age - age))[0];
  return one ? { v: one.value, about: true } : null;
}

const SIB_METRICS = [["weight", "Weight", (v) => `${(v / 1000).toFixed(2)} kg`], ["height", "Height", (v) => `${round1(v)} cm`], ["head", "Head circumference", (v) => `${round1(v)} cm`]];

function sibColumnHtml(c, i) {
  const age = monthDays(sib.age);
  const name = `<h3><i class="dot" style="background:${SIB_COLORS[i % 4]}"></i>${esc(childName(c))}</h3>`;
  if (c.age < age) return `<section class="sib-col" data-kid="${i}">${name}<p class="muted-note">${t("not that old yet")}</p></section>`;
  const window = Math.max(31, age * 0.1);
  const photos = c.photos.filter((p) => Math.abs(p.age - age) <= window).sort((a, b) => Math.abs(a.age - age) - Math.abs(b.age - age)).slice(0, 3);
  const facts = SIB_METRICS.map(([key, label, fmt]) => {
    const x = valueAtAge(c.growth[key], age);
    return x ? `<div><dt>${t(label)}</dt><dd>${x.about ? "≈ " : ""}${fmt(x.v)}</dd></div>` : "";
  }).join("");
  return `<section class="sib-col" data-kid="${i}">${name}
    ${photos.length ? `<div class="sib-photos n${photos.length}">${photos.map((p) => tileHtml(p.file, inLang(p.title))).join("")}</div>` : `<p class="muted-note">${t("No photo from around this age.")}</p>`}
    <dl>${facts}</dl></section>`;
}

function drawSibGrowth(kids) {
  const box = $("sib-growth");
  const [, label, fmt] = SIB_METRICS.find(([k]) => k === sib.metric);
  const scale = sib.metric === "weight" ? 1000 : 1;
  const series = kids.map((c, i) => ({ c, i, pts: c.growth[sib.metric] })).filter((s) => s.pts.length);
  let chart = `<p class="muted-note">${t("No data yet")}</p>`;
  if (series.length) {
    const all = series.flatMap((s) => s.pts);
    const [W, H, L, R, T, B] = [360, 220, 32, 10, 10, 22];
    const maxAge = Math.max(30, ...all.map((p) => p.age));
    const values = all.map((p) => p.value / scale);
    const ticks = niceTicks(Math.min(...values), Math.max(...values), 5);
    const [lo, hi] = [Math.min(ticks[0], ...values), Math.max(ticks[ticks.length - 1], ...values)];
    const x = (a) => (L + (a / maxAge) * (W - L - R)).toFixed(1);
    const y = (v) => (T + (1 - (v / scale - lo) / (hi - lo || 1)) * (H - T - B)).toFixed(1);
    const months = maxAge / 30.4375;
    const step = [1, 2, 3, 6, 12, 24, 36].find((s) => months / s <= 7) || 48;
    let axis = "";
    for (let m = 0; m <= months; m += step) axis += `<text x="${x(m * 30.4375)}" y="${H - 6}" text-anchor="${m ? "middle" : "start"}">${esc(fmtMonths(m))}</text>`;
    chart = `<svg class="line-chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="${t("Growth by age")}: ${t(label)}">
      ${ticks.map((v) => `<line class="grid" x1="${L}" x2="${W - R}" y1="${y(v * scale)}" y2="${y(v * scale)}"/><text x="${L - 5}" y="${y(v * scale)}" dy="3" text-anchor="end">${round1(v)}</text>`).join("")}${axis}
      ${series
        .map(
          ({ c, i, pts }) => `<polyline points="${pts.map((p) => `${x(p.age)},${y(p.value)}`).join(" ")}" fill="none" stroke="${SIB_COLORS[i % 4]}" stroke-width="2" stroke-dasharray="${SIB_DASH[i % 4]}"/>
        ${pts.map((p) => `<circle cx="${x(p.age)}" cy="${y(p.value)}" r="2.6" fill="${SIB_COLORS[i % 4]}"><title>${esc(childName(c))}, ${esc(fmtMonths(Math.round(p.age / 30.4375)))}: ${fmt(p.value)}</title></circle>`).join("")}`
        )
        .join("")}</svg>
      <div class="chart-legend">${series.map(({ c, i }) => `<span><svg width="22" height="8"><line x1="0" x2="22" y1="4" y2="4" stroke="${SIB_COLORS[i % 4]}" stroke-width="2" stroke-dasharray="${SIB_DASH[i % 4]}"/></svg> ${esc(childName(c))}</span>`).join("")}</div>`;
  }
  box.innerHTML = `${chipsHtml(SIB_METRICS.map(([v, l]) => ({ v, l: t(l) })), sib.metric, "sib-metric", t("Growth by age"))}<div class="chart-block">${chart}</div>`;
  onAll(box, "[data-sib-metric]", (b) => {
    sib.metric = b.dataset.sibMetric;
    drawSibGrowth(kids);
  });
}

function sibMilestonesHtml(kids) {
  const first = (m) => Math.min(...kids.map((c) => c.milestones[m.key]?.age ?? Infinity));
  const rows = sib.data.milestones.filter((m) => kids.filter((c) => c.milestones[m.key]).length > 1).sort((a, b) => first(a) - first(b));
  if (!rows.length) return `<p class="muted-note">${t("Milestones both have show up here.")}</p>`;
  const cell = (c, m) => {
    const x = c.milestones[m.key];
    return `<td>${x ? esc(ageText(c.birth_date, x.date, x.about ? "month" : "day") || fmtMonths(0)) : "–"}</td>`;
  };
  return `<div class="scroll-x"><table class="sib-table"><thead><tr><th></th>${kids.map((c) => `<th>${esc(childName(c))}</th>`).join("")}</tr></thead><tbody>${rows
    .map((m) => `<tr><th>${m.icon} ${esc(inLang(m))}</th>${kids.map((c) => cell(c, m)).join("")}</tr>`)
    .join("")}</tbody></table></div>`;
}
