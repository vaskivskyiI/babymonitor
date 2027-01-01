// A year as a photo book: a page to print or save as PDF, made of the moments.
// Uses the same full-screen sheet as the doctor's summary (summary.js).

Object.assign(I18N.uk, {
  "Photo book": "Фотокнига",
  "Book of": "Книга за",
  "The first year": "Перший рік",
  "The {n}. year": "{n}-й рік",
  "Year {y}": "{y} рік",
  "Only favorites": "Лише улюблені",
  "Other cover photo": "Інша обкладинка",
  "Preparing the photos…": "Готуємо фото…",
  "{n} photos could not be loaded and are missing in the book.": "Не вдалося завантажити фото: {n}. У книзі їх немає.",
  "Year by year": "Рік за роком",
  "Year by year pages": "Сторінки «Рік за роком»",
  "The year in numbers": "Рік у цифрах",
  "What was new": "Що було нового",
  "Nothing recorded in this year yet.": "За цей рік ще нічого не записано.",
  "Sometime": "Колись",
  "In the print window choose \"Save as PDF\". Health notes are left out.": "У вікні друку виберіть «Зберегти як PDF». Записи про здоров'я не входять.",
});

const book = { year: null, favorites: false, cover: 0, compare: true, occasions: [] };

// Years of life when the birth date is known, and calendar years.
function bookYears() {
  const birth = birthIso();
  const dated = mc.moments.filter((m) => m.date_precision !== "unknown");
  const out = [];
  if (birth) {
    const last = Math.floor(ageParts(birth, todayIso()).months / 12);
    for (let n = 0; n <= last; n++) {
      const from = addYears(birth, n);
      // what came before the birth opens the first book
      out.push({ v: `life-${n}`, l: n ? fill("The {n}. year", { n: n + 1 }) : t("The first year"), from: n ? from : "", to: addDays(addYears(birth, n + 1), -1), life: n });
    }
  }
  for (const y of [...new Set(dated.map((m) => m.date.slice(0, 4)))].sort()) out.push({ v: y, l: fill("Year {y}", { y }), from: `${y}-01-01`, to: `${y}-12-31` });
  return out;
}

function addYears(iso, n) {
  const d = parseDay(iso);
  const last = new Date(d.getFullYear() + n, d.getMonth() + 1, 0).getDate(); // 29 February
  return isoDay(new Date(d.getFullYear() + n, d.getMonth(), Math.min(d.getDate(), last)));
}

async function openBook() {
  summary.from = document.activeElement;
  try {
    [book.occasions] = await Promise.all([api("/api/years").catch(() => []), fetchMoments()]); // without a connection: no comparison
  } catch (err) {
    return failed(err);
  }
  const years = bookYears();
  if (!years.length) return toast(t("Nothing recorded in this year yet."));
  // the newest year that has something in it
  if (!years.some((y) => y.v === book.year)) book.year = ([...years].reverse().find((y) => y.life != null && bookMoments(y).length) || years[0]).v;
  renderBook();
  $("print-sheet").classList.remove("hidden");
  document.body.classList.add("modal-open", "sheet-open");
  $("print-sheet").scrollTop = 0;
  $("book-print").focus();
}

const bookMoments = (y) =>
  mc.moments
    .filter((m) => m.kind !== "health" && m.date_precision !== "unknown" && m.date >= y.from && m.date <= y.to && (!book.favorites || m.favorite))
    .sort((a, b) => ((a.date + (a.time || "")) < (b.date + (b.time || "")) ? -1 : 1));
const bookPhotos = (m) => m.media.filter((f) => f.thumb_url);

function bookPhotoHtml(f, large) {
  return `<span class="bk-photo">${`<img src="${large && f.kind === "image" ? f.view_url : f.thumb_url}" alt="" decoding="async">`}${f.kind === "video" ? "<i>▶</i>" : ""}</span>`;
}

function bookMomentHtml(m) {
  const photos = bookPhotos(m);
  const title = momentTitle(m);
  const meta = [dateText(m), ageText(birthIso(), m.date, m.date_precision), m.place].filter(Boolean).join(" · ");
  const words =
    m.kind === "quote"
      ? `<blockquote>${esc(m.story || title)}</blockquote>${m.story && title ? `<p>${esc(title)}</p>` : ""}`
      : `${title ? `<h3>${m.kind === "milestone" ? `${momentIcon(m)} ` : ""}${esc(title)}</h3>` : ""}${m.story ? `<p class="bk-story">${esc(m.story)}</p>` : ""}`;
  return `<article class="bk-moment ${m.kind}">${photos.length ? `<div class="bk-photos n${Math.min(photos.length, 3)}">${photos.map((f) => bookPhotoHtml(f, photos.length < 3)).join("")}</div>` : ""}${words}<p class="bk-meta">${esc(meta)}</p></article>`;
}

function bookNumbersHtml(y) {
  if (y.life == null) return ""; // the totals exist per month of age only
  const sum = { counts: {}, sums: {}, last: {} };
  for (const c of mc.story.chapters.slice(y.life * 12, y.life * 12 + 12)) {
    for (const part of ["counts", "sums"]) for (const [k, v] of Object.entries(c.tracking?.[part] || {})) sum[part][k] = (sum[part][k] || 0) + v;
    Object.assign(sum.last, c.tracking?.last || {});
  }
  const line = trackingLineHtml(sum);
  return line ? `<section class="bk-numbers"><h2>${t("The year in numbers")}</h2>${line}</section>` : "";
}

// Occasions that fall into this year and have a photo in at least one other
// year before it: one picture per year, up to the year of the book.
function bookCompared(y) {
  const from = y.from || birthIso();
  const series = new Set(book.occasions.filter((x) => x.idea).map((x) => x.key)); // have a row of their own
  return book.occasions
    .map((x) => {
      const years = x.years
        .filter((z) => z.date <= y.to)
        .map((z) => {
          const moments = z.moments.map(momentById).filter((m) => m && (x.idea || !series.has(m.occasion)) && (!book.favorites || m.favorite) && bookPhotos(m).length);
          const best = x.idea ? moments[0] : [...moments].sort((a, b) => b.favorite - a.favorite)[0];
          return best && { ...z, photo: bookPhotos(best).find((f) => f.kind === "image") || bookPhotos(best)[0] };
        })
        .filter(Boolean);
      return { ...x, years };
    })
    .filter((x) => x.years.length > 1 && x.years.at(-1).date >= from);
}

function bookComparedHtml(list) {
  if (!list.length) return "";
  const age = (z) => (birthIso() && z.date > birthIso() ? ageText(birthIso(), z.date) : "");
  return `<section class="bk-chapter bk-years"><h2>${t("Year by year")}</h2>${list
    .map(
      (x) => `<div class="bk-occasion"><h3>${esc(x.icon)} ${esc(inLang(x))}</h3>${x.idea ? `<p class="bk-meta">${esc(x.idea)}</p>` : ""}
      <div class="bk-row">${x.years.map((z) => `<figure>${bookPhotoHtml(z.photo, true)}<figcaption>${z.year}<small>${esc(age(z))}</small></figcaption></figure>`).join("")}</div></div>`
    )
    .join("")}</section>`;
}

function renderBook() {
  const years = bookYears();
  const y = years.find((x) => x.v === book.year);
  const moments = bookMoments(y);
  const birth = birthIso();
  const name = mc.story.name || "";
  // cover candidates: favorites first
  const covers = [...moments].sort((a, b) => b.favorite - a.favorite).flatMap((m) => bookPhotos(m).filter((f) => f.kind === "image"));
  const cover = covers.length ? covers[book.cover % covers.length] : null;
  const chapters = new Map();
  for (const m of moments) {
    let key, title;
    if (m.date_precision === "year") [key, title] = ["z", t("Sometime")];
    else if (y.life != null) {
      const n = ageParts(birth, m.date).months;
      [key, title] = n < 0 ? ["-1", t("Before birth")] : [String(n), chapterTitle(n)];
    } else [key, title] = [m.date.slice(0, 7), parseDay(m.date).toLocaleDateString(locale(), { month: "long" })];
    if (!chapters.has(key)) chapters.set(key, { title, items: [] });
    chapters.get(key).items.push(m);
  }
  const ordered = [...chapters].sort((a, b) => (a[0] === "z") - (b[0] === "z")).map(([, c]) => c);
  const compared = bookCompared(y);
  const milestones = moments.filter((m) => m.kind === "milestone");
  const range = `${hDay(y.from || birth)} – ${hDay(y.to < todayIso() ? y.to : todayIso())}`;
  const box = $("print-sheet");
  box.setAttribute("aria-label", t("Photo book"));
  box.innerHTML = `<div class="sheet-bar">
      <label>${t("Book of")} <select id="book-year">${years.map((x) => `<option value="${x.v}" ${x.v === book.year ? "selected" : ""}>${esc(x.l)}</option>`).join("")}</select></label>
      <label class="switch-label"><input type="checkbox" id="book-fav" ${book.favorites ? "checked" : ""}> ♥ ${t("Only favorites")}</label>
      ${compared.length ? `<label class="switch-label"><input type="checkbox" id="book-compare" ${book.compare ? "checked" : ""}> ${t("Year by year pages")}</label>` : ""}
      ${covers.length > 1 ? `<button type="button" class="btn secondary" id="book-cover">${t("Other cover photo")}</button>` : ""}
      <button type="button" class="btn" id="book-print">${t("Print or save as PDF")}</button>
      <button type="button" class="btn secondary" id="sheet-close">${t("Close")}</button>
      <small>${t('In the print window choose "Save as PDF". Health notes are left out.')}</small></div>
    <article class="sheet book">
      <header class="bk-cover">${cover ? bookPhotoHtml(cover, true) : `<div class="bk-noimg" aria-hidden="true">📖</div>`}<h1>${esc(name || t("Our story"))}</h1><p>${esc(y.l)}</p><small>${esc(range)}</small></header>
      ${moments.length ? "" : `<p>${t("Nothing recorded in this year yet.")}</p>`}
      ${bookNumbersHtml(y)}
      ${milestones.length ? `<section class="bk-list"><h2>${t("What was new")}</h2><ul>${milestones.map((m) => `<li><span>${momentIcon(m)} ${esc(momentTitle(m))}</span><time>${esc(dateText({ ...m, time: "" }))}</time></li>`).join("")}</ul></section>` : ""}
      ${ordered.map((c) => `<section class="bk-chapter"><h2>${esc(c.title)}</h2><div class="bk-grid">${c.items.map(bookMomentHtml).join("")}</div></section>`).join("")}
      ${book.compare ? bookComparedHtml(compared) : ""}
    </article>`;
  const again = (id, change) => (e) => {
    change(e);
    renderBook();
    $(id)?.focus();
  };
  $("book-year").onchange = again("book-year", (e) => ((book.year = e.target.value), (book.cover = 0)));
  $("book-fav").onchange = again("book-fav", (e) => ((book.favorites = e.target.checked), (book.cover = 0)));
  if ($("book-compare")) $("book-compare").onchange = again("book-compare", (e) => (book.compare = e.target.checked));
  if ($("book-cover")) $("book-cover").onclick = again("book-cover", () => book.cover++);
  $("sheet-close").onclick = closeSummary;
  $("book-print").onclick = printBook;
}

// Printing before the photos have arrived would leave holes.
async function printBook() {
  const button = $("book-print");
  button.disabled = true;
  button.textContent = t("Preparing the photos…");
  const images = [...document.querySelectorAll(".book img")];
  const results = await Promise.allSettled(images.map((img) => img.decode()));
  button.disabled = false;
  button.textContent = t("Print or save as PDF");
  if (!images.length || images[0].isConnected) {
    const missing = results.filter((r) => r.status === "rejected").length;
    if (missing) toast(fill("{n} photos could not be loaded and are missing in the book.", { n: missing }));
    window.print();
  }
}
