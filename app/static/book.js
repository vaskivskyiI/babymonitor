// A year as a photo book: a page to print or save as PDF, made of the moments.
// Uses the same full-screen sheet as the doctor's summary (summary.js).
//
// The book is made of A4 pages that look the same on the screen and on paper:
// every size on a page is a share of its width (--u, see mychild.css). What was
// recorded becomes rows (a pair of photos, a collage, a quote…) that know
// roughly how much of a page they need; the photos take the space that is left.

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
  "Born on": "Дата народження",
  "at": "о",
  "weight": "вага",
  "length": "зріст",
  "Close the book": "Закрити книгу",
  "{n} pages": "Сторінок: {n}",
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
  $("print-sheet").classList.add("of-book");
  $("print-sheet").classList.remove("hidden");
  document.body.classList.add("modal-open", "sheet-open");
  $("print-sheet").scrollTop = 0;
  $("book-print").focus({ preventScroll: true });
}

const bookMoments = (y) =>
  mc.moments
    .filter((m) => m.kind !== "health" && m.date_precision !== "unknown" && m.date >= y.from && m.date <= y.to && (!book.favorites || m.favorite))
    .sort((a, b) => ((a.date + (a.time || "")) < (b.date + (b.time || "")) ? -1 : 1));
const bookPhotos = (m) => m.media.filter((f) => f.thumb_url);

const bookRatio = (f) => Math.min(1.9, Math.max(0.6, f.width && f.height ? f.width / f.height : 1.33));

function bookPhotoHtml(f, large) {
  return `<span class="bk-photo" style="--r:${bookRatio(f).toFixed(2)}"><img src="${large && f.kind === "image" ? f.view_url : f.thumb_url}" alt="" loading="lazy" decoding="async">${f.kind === "video" ? "<i>▶</i>" : ""}</span>`;
}

// ---------- rows ----------
// {html, size, text}: `size` is the share of a page (1 = half of it), and `text`
// says that the row is only as high as its words.

const LINE = 0.042; // one line of a story
const COLUMN = 86; // letters on a line across the page

const linesIn = (text, letters) => String(text || "").split("\n").reduce((n, l) => n + Math.max(1, Math.ceil(l.length / letters)), 0);

// A long story goes over several rows, broken between paragraphs or sentences.
function bookParts(text, most) {
  const out = [""];
  for (const piece of String(text).split(/(?<=\n)|(?<=[.!?…] )/)) {
    for (let rest = piece; rest; ) {
      const room = most - out.at(-1).length;
      if (rest.length <= room) {
        out[out.length - 1] += rest;
        rest = "";
      } else if (out.at(-1)) out.push("");
      else {
        const at = rest.lastIndexOf(" ", most) + 1 || most;
        out[out.length - 1] = rest.slice(0, at);
        out.push("");
        rest = rest.slice(at);
      }
    }
  }
  return out.map((x) => x.trim()).filter(Boolean);
}

function bookWords(m, story = m.story) {
  const title = momentTitle(m);
  const meta = [dateText(m), ageText(birthIso(), m.date, m.date_precision), m.place].filter(Boolean).join(" · ");
  const quote = m.kind === "quote";
  return `<div class="bk-words">${title && !(quote && !m.story) ? `<h3>${m.kind === "milestone" ? `<span class="bk-star">★</span> ` : ""}${esc(title)}</h3>` : ""}${story && !quote ? `<p class="bk-story">${esc(story)}</p>` : ""}<p class="bk-meta">${esc(meta)}</p></div>`;
}

const wordLines = (m, letters, story = m.story) => 1 + (momentTitle(m) ? 1.5 * linesIn(momentTitle(m), letters * 0.75) : 0) + (story ? linesIn(story, letters) : 0);

function bookCollage(photos, turned) {
  return `<div class="bk-photos n${photos.length} ${turned ? "turned" : ""}">${photos.map((f) => bookPhotoHtml(f, photos.length < 3)).join("")}</div>`;
}

// 7 photos: 4 and 3, never one left over.
function bookChunks(list) {
  const out = [];
  for (let rest = list; rest.length; ) {
    const n = rest.length <= 5 ? rest.length : rest.length === 6 ? 3 : 4;
    out.push(rest.slice(0, n));
    rest = rest.slice(n);
  }
  return out;
}

function textRows(m) {
  const title = momentTitle(m);
  if (m.kind === "quote") {
    const said = m.story || title;
    return bookParts(said, 900).map((part) => ({
      html: `<div class="bk-row bk-quote"><blockquote>${esc(part)}</blockquote>${bookWords(m)}</div>`,
      size: 0.27 + linesIn(part, 52) * 0.072 + (m.story && title ? 0.06 : 0),
      text: true,
      short: said.length < 90,
    }));
  }
  const letter = m.kind === "letter";
  return bookParts(m.story || " ", letter ? 1500 : 1700).concat(m.story ? [] : [""]).slice(0, m.story ? undefined : 1).map((part, i, all) => ({
    html: `<div class="bk-row bk-note ${letter ? "bk-letter" : ""}">${i ? `<p class="bk-story">${esc(part)}</p>` : bookWords(m, part)}</div>`,
    size: (letter ? 0.24 : 0.14) + (i ? 0 : 0.1) + linesIn(part, letter ? 72 : COLUMN) * (letter ? 0.05 : LINE),
    text: true,
    short: all.length === 1 && !letter && part.length < 130,
  }));
}

function bookRows(items) {
  const rows = [];
  const photosOf = new Map(items.map((m) => [m, bookPhotos(m)]));
  const short = (m) => (m.story || "").length <= 150 && momentTitle(m).length <= 60;
  let turned = false;
  let sincePage = 9; // a photo across a whole page is special only now and then
  for (let i = 0; i < items.length; i++) {
    const m = items[i];
    const photos = photosOf.get(m);
    sincePage++;
    if (!photos.length || m.kind === "quote" || m.kind === "letter") {
      if (photos.length) rows.push({ html: `<div class="bk-row">${bookCollage(photos.slice(0, 5))}</div>`, size: 0.9 });
      const mine = textRows(m);
      const before = rows.at(-1);
      // two short ones beside each other
      if (!photos.length && mine[0].short && before?.short) rows[rows.length - 1] = { ...before, html: `<div class="bk-row bk-two">${before.html}${mine[0].html}</div>`, size: Math.max(before.size, mine[0].size) + 0.06, short: false };
      else rows.push(...mine);
      continue;
    }
    const long = (m.story || "").length > 900;
    const story = long ? "" : m.story;
    const [f] = photos;
    const next = items[i + 1];
    const tall = bookRatio(f) <= 1;
    if (photos.length === 1 && m.favorite && tall && f.kind === "image" && short(m) && sincePage > 5) {
      rows.push({ html: `${bookPhotoHtml(f, true)}<div class="bk-over">${bookWords(m)}</div>`, whole: true });
      sincePage = 0;
    } else if (photos.length === 1 && short(m) && next && photosOf.get(next).length === 1 && short(next) && !["quote", "letter"].includes(next.kind) && !(next.favorite && sincePage > 4)) {
      rows.push({
        html: `<div class="bk-row bk-pair">${[m, next].map((x) => `<div class="bk-cell" style="--r:${bookRatio(photosOf.get(x)[0]).toFixed(2)}">${bookPhotoHtml(photosOf.get(x)[0], true)}${bookWords(x)}</div>`).join("")}</div>`,
        size: 0.66 + Math.max(wordLines(m, 36), wordLines(next, 36)) * LINE,
      });
      i++;
    } else if (photos.length === 1 && tall) {
      // words beside a tall photo
      rows.push({ html: `<div class="bk-row bk-side ${(turned = !turned) ? "turned" : ""}">${bookPhotoHtml(f, true)}${bookWords(m, story)}</div>`, size: Math.max(0.95, 0.2 + wordLines(m, 40, story) * LINE) });
    } else {
      bookChunks(photos).forEach((part, n) => {
        const words = n ? "" : bookWords(m, story);
        if (part.length === 3) turned = !turned;
        rows.push({ html: `<div class="bk-row">${bookCollage(part, turned)}${words}</div>`, size: (part.length > 3 ? 0.95 : 0.78) + (n ? 0 : wordLines(m, COLUMN, story) * LINE) });
      });
    }
    if (long) rows.push(...textRows({ ...m, title: "", catalog_key: null }));
  }
  return rows;
}

// ---------- pages ----------

const PAGE_HOLDS = 2;

function bookPages(chapters) {
  const pages = [];
  let page = null;
  const start = (running) => pages.push((page = { rows: [], left: PAGE_HOLDS, running }));
  for (const { title, rows, apart } of chapters) {
    if (!rows.length) continue;
    const head = `<h2>${esc(title)}</h2>`;
    const need = (r) => (r.whole ? 0 : r.size);
    // a heading never stands alone at the foot of a page
    if (!page || apart || page.left < 0.2 + Math.max(0.5, need(rows[0]))) start(title);
    page.rows.push(head);
    page.left -= 0.2;
    for (const r of rows) {
      if (r.whole) {
        // on the page after this one, which goes on filling up meanwhile
        pages.push({ whole: r.html, running: title });
        continue;
      }
      if (page.left < r.size - (r.text ? 0.04 : 0.16) && page.rows.at(-1) !== head) start(title);
      page.rows.push(r.html);
      page.left -= r.size;
      if (!r.text) page.photos = true;
    }
    page.running = title;
  }
  return pages;
}

function bookFactsRows(y) {
  const out = [];
  if (y.life != null) { // the totals exist per month of age only
    const sum = { counts: {}, sums: {}, last: {} };
    for (const c of mc.story.chapters.slice(y.life * 12, y.life * 12 + 12)) {
      for (const part of ["counts", "sums"]) for (const [k, v] of Object.entries(c.tracking?.[part] || {})) sum[part][k] = (sum[part][k] || 0) + v;
      Object.assign(sum.last, c.tracking?.last || {});
    }
    const parts = trackingParts(sum).map(({ ct, text }) => {
      const [big, more] = text.split(" · ");
      return `<div><span>${esc(ct.icon)}</span><b>${esc(big)}</b><small>${esc(t(ct.label))}${more ? `<br>${esc(more)}` : ""}</small></div>`;
    });
    if (parts.length) out.push({ title: t("The year in numbers"), rows: [{ html: `<div class="bk-row bk-numbers">${parts.join("")}</div>`, size: Math.ceil(parts.length / 4) * 0.34, text: true }] });
  }
  return out;
}

function bookNewRows(milestones) {
  const rows = [];
  for (let i = 0; i < milestones.length; i += 22) {
    const part = milestones.slice(i, i + 22);
    rows.push({
      html: `<ul class="bk-row bk-list">${part.map((m) => `<li><span>${momentIcon(m)}</span><div>${esc(momentTitle(m))}<time>${esc([dateText({ ...m, time: "" }), ageText(birthIso(), m.date, m.date_precision)].filter(Boolean).join(" · "))}</time></div></li>`).join("")}</ul>`,
      size: 0.06 + Math.ceil(part.length / 2) * 0.152,
      text: true,
    });
  }
  return rows.length ? [{ title: t("What was new"), rows }] : [];
}

// The first page of the first year: when, how heavy, how long.
function bookBirthPage(y, moments) {
  const birth = birthIso();
  if (y.life !== 0) return [];
  const { birth_time: at, birth_weight_g: g, birth_length_cm: cm, name } = mc.story;
  const photo = moments.filter((m) => m.date === birth && m.date_precision === "day").flatMap(bookPhotos).find((f) => f.kind === "image");
  const number = (v, digits) => v.toLocaleString(locale(), { maximumFractionDigits: digits });
  const uk = state.lang === "uk";
  const facts = [
    at && [at, t("Hour of birth")],
    g && [`${number(g / 1000, 2)} ${uk ? "кг" : "kg"}`, t("weight")],
    cm && [`${number(cm, 1)} ${uk ? "см" : "cm"}`, t("length")],
  ].filter(Boolean);
  return [{
    birth: `${photo ? bookPhotoHtml(photo, true) : `<div class="bk-sun" aria-hidden="true"></div>`}
      <small>${t("Born on")}</small><h2>${esc(parseDay(birth).toLocaleDateString(locale(), { day: "numeric", month: "long", year: "numeric" }))}</h2>${name ? `<h3>${esc(name)}</h3>` : ""}
      ${facts.length ? `<dl>${facts.map(([v, l]) => `<div><dd>${esc(v)}</dd><dt>${esc(l)}</dt></div>`).join("")}</dl>` : ""}`,
    running: "",
  }];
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

function bookComparedRows(list) {
  const age = (z) => (birthIso() && z.date > birthIso() ? ageText(birthIso(), z.date) : "");
  const rows = list.flatMap((x) =>
    bookChunks(x.years).map((years, n) => ({
      html: `<div class="bk-row bk-years">${n ? "" : `<h3>${esc(x.icon)} ${esc(inLang(x))}</h3>${x.idea ? `<p class="bk-meta">${esc(x.idea)}</p>` : ""}`}
        <div>${years.map((z) => `<figure style="--r:${bookRatio(z.photo).toFixed(2)}">${bookPhotoHtml(z.photo, years.length < 4)}<figcaption>${z.year}<small>${esc(age(z))}</small></figcaption></figure>`).join("")}</div></div>`,
      size: 0.84,
    }))
  );
  return rows.length ? [{ title: t("Year by year"), rows, apart: true }] : [];
}

function bookPageHtml(p, n) {
  const kind = p.whole ? "bk-whole" : p.birth ? "bk-birth" : "";
  const inner = p.whole || p.birth || p.rows.join("");
  return `<section class="bk-page ${kind} ${p.photos || p.whole || p.birth ? "" : "bk-words-only"}"><div class="bk-in">${inner}</div><footer><span>${esc(p.running)}</span><span>${n}</span></footer></section>`;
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
      [key, title] = n < 0 ? ["-1", t("Before birth")] : [String(n), chapterTitle(n).replace("🎂 ", "")];
    } else [key, title] = [m.date.slice(0, 7), parseDay(m.date).toLocaleDateString(locale(), { month: "long" })];
    if (!chapters.has(key)) chapters.set(key, { title, items: [] });
    chapters.get(key).items.push(m);
  }
  const ordered = [...chapters].sort((a, b) => (a[0] === "z") - (b[0] === "z")).map(([, c]) => c);
  const compared = bookCompared(y);
  const milestones = moments.filter((m) => m.kind === "milestone");
  const range = `${hDay(y.from || birth)} – ${hDay(y.to < todayIso() ? y.to : todayIso())}`;
  const pages = [
    ...bookBirthPage(y, moments),
    ...bookPages([...bookFactsRows(y), ...bookNewRows(milestones)]),
    ...bookPages([...ordered.map((c) => ({ title: c.title, rows: bookRows(c.items) })), ...(book.compare ? bookComparedRows(compared) : [])]),
  ];
  const box = $("print-sheet");
  box.setAttribute("aria-label", t("Photo book"));
  box.innerHTML = `<div class="sheet-bar book-bar">
      <strong>${t("Photo book")}</strong>
      <select id="book-year" aria-label="${t("Book of")}">${years.map((x) => `<option value="${x.v}" ${x.v === book.year ? "selected" : ""}>${esc(x.l)}</option>`).join("")}</select>
      <label class="switch-label"><input type="checkbox" id="book-fav" ${book.favorites ? "checked" : ""}> ♥ ${t("Only favorites")}</label>
      ${compared.length ? `<label class="switch-label"><input type="checkbox" id="book-compare" ${book.compare ? "checked" : ""}> ${t("Year by year pages")}</label>` : ""}
      ${covers.length > 1 ? `<button type="button" class="btn secondary" id="book-cover">${t("Other cover photo")}</button>` : ""}
      <button type="button" class="btn" id="book-print">${t("Print or save as PDF")}</button>
      <button type="button" class="icon-btn sheet-quit" aria-label="${t("Close the book")}" title="${t("Close the book")}">${icon("close")}</button>
      <small>${fill("{n} pages", { n: pages.length + 1 })} · ${t('In the print window choose "Save as PDF". Health notes are left out.')}</small></div>
    <style>@page { size: A4 portrait; margin: 0; }</style>
    <article class="book">
      <header class="bk-page bk-cover ${cover ? "" : "plain"}">${cover ? bookPhotoHtml(cover, true) : ""}<div><p>${esc(y.l)}</p><h1>${esc(name || t("Our story"))}</h1><small>${esc(range)}</small></div></header>
      ${pages.map((p, i) => bookPageHtml(p, i + 2)).join("")}
      ${moments.length ? "" : `<p class="bk-empty">${t("Nothing recorded in this year yet.")}</p>`}
    </article>`;
  const again = (id, change) => (e) => {
    change(e);
    renderBook();
    $(id)?.focus({ preventScroll: true });
  };
  $("book-year").onchange = again("book-year", (e) => ((book.year = e.target.value), (book.cover = 0)));
  $("book-fav").onchange = again("book-fav", (e) => ((book.favorites = e.target.checked), (book.cover = 0)));
  if ($("book-compare")) $("book-compare").onchange = again("book-compare", (e) => (book.compare = e.target.checked));
  if ($("book-cover")) $("book-cover").onclick = again("book-cover", () => book.cover++);
  box.querySelector(".sheet-quit").onclick = closeSummary;
  $("book-print").onclick = printBook;
}

// Printing before the photos have arrived would leave holes.
async function printBook() {
  const button = $("book-print");
  button.disabled = true;
  button.textContent = t("Preparing the photos…");
  const images = [...document.querySelectorAll(".book img")];
  const results = await Promise.allSettled(
    images.map((img) => {
      img.loading = "eager"; // those further down have not been asked for yet
      if (img.complete && img.naturalWidth) return null;
      return new Promise((resolve, reject) => {
        img.onload = resolve;
        img.onerror = reject;
        if (img.complete && img.currentSrc && !img.naturalWidth) reject();
      });
    })
  );
  button.disabled = false;
  button.textContent = t("Print or save as PDF");
  if (!images.length || images[0].isConnected) {
    const missing = results.filter((r) => r.status === "rejected").length;
    if (missing) toast(fill("{n} photos could not be loaded and are missing in the book.", { n: missing }));
    window.print();
  }
}
