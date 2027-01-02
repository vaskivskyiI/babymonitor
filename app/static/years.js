// What comes round every year: the family's own traditions (on the Milestones
// page) and one occasion next to itself year after year (on the Story page).

Object.assign(I18N.uk, {
  "Our traditions": "Наші традиції",
  "Days you mark every year: a name day, the day you moved in. They are suggested when they come round, and you get a notification a week ahead.":
    "Дні, які ви відзначаєте щороку: іменини, день переїзду. Коли вони настають, застосунок їх пропонує, а за тиждень надсилає сповіщення.",
  "+ Add a tradition": "+ Додати традицію",
  "New tradition": "Нова традиція",
  "Edit tradition": "Редагувати традицію",
  "What is it called?": "Як вона називається?",
  "When": "Коли",
  "A fixed date": "Того самого числа",
  "A weekday, such as the second Sunday in May": "День тижня, наприклад друга неділя травня",
  "Counted from Easter": "Рахуючи від Великодня",
  "On the birthday": "У день народження",
  "Which one": "Який за рахунком",
  "the last": "останній",
  "Weekday": "День тижня",
  "Days": "Днів",
  "after Easter": "після Великодня",
  "before Easter": "до Великодня",
  "Western": "західний",
  "Orthodox": "православний",
  "Which Easter": "Який Великдень",
  "Yearly photo: what should it show? (optional)": "Щорічне фото: що на ньому має бути? (необов'язково)",
  "For example: on the blue chair, next to the door": "Наприклад: на синьому кріслі, біля дверей",
  "The same pose or place every year. When you take the next one, the last one is shown as a guide.": "Та сама поза чи місце щороку. Коли робитимете наступне, побачите попереднє як зразок.",
  "+ Yearly photo": "+ Щорічне фото",
  "Birthday photo": "Фото на день народження",
  "Add the birth date in Settings": "Додайте дату народження в налаштуваннях",
  "Last time, {date}": "Минулого разу, {date}",
  "The first one of the series. Next year it will be shown here as a guide.": "Перше фото серії. Наступного року воно буде тут як зразок.",
  "Day of the month": "День",
  "Month": "Місяць",
  "Icon": "Іконка",
  "Whose tradition is it?": "Чия це традиція?",
  "The whole family": "Уся родина",
  "Give it a name": "Дайте назву",
  "There is no such day": "Такого дня немає",
  "Delete this tradition? What you recorded stays.": "Видалити цю традицію? Записане залишиться.",
  "every year": "щороку",
  "next: {date}": "далі: {date}",
  "Yearly": "Щороку",
  "Nothing recorded": "Нічого не записано",
  "+ Add": "+ Додати",
  "the day of birth": "день народження дитини",
  "Shows moments dated on these days. For a party on another day, open the moment and choose the occasion under “More details”.":
    "Тут моменти з датами цих днів. Якщо святкували іншого дня, відкрийте момент і виберіть подію в «Докладніше».",
  "Yearly occasion": "Щорічна подія",
  "Same occasion, year after year": "Та сама подія, рік за роком",
});

const NO_TRADITIONS = { traditions: [], occasions: [] };
const TRADITION_ICONS = ["🎉", "🎂", "🎈", "🏠", "💍", "🎁", "⛪", "🕯️", "🌷", "⛰️", "🏖️", "🏕️", "🍰", "🥞", "🎄", "📸", "❤️", "⭐"];

const traditions = () => mc.traditions.traditions.filter((x) => !mc.moments.some((m) => m.pending && m.occasion === x.occasion));
const inTradition = (x) => x.start <= mc.miles.today && mc.miles.today <= x.end;

// Options for the moment form: any occasion, whatever day it was celebrated.
const occasionOptions = (current) =>
  [{ v: "", l: "–" }, ...mc.traditions.occasions.map((x) => ({ v: x.key, l: `${x.icon} ${inLang(x)}` })), ...mc.traditions.traditions.map((x) => ({ v: x.occasion, l: `${x.icon} ${x.name}` }))]
    .map((x) => `<option value="${x.v}" ${x.v === (current || "") ? "selected" : ""}>${esc(x.l)}</option>`)
    .join("");

// ---------- traditions ----------

function traditionRowHtml(x, all = false) {
  const day = x.date && parseDay(x.date).toLocaleDateString(locale(), { day: "numeric", month: "long", ...(all ? { year: "numeric" } : {}) });
  const record = canEdit() && inTradition(x) ? `<button type="button" class="btn" data-trad-record="${x.id}">${t("Record")}</button>` : "";
  const edit = all && canEdit() ? `<button type="button" class="icon-btn" data-trad-edit="${x.id}" aria-label="${t("Edit")}: ${esc(x.name)}" title="${t("Edit")}">✏️</button>` : "";
  return `<div class="ms-row"><span class="ms-ico" aria-hidden="true">${esc(x.icon)}</span>
    <div class="ms-main"><strong>${esc(x.name)}</strong><small>${esc(!day ? t("Add the birth date in Settings") : all ? fill("next: {date}", { date: day }) : `🗓️ ${day} · ${t("every year")}`)}</small>${x.photo_idea ? `<small>📸 ${esc(x.photo_idea)}</small>` : ""}</div>${edit}${record}</div>`;
}

function traditionsHtml() {
  const list = mc.traditions.traditions;
  if (!list.length && !canEdit()) return "";
  return `<section class="trad"><h2>${t("Our traditions")}</h2>
    ${list.length ? `<div class="ms-list">${[...list].sort((a, b) => (a.date || "9").localeCompare(b.date || "9")).map((x) => traditionRowHtml(x, true)).join("")}</div>` : `<p class="field-help">${t("Days you mark every year: a name day, the day you moved in. They are suggested when they come round, and you get a notification a week ahead.")}</p>`}
    ${canEdit() ? `<button type="button" class="btn secondary" data-trad-add>${t("+ Add a tradition")}</button> <button type="button" class="btn secondary" data-trad-photo>${t("+ Yearly photo")}</button>` : ""}</section>`;
}

function bindTraditions(root) {
  const byId = (id) => mc.traditions.traditions.find((x) => String(x.id) === id);
  onAll(root, "[data-trad-record]", (b) => recordTradition(byId(b.dataset.tradRecord)));
  onAll(root, "[data-trad-edit]", (b) => editTradition(byId(b.dataset.tradEdit)));
  onAll(root, "[data-trad-add]", () => editTradition());
  onAll(root, "[data-trad-photo]", () => editTradition(null, { name: t("Birthday photo"), icon: "📸", day: "birthday" }));
}

function recordTradition(x) {
  const today = todayIso();
  openMomentForm(null, { kind: "celebration", title: x.name, occasion: x.occasion, date: x.date > today ? today : x.date });
}

// A rule as the server keeps it (occasions.py: day_in), and the fields for it.
function ruleParts(rule) {
  const parts = { kind: "date", day: Number(todayIso().slice(8)), month: Number(todayIso().slice(5, 7)), n: 2, w: 7, off: 1, easter: "easter" };
  const nums = rule.split("-").map(Number);
  const easter = rule.match(/^(easter|pascha)([+-]\d+)$/);
  if (rule === "birthday") parts.kind = "birthday";
  else if (easter) Object.assign(parts, { kind: "easter", easter: easter[1], off: Number(easter[2]) });
  else if (nums.length === 3) Object.assign(parts, { kind: "weekday", month: nums[0], n: nums[1], w: nums[2] });
  else Object.assign(parts, { month: nums[0], day: nums[1] });
  return parts;
}

const RULE_KINDS = [["date", "A fixed date"], ["weekday", "A weekday, such as the second Sunday in May"], ["easter", "Counted from Easter"], ["birthday", "On the birthday"]];

function ruleFieldsHtml(rule) {
  const r = ruleParts(rule);
  const select = (id, label, options, current) =>
    `<select id="${id}" aria-label="${t(label)}">${options.map(([v, l]) => `<option value="${v}" ${v === current ? "selected" : ""}>${esc(l)}</option>`).join("")}</select>`;
  const months = Array.from({ length: 12 }, (_, i) => [i + 1, new Date(2024, i, 1).toLocaleDateString(locale(), { month: "long" })]);
  const weekdays = Array.from({ length: 7 }, (_, i) => [i + 1, new Date(2024, 0, i + 1).toLocaleDateString(locale(), { weekday: "long" })]); // 1 January 2024: a Monday
  const row = (kind, inner) => `<div class="row tr-rule ${r.kind === kind ? "" : "hidden"}" data-rule="${kind}">${inner}</div>`;
  return `<div class="field"><label for="tr-kind">${t("When")}</label>${select("tr-kind", "When", RULE_KINDS.map(([v, l]) => [v, t(l)]), r.kind)}
    ${row("date", select("tr-day", "Day of the month", Array.from({ length: 31 }, (_, i) => [i + 1, String(i + 1)]), r.day) + select("tr-month", "Month", months, r.month))}
    ${row("weekday", select("tr-n", "Which one", [1, 2, 3, 4, 5].map((n) => [n, n === 5 ? t("the last") : `${n}.`]), r.n) + select("tr-w", "Weekday", weekdays, r.w) + select("tr-month2", "Month", months, r.month))}
    ${row("easter", `<input type="number" id="tr-off" min="0" max="60" value="${Math.abs(r.off)}" aria-label="${t("Days")}">` + select("tr-side", "Counted from Easter", [["+", t("after Easter")], ["-", t("before Easter")]], r.off < 0 ? "-" : "+") + select("tr-easter", "Which Easter", [["easter", t("Western")], ["pascha", t("Orthodox")]], r.easter))}</div>`;
}

function readRule() {
  const two = (id) => $(id).value.padStart(2, "0");
  return {
    date: () => `${two("tr-month")}-${two("tr-day")}`,
    weekday: () => `${two("tr-month2")}-${$("tr-n").value}-${$("tr-w").value}`,
    easter: () => `${$("tr-easter").value}${$("tr-side").value}${Math.min(60, Math.abs(Math.round(Number($("tr-off").value) || 0)))}`,
    birthday: () => "birthday",
  }[$("tr-kind").value]();
}

async function editTradition(x = null, preset = {}) {
  const form = { name: x?.name || "", icon: x?.icon || TRADITION_ICONS[0], day: x?.day || todayIso().slice(5), child_id: x?.child_id ?? null, photo_idea: x?.photo_idea || "", ...preset };
  const icons = [...new Set([form.icon, ...TRADITION_ICONS])];
  for (;;) {
    const option = (v, label, on) => `<option value="${v}" ${on ? "selected" : ""}>${esc(label)}</option>`;
    const answer = askModal(
      t(x ? "Edit tradition" : "New tradition"),
      `<div class="trad-form">
        <div class="field"><label for="tr-name">${t("What is it called?")}</label><input type="text" id="tr-name" maxlength="100" value="${esc(form.name)}"></div>
        ${ruleFieldsHtml(form.day)}
        <div class="field"><label for="tr-idea">${t("Yearly photo: what should it show? (optional)")}</label><input type="text" id="tr-idea" maxlength="300" value="${esc(form.photo_idea)}" placeholder="${t("For example: on the blue chair, next to the door")}">
          <p class="field-help">${t("The same pose or place every year. When you take the next one, the last one is shown as a guide.")}</p></div>
        <div class="field"><label for="tr-icon">${t("Icon")}</label><select id="tr-icon">${icons.map((i) => option(esc(i), i, i === form.icon)).join("")}</select></div>
        ${state.children.length > 1 ? `<div class="field"><label for="tr-child">${t("Whose tradition is it?")}</label><select id="tr-child">${option("", t("The whole family"), form.child_id == null)}${state.children.map((c) => option(c.id, childName(c), c.id === form.child_id)).join("")}</select></div>` : ""}</div>`,
      [{ label: t("Save"), value: "save", primary: true }, ...(x ? [{ label: t("Delete"), value: "delete" }] : []), { label: t("Cancel"), value: null }]
    );
    $("tr-kind").onchange = (e) => document.querySelectorAll(".tr-rule").forEach((el) => el.classList.toggle("hidden", el.dataset.rule !== e.target.value));
    const choice = await answer;
    if (!choice) return;
    Object.assign(form, { name: $("tr-name").value.trim(), icon: $("tr-icon").value, day: readRule(), photo_idea: $("tr-idea").value.trim() });
    if ($("tr-child")) form.child_id = $("tr-child").value ? Number($("tr-child").value) : null;
    try {
      if (choice === "delete") {
        const sure = await askModal(`${x.icon} ${x.name}`, t("Delete this tradition? What you recorded stays."), [{ label: t("Delete"), value: true }, { label: t("Cancel"), value: null, primary: true }]);
        if (!sure) return;
        await api(`/api/traditions/${x.id}`, { method: "DELETE" });
      } else {
        if (!form.name) {
          toast(t("Give it a name"));
          continue;
        }
        await api(`/api/traditions${x ? `/${x.id}` : ""}`, { method: x ? "PUT" : "POST", body: JSON.stringify(form) });
        toast("Saved");
      }
      return await momentsChanged();
    } catch (err) {
      failed(err); // the form opens again with what was entered
      if (choice === "delete") return;
    }
  }
}

// For the next photo of a series: what it should show, and the last one.
function photoGuideHtml(moment) {
  const x = moment.occasion && mc.traditions.traditions.find((y) => y.occasion === moment.occasion);
  if (!x?.photo_idea) return "";
  const last = mc.moments
    .filter((m) => m.occasion === x.occasion && m.id !== moment.id && m.date < moment.date && m.date_precision !== "unknown" && seriesPhoto(m))
    .sort((a, b) => b.date.localeCompare(a.date))[0];
  return `<div class="photo-guide">${last ? `<img src="${seriesPhoto(last).view_url}" alt="">` : ""}<div><strong>📸 ${esc(x.photo_idea)}</strong>
    <small>${esc(last ? fill("Last time, {date}", { date: dateText({ ...last, time: "" }) }) : t("The first one of the series. Next year it will be shown here as a guide."))}</small></div></div>`;
}
const seriesPhoto = (m) => m.media.find((f) => f.kind === "image" && f.thumb_url);

// ---------- the same occasion, year after year ----------

const yearly = { data: null, key: null, request: 0 };

async function renderYears() {
  const body = $("story-body");
  const mine = ++yearly.request;
  const child = state.child?.id;
  if (yearly.child !== child) Object.assign(yearly, { data: null, key: null, child });
  if (!yearly.data) body.innerHTML = `<p class="muted-note">${t("Loading…")}</p>`;
  let data;
  try {
    data = await api("/api/years");
  } catch (err) {
    return failed(err);
  }
  if (mine !== yearly.request || mc.view !== "years") return;
  yearly.data = data.filter((x) => x.years.length);
  drawYears();
}

function drawYears() {
  const body = $("story-body");
  const full = (x) => x.years.filter((y) => y.moments.length).length;
  // starts with the one there is most to compare of
  if (!yearly.data.some((x) => x.key === yearly.key)) yearly.key = [...yearly.data].sort((a, b) => full(b) - full(a))[0]?.key;
  const x = yearly.data.find((y) => y.key === yearly.key);
  if (!x) {
    body.innerHTML = `<p class="muted-note">${t("Nothing recorded")}</p>`;
    return;
  }
  const scroll = body.querySelector(".chip-row")?.scrollLeft || 0;
  body.innerHTML = `<p class="muted-note">${x.idea ? `📸 ${esc(x.idea)}` : t("Same occasion, year after year")}</p>
    ${chipsHtml(yearly.data.map((y) => ({ v: y.key, l: `${y.icon} ${inLang(y)}` })), x.key, "occasion", t("Yearly occasion"))}
    <div class="sib-cols year-cols ${x.idea ? "series" : ""}">${x.years.map((y) => yearColumnHtml(x, y)).join("")}</div>
    <p class="field-help ms-note">${x.idea ? "" : t("Shows moments dated on these days. For a party on another day, open the moment and choose the occasion under “More details”.")}</p>`;
  body.querySelector(".chip-row").scrollLeft = scroll;
  const cols = body.querySelector(".year-cols");
  cols.scrollLeft = cols.scrollWidth; // the latest
  onAll(body, "[data-occasion]", (b) => {
    yearly.key = b.dataset.occasion;
    drawYears();
  });
  onAll(body, "[data-open]", (b) => openMomentForm(momentById(b.dataset.open)));
  onAll(body, "[data-file]", (b) => {
    const y = x.years[Number(b.closest("[data-year]").dataset.year)];
    // a series is looked through year by year, the rest within its year
    openLightbox(x.idea ? x.years.flatMap((z) => seriesOf(z).slice(0, 1)) : yearPhotos(y), b.dataset.file);
  });
  onAll(body, "[data-year-add]", (b) => {
    const y = x.years[Number(b.closest("[data-year]").dataset.year)];
    if (x.key === "birthday" && y.date === birthIso()) return openBirthMoment();
    const date = y.date > todayIso() ? todayIso() : y.date;
    if (x.milestone && x.milestone_year === y.year) openMomentForm(null, { kind: "milestone", catalog_key: x.milestone, date });
    else openMomentForm(null, { kind: "celebration", title: `${inLang(x)} ${y.year}`, occasion: x.key, date });
  });
}

const yearMoments = (y) => y.moments.map(momentById).filter(Boolean);
const yearPhotos = (y) => yearMoments(y).flatMap((m) => m.media.map((file) => ({ file, moment: m })));

const seriesOf = (y) => yearMoments(y).filter(seriesPhoto).map((m) => ({ file: seriesPhoto(m), moment: m }));

function yearColumnHtml(x, y) {
  const i = x.years.indexOf(y);
  const birth = birthIso();
  const moments = yearMoments(y);
  const photos = x.idea ? seriesOf(y).slice(0, 1) : yearPhotos(y).filter((p) => p.file.kind !== "document").slice(0, 3);
  const born = birth && y.date === birth;
  const age = born ? t("the day of birth") : birth ? ageText(birth, y.date) : "";
  return `<section class="sib-col" data-year="${i}"><h3>${y.year}</h3>${age ? `<p class="year-age">${esc(age)}</p>` : ""}
    ${photos.length ? `<div class="sib-photos n${photos.length}">${photos.map((p) => tileHtml(p.file, momentTitle(p.moment))).join("")}</div>` : ""}
    ${moments.length ? moments.map((m) => `<button type="button" class="link-btn year-moment" data-open="${m.id}">${momentIcon(m)} ${esc(momentTitle(m) || (m.story || "").slice(0, 60) || t(kindOf(m.kind).label))}</button>`).join("") : `<p class="muted-note">${t("Nothing recorded")}</p>`}
    ${canEdit() ? `<button type="button" class="btn secondary" data-year-add>${t("+ Add")}</button>` : ""}</section>`;
}
