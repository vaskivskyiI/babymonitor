// A year as a photo book: a page to print or save as PDF, made of the moments.
// Uses the same full-screen sheet as the doctor's summary (summary.js).
//
// The book is made of pages (A4 or square) that look the same on the screen and
// on paper: every size on a page is a share of its width (--u, see mychild.css).
// What was recorded becomes rows (a pair of photos, a collage, a quote…) that
// know how much of a page they need; the photos take the space that is left.
//
// No photo is ever cropped (collage.js), and videos have no place on paper:
// they are in the electronic book (ebook.js).

Object.assign(I18N.uk, {
  "Photo book": "Фотокнига",
  "Book of": "Книга за",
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
  "of milk": "молока",
  "diapers": "підгузків",
  "asleep": "сну",
  "feeds": "годувань",
  "of milk pumped": "зцідженого молока",
  "of water": "води",
  "baths": "купань",
  "meals": "прийомів їжі",
  "{n} whole days": "цілих діб: {n}",
  "{n} pages": "Сторінок: {n}",
  "Look": "Вигляд",
  "Paper": "Папір",
  "Font": "Шрифт",
  "Format": "Формат",
  "Ivory": "Слонова кістка",
  "White": "Білий",
  "Sand": "Пісок",
  "Sage": "Шавлія",
  "Blush": "Рум'янець",
  "Night": "Ніч",
  "Classic": "Класичний",
  "Modern": "Сучасний",
  "Handwritten": "Рукописний",
  "Square": "Квадрат",
  "In the print window choose \"Save as PDF\". Videos and health notes are left out.": "У вікні друку виберіть «Зберегти як PDF». Відео та записи про здоров'я не входять.",
});

// The look, kept on the server with the other choices (picks.look).
const BOOK_PAPERS = { ivory: "Ivory", white: "White", sand: "Sand", sage: "Sage", blush: "Blush", night: "Night" };
const BOOK_FONTS = { classic: "Classic", modern: "Modern", hand: "Handwritten" };
const BOOK_FORMATS = { a4: { name: "A4", w: 210, h: 297 }, square: { name: "Square", w: 210, h: 210 } };
const bookLook = () => ({ paper: "ivory", font: "classic", format: "a4", ...picks.look });

const book = { looking: false, year: null, favorites: false, compare: true, occasions: [], totals: new Map() };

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
      out.push({ v: `life-${n}`, l: yearName(n), from: n ? from : "", to: addDays(addYears(birth, n + 1), -1), life: n });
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
    [book.occasions] = await Promise.all([api("/api/years").catch(() => []), fetchMoments(), loadPicks()]); // without a connection: no comparison
    book.totals.clear();
  } catch (err) {
    return failed(err);
  }
  const years = bookYears();
  if (!years.length) return toast(t("Nothing recorded in this year yet."));
  // the newest year that has something in it
  if (!years.some((y) => y.v === book.year)) book.year = ([...years].reverse().find((y) => y.life != null && bookMoments(y).length) || years[0]).v;
  await bookTotals();
  renderBook();
  $("print-sheet").classList.add("of-book");
  $("print-sheet").classList.remove("hidden");
  document.body.classList.add("modal-open", "sheet-open");
  $("print-sheet").scrollTop = 0;
  $("book-print").focus({ preventScroll: true });
}

// What was recorded in the year of the book, added up (see totals.js).
async function bookTotals() {
  const y = bookYears().find((x) => x.v === book.year);
  if (!book.totals.has(y.v)) book.totals.set(y.v, await api(`/api/totals?start=${y.from || birthIso()}&end=${y.to}`).catch(() => []));
}

// A moment that is nothing but a video stays out.
const bookHasWords = (m) => !!(m.story || momentTitle(m) || !m.media.some((f) => f.kind === "video"));

// `all`: also what was left out by hand
const bookMoments = (y, all = false) =>
  mc.moments
    .filter((m) => (all ? allPhotos(m).length || bookHasWords(m) : isPicked(m) && (m.story || (allPhotos(m).length ? bookPhotos(m).length : bookHasWords(m)))))
    .filter((m) => m.kind !== "health" && m.date_precision !== "unknown" && m.date >= y.from && m.date <= y.to && (!book.favorites || m.favorite))
    .sort((a, b) => ((a.date + (a.time || "")) < (b.date + (b.time || "")) ? -1 : 1));
const bookPhotos = (m) => inBookOrder(allPhotos(m).filter((f) => !picks.hidden.has(f.uid)), picks.photos);

const bookImgHtml = (f, large) => `<img src="${large ? f.view_url : f.thumb_url}" alt="" loading="lazy" decoding="async">`;

// Photos on a surface of `high` hundredths of the page's width. Should a page
// get tight, it becomes lower and the photos in it smaller, never cut.
// `words`: with the captions written for them.
function bookFitHtml(files, shape, high, words = true) {
  return `<div class="bk-fit" style="--h:${high.toFixed(2)};--r:${shape.ratio.toFixed(4)}"><div>${files
    .map((f, i) => `<span class="bk-photo" style="${collageSpot(shape.places[i])}">${bookImgHtml(f, files.length < 3 || shape.places[i].w > 55)}${words && picks.captions[f.uid] ? `<em>${esc(picks.captions[f.uid])}</em>` : ""}</span>`)
    .join("")}</div></div>`;
}

// ---------- rows ----------
// {html, size, text}: `size` is the space it needs (1 = HALF hundredths of the
// width, half a page of A4). A row with photos can be higher than that, by
// `grow`; its html is made when the page is full and the height is known.

const HALF = 62;
const PAGE_WIDE = 85; // between the margins
const pageInside = () => {
  const { w, h } = BOOK_FORMATS[bookLook().format];
  return (h / w) * 100 - 17;
};
const pageHolds = () => pageInside() / HALF;
const HEADING = 0.2;
const BETWEEN = 0.055; // the space between two rows

// A row that is made of photos (as wide as `ratio` times its height) and of
// words below them, `lines` of them.
function photoRow(ratio, lines, html, { wide = PAGE_WIDE, most = 78, least = 0.7 } = {}) {
  const words = lines * LINE + (lines ? 0.03 : 0);
  const room = (pageHolds() - HEADING - BETWEEN - words) * HALF;
  const high = Math.min(wide / ratio, most, Math.max(20, room));
  const low = Math.min(high, Math.max(high * least, Math.min(high, 30)));
  return { html, high, low, size: low / HALF + words + BETWEEN, grow: (high - low) / HALF };
}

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

function textRows(m) {
  const title = momentTitle(m);
  if (m.kind === "quote") {
    const said = m.story || title;
    const square = bookLook().format === "square";
    return bookParts(said, square ? 560 : 900).map((part) => ({
      html: `<div class="bk-row bk-quote"><blockquote>${esc(part)}</blockquote>${bookWords(m)}</div>`,
      size: 0.27 + linesIn(part, 52) * 0.072 + (m.story && title ? 0.06 : 0),
      text: true,
      short: said.length < 90,
    }));
  }
  const letter = m.kind === "letter";
  const most = (letter ? 1500 : 1700) * (bookLook().format === "square" ? 0.62 : 1);
  return bookParts(m.story || " ", most).concat(m.story ? [] : [""]).slice(0, m.story ? undefined : 1).map((part, i, all) => ({
    html: `<div class="bk-row bk-note ${letter ? "bk-letter" : ""}">${i ? `<p class="bk-story">${esc(part)}</p>` : bookWords(m, part)}</div>`,
    size: (letter ? 0.24 : 0.14) + (i ? 0 : 0.1) + linesIn(part, letter ? 72 : COLUMN) * (letter ? 0.05 : LINE),
    text: true,
    short: all.length === 1 && !letter && part.length < 130,
  }));
}

// A photo with a page of its own, the words below it. `taken`: what a heading
// above it needs.
function wholeRow(f, m) {
  const caption = picks.captions[f.uid];
  const words = (caption ? linesIn(caption, 54) * 4.1 + 2 : 0) + (m ? wordLines(m, COLUMN) * LINE * HALF + 3 : 0);
  return {
    whole: true,
    html: (taken = 0) => {
      const ratio = photoRatio(f);
      const high = Math.min(90 / ratio, pageInside() + 7 - words - taken);
      return `${bookFitHtml([f], collage([f]), high, false)}${caption || m ? `<div class="bk-under">${caption ? `<p class="bk-caption">${esc(caption)}</p>` : ""}${m ? bookWords(m) : ""}</div>` : ""}`;
    },
  };
}

// The caption of a single photo is printed below it; over several ones it
// lies on the photo it belongs to.
const captionLine = (f) => (picks.captions[f.uid] ? `<p class="bk-caption small">${esc(picks.captions[f.uid])}</p>` : "");
const captionLines = (f, letters) => (picks.captions[f.uid] ? linesIn(picks.captions[f.uid], letters) * 1.1 : 0);

function bookRows(items) {
  const rows = [];
  const isWhole = (f) => picks.whole.includes(f.uid);
  const photosOf = new Map(items.map((m) => [m, bookPhotos(m).filter((f) => !isWhole(f))]));
  const wholeOf = new Map(items.map((m) => [m, bookPhotos(m).filter(isWhole)]));
  const short = (m) => (m.story || "").length <= 150 && momentTitle(m).length <= 60;
  const under = (m, story) => (story || "").length <= 150 ? "bk-short" : "";
  const collageRow = (files, words = "", lines = 0, kind = "") => {
    const shape = collage(files);
    const one = files.length === 1 ? files[0] : null;
    return photoRow(shape.ratio, lines + (one ? captionLines(one, COLUMN) : 0), (high) => `<div class="bk-row ${kind}">${bookFitHtml(files, shape, high, !one)}${one ? captionLine(one) : ""}${words}</div>`);
  };
  let turned = false;
  let sincePage = 9; // a photo with a whole page is special only now and then
  for (let i = 0; i < items.length; i++) {
    const m = items[i];
    const photos = photosOf.get(m);
    sincePage++;
    const whole = wholeOf.get(m);
    if (whole.length) {
      // the words go onto the last one when there is nothing else they belong to
      const alone = !photos.length && short(m) && !["quote", "letter"].includes(m.kind);
      for (const f of whole) rows.push(wholeRow(f, alone && f === whole.at(-1) ? m : null));
      sincePage = 0;
      if (alone || (!photos.length && !m.story)) continue;
    }
    if (!photos.length || m.kind === "quote" || m.kind === "letter") {
      for (const part of collageChunks(photos)) rows.push(collageRow(part));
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
    const ratio = photoRatio(f);
    const other = next && photosOf.get(next).length === 1 ? photosOf.get(next)[0] : null;
    const both = other ? ratio + photoRatio(other) : 0;
    if (photos.length === 1 && m.favorite && ratio <= 1 && short(m) && sincePage > 5) {
      rows.push(wholeRow(f, m));
      sincePage = 0;
    } else if (photos.length === 1 && short(m) && other && both < 3.6 && Math.min(ratio, photoRatio(other)) / both > 0.3 && short(next) && !wholeOf.get(next).length && !["quote", "letter"].includes(next.kind) && !(next.favorite && sincePage > 4)) {
      // two photos of the same height
      const pair = [[m, f], [next, other]];
      const lines = Math.max(...pair.map(([x, p]) => wordLines(x, 62 * (photoRatio(p) / both)) + captionLines(p, 62 * (photoRatio(p) / both))));
      rows.push(photoRow(both, lines, (high) => `<div class="bk-row bk-pair">${pair.map(([x, p]) => `<div class="bk-cell" style="--w:${Math.max(24, high * photoRatio(p)).toFixed(2)};--r:${photoRatio(p).toFixed(3)}">${bookFitHtml([p], collage([p]), high, false)}${captionLine(p)}${bookWords(x)}</div>`).join("")}</div>`, { wide: PAGE_WIDE - 2.5, most: 66, least: 0.75 }));
      i++;
    } else if (photos.length === 1 && ratio < 0.95) {
      // words beside a tall photo
      const row = photoRow(ratio, captionLines(f, 40), (high) => `<div class="bk-row bk-side ${(turned = !turned) ? "turned" : ""}"><div class="bk-cell" style="--w:${(high * ratio).toFixed(2)};--r:${ratio.toFixed(3)}">${bookFitHtml([f], collage([f]), high, false)}${captionLine(f)}</div>${bookWords(m, story)}</div>`, { wide: 46, most: 76 });
      const words = 0.14 + wordLines(m, 40, story) * LINE;
      rows.push({ ...row, grow: Math.max(0, row.grow - Math.max(0, words - row.size)), size: Math.max(row.size, words) });
    } else {
      collageChunks(photos).forEach((part, n) => rows.push(collageRow(part, n ? "" : bookWords(m, story), n ? 0 : wordLines(m, COLUMN, story), n ? "" : under(m, story))));
    }
    if (long) rows.push(...textRows({ ...m, title: "", catalog_key: null }));
  }
  return rows;
}

// ---------- pages ----------

function bookPages(chapters) {
  const pages = [];
  let page = null;
  const start = (running) => pages.push((page = { rows: [], left: pageHolds(), running }));
  for (const { title, rows, apart } of chapters) {
    if (!rows.length) continue;
    const first = rows.find((r) => !r.whole);
    if (!first) { // nothing to put a heading above: it goes above the first photo
      rows.forEach((r, i) => pages.push({ whole: (i ? "" : `<h2>${esc(title)}</h2>`) + r.html(i ? 0 : 10), running: title }));
      continue;
    }
    const head = { html: `<h2>${esc(title)}</h2>`, head: true };
    // a heading never stands alone at the foot of a page
    if (!page || apart || page.left < HEADING + first.size) start(title);
    page.rows.push(head);
    page.left -= HEADING;
    for (const r of rows) {
      if (r.whole) {
        // on the page after this one, which goes on filling up meanwhile
        pages.push({ whole: r.html(), running: title });
        continue;
      }
      if (page.left < r.size - (r.text ? 0.04 : 0) && !page.rows.at(-1).head) start(title);
      page.rows.push(r);
      page.left -= r.size;
      if (!r.text) page.photos = true;
    }
    page.running = title;
  }
  // what a page has left goes to its photos
  for (const p of pages) {
    if (!p.rows) continue;
    const wish = p.rows.reduce((n, r) => n + (r.grow || 0), 0);
    const share = wish ? Math.max(0, Math.min(1, (p.left - 0.03) / wish)) : 0;
    p.rows = p.rows.map((r) => (typeof r.html === "string" ? r.html : r.html(r.low + (r.high - r.low) * share)));
  }
  return pages;
}

// The sums that say something at a glance; the other kinds follow as small tiles.
const BOOK_BIG = [
  ["feeding", "total_amount_ml", "of milk"],
  ["diaper", "", "diapers"],
  ["sleep", "duration_minutes", "asleep"],
  ["feeding", "", "feeds"],
  ["feeding", "meals", "meals"],
  ["pumping", "total_amount_ml", "of milk pumped"],
  ["bath", "", "baths"],
  ["water", "amount_ml", "of water"],
];

function bookFactsRows(y) {
  const all = new Map((book.totals.get(y.v) || []).map((x) => [x.key, x]));
  const big = BOOK_BIG.map(([key, name, label]) => {
    const x = all.get(key);
    const v = name ? x?.sums[name] : x?.count;
    const field = state.knownTypes.find((ct) => ct.key === key)?.fields.find((f) => f.name === name);
    return v && { key, text: name ? fmtTotal(field, v) : fmtCount(v), label: t(label), more: name === "duration_minutes" && v > 2880 ? fill("{n} whole days", { n: fmtCount(v / 1440) }) : "" };
  }).filter(Boolean).slice(0, 6);
  const shown = new Set(big.map((x) => x.key));
  const rows = [];
  if (big.length) rows.push({ html: `<div class="bk-row bk-big">${big.map((x) => `<div><b>${esc(x.text)}</b><span>${esc(x.label)}</span>${x.more ? `<small>${esc(x.more)}</small>` : ""}</div>`).join("")}</div>`, size: Math.ceil(big.length / 2) * 0.25 + 0.06, text: true });
  const small = [];
  if (y.life != null) { // the totals exist per month of age only
    const sum = { counts: {}, sums: {}, last: {} };
    for (const c of mc.story.chapters.slice(y.life * 12, y.life * 12 + 12)) {
      for (const part of ["counts", "sums"]) for (const [k, v] of Object.entries(c.tracking?.[part] || {})) sum[part][k] = (sum[part][k] || 0) + v;
      Object.assign(sum.last, c.tracking?.last || {});
    }
    for (const { ct, text } of trackingParts(sum)) {
      if (shown.has(ct.key)) continue;
      const [main, more] = text.split(" · ");
      small.push(`<div><span>${esc(ct.icon)}</span><b>${esc(main)}</b><small>${esc(t(ct.label))}${more ? `<br>${esc(more)}` : ""}</small></div>`);
    }
  } else for (const ct of state.knownTypes) if (all.has(ct.key) && !shown.has(ct.key)) small.push(`<div><span>${esc(ct.icon)}</span><b>×${fmtCount(all.get(ct.key).count)}</b><small>${esc(t(ct.label))}</small></div>`);
  if (small.length) rows.push({ html: `<div class="bk-row bk-numbers">${small.join("")}</div>`, size: Math.ceil(small.length / 4) * 0.34, text: true });
  return rows.length ? [{ title: t("The year in numbers"), rows }] : [];
}

function bookNewRows(milestones) {
  const rows = [];
  const most = bookLook().format === "square" ? 14 : 22;
  for (let i = 0; i < milestones.length; i += most) {
    const part = milestones.slice(i, i + most);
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
  const photo = moments.filter((m) => m.date === birth && m.date_precision === "day").flatMap(bookPhotos)[0];
  const number = (v, digits) => v.toLocaleString(locale(), { maximumFractionDigits: digits });
  const uk = state.lang === "uk";
  const facts = [
    at && [at, t("Hour of birth")],
    g && [`${number(g / 1000, 2)} ${uk ? "кг" : "kg"}`, t("weight")],
    cm && [`${number(cm, 1)} ${uk ? "см" : "cm"}`, t("length")],
  ].filter(Boolean);
  return [{
    birth: `${photo ? bookFitHtml([photo], collage([photo]), Math.min(PAGE_WIDE / photoRatio(photo), pageInside() - 42), false) : `<div class="bk-sun" aria-hidden="true"></div>`}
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
          const moments = z.moments.map(momentById).filter((m) => m && isPicked(m) && (x.idea || !series.has(m.occasion)) && (!book.favorites || m.favorite) && bookPhotos(m).length);
          const best = x.idea ? moments[0] : [...moments].sort((a, b) => b.favorite - a.favorite)[0];
          return best && { ...z, photo: bookPhotos(best)[0] };
        })
        .filter(Boolean);
      return { ...x, years };
    })
    .filter((x) => x.years.length > 1 && x.years.at(-1).date >= from);
}

function bookComparedRows(list) {
  const age = (z) => (birthIso() && z.date > birthIso() ? ageText(birthIso(), z.date) : "");
  const rows = list.flatMap((x) =>
    collageChunks(x.years).map((years, n) => {
      const all = years.reduce((sum, z) => sum + photoRatio(z.photo), 0);
      return photoRow(all, 2.4 + (n ? 0 : 2), (high) => `<div class="bk-row bk-years">${n ? "" : `<h3>${esc(x.icon)} ${esc(inLang(x))}</h3>${x.idea ? `<p class="bk-meta">${esc(x.idea)}</p>` : ""}`}
        <div>${years.map((z) => `<figure style="--w:${(high * photoRatio(z.photo)).toFixed(2)};--r:${photoRatio(z.photo).toFixed(3)}">${bookFitHtml([z.photo], collage([z.photo]), high, false)}<figcaption>${z.year}<small>${esc(age(z))}</small></figcaption></figure>`).join("")}</div></div>`, { wide: PAGE_WIDE - 1.5 * (years.length - 1), most: 60 });
    })
  );
  return rows.length ? [{ title: t("Year by year"), rows, apart: true }] : [];
}

function bookPageHtml(p, n) {
  const kind = p.whole ? "bk-whole" : p.birth ? "bk-birth" : p.dedication ? "bk-dedication" : "";
  const inner = p.whole || p.birth || p.dedication || p.rows.join("");
  return `<section class="bk-page ${kind} ${p.photos || p.whole || p.birth || p.dedication ? "" : "bk-words-only"}"><div class="bk-in">${inner}</div><footer><span>${esc(p.running)}</span><span>${n}</span></footer></section>`;
}

// By month of age, or by month of a calendar year.
function bookChapters(y, moments) {
  const birth = birthIso();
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
  for (const c of ordered) c.items = inBookOrder(c.items, picks.moments);
  return ordered;
}

function renderBook() {
  const years = bookYears();
  const y = years.find((x) => x.v === book.year);
  const moments = bookMoments(y);
  const birth = birthIso();
  const name = mc.story.name || "";
  // cover candidates: favorites first
  const covers = [...moments].sort((a, b) => b.favorite - a.favorite).flatMap(bookPhotos);
  const at = Math.max(0, covers.findIndex((f) => f.uid === picks.covers[y.v]));
  const cover = covers[at] || null;
  const ordered = bookChapters(y, moments);
  const compared = bookCompared(y);
  const milestones = moments.filter((m) => m.kind === "milestone");
  const range = `${hDay(y.from || birth)} – ${hDay(y.to < todayIso() ? y.to : todayIso())}`;
  const words = (picks.dedications[y.v] || "").trim();
  const look = bookLook();
  const format = BOOK_FORMATS[look.format];
  const pages = [
    ...(words ? [{ dedication: `<p class="${linesIn(words, 42) > 16 ? "long" : ""}">${esc(words)}</p>`, running: "" }] : []),
    ...bookBirthPage(y, moments),
    ...bookPages([...bookFactsRows(y), ...bookNewRows(milestones)]),
    ...bookPages([...ordered.map((c) => ({ title: c.title, rows: bookRows(c.items) })), ...(book.compare ? bookComparedRows(compared) : [])]),
  ];
  const box = $("print-sheet");
  box.setAttribute("aria-label", t("Photo book"));
  box.innerHTML = `<div class="sheet-bar book-bar">
      <strong>${t("Photo book")}</strong>
      <select id="book-year" aria-label="${t("Book of")}">${years.map((x) => `<option value="${x.v}" ${x.v === book.year ? "selected" : ""}>${esc(x.l)}</option>`).join("")}</select>
      ${canEdit() && bookMoments(y, true).length ? `<button type="button" class="btn secondary" id="book-choose">${t("Arrange the book")}</button>` : ""}
      <button type="button" class="btn secondary" id="book-look" aria-expanded="${book.looking}">🎨 ${t("Look")}</button>
      <button type="button" class="btn" id="book-print">${t("Print or save as PDF")}</button>
      <button type="button" class="icon-btn sheet-quit" aria-label="${t("Close the book")}" title="${t("Close the book")}">${icon("close")}</button>
      <small>${fill("{n} pages", { n: pages.length + 1 })} · ${t('In the print window choose "Save as PDF". Videos and health notes are left out.')}</small>
      ${book.looking ? `${bookLookHtml(look)}<div class="book-look">
      <label class="switch-label"><input type="checkbox" id="book-fav" ${book.favorites ? "checked" : ""}> ♥ ${t("Only favorites")}</label>
      ${compared.length ? `<label class="switch-label"><input type="checkbox" id="book-compare" ${book.compare ? "checked" : ""}> ${t("Year by year pages")}</label>` : ""}
      ${covers.length > 1 ? `<button type="button" class="btn secondary" id="book-cover">${t("Other cover photo")}</button>` : ""}
      </div>` : ""}</div>
    <style>@page { size: ${format.w}mm ${format.h}mm; margin: 0; }</style>
    <article class="book paper-${look.paper} font-${look.font}" style="--pw:${format.w};--ph:${format.h}">
      <header class="bk-page bk-cover ${cover ? "" : "plain"}">${cover ? bookFitHtml([cover], collage([cover]), Math.min(80 / photoRatio(cover), pageInside() + 17 - 52), false) : ""}<div><p>${esc(y.l)}</p><h1>${esc(name || t("Our story"))}</h1><small>${esc(range)}</small></div></header>
      ${pages.map((p, i) => bookPageHtml(p, i + 2)).join("")}
      ${moments.length ? "" : `<p class="bk-empty">${t("Nothing recorded in this year yet.")}</p>`}
    </article>`;
  const again = (id, change) => async (e) => {
    change(e);
    await bookTotals();
    if (!$("print-sheet").classList.contains("of-book")) return; // closed meanwhile
    renderBook();
    $(id)?.focus({ preventScroll: true });
  };
  $("book-year").onchange = again("book-year", (e) => (book.year = e.target.value));
  if ($("book-fav")) $("book-fav").onchange = again("book-fav", (e) => (book.favorites = e.target.checked));
  if ($("book-compare")) $("book-compare").onchange = again("book-compare", (e) => (book.compare = e.target.checked));
  if ($("book-cover")) $("book-cover").onclick = again("book-cover", () => {
    picks.covers[y.v] = covers[(at + 1) % covers.length].uid;
    if (canEdit()) savePicks();
  });
  $("book-look").onclick = again("book-look", () => (book.looking = !book.looking));
  box.querySelectorAll("[data-look]").forEach((b) => (b.onclick = () => {
    const [what, value] = b.dataset.look.split(":");
    picks.look = { ...look, [what]: value };
    if (canEdit()) savePicks();
    renderBook();
    box.querySelector(`[data-look="${b.dataset.look}"]`)?.focus({ preventScroll: true });
  }));
  if ($("book-choose")) $("book-choose").onclick = openPicker;
  box.querySelector(".sheet-quit").onclick = closeSummary;
  $("book-print").onclick = printBook;
}

function bookLookHtml(look) {
  const group = (what, label, all) => `<div role="group" aria-label="${t(label)}"><span>${t(label)}</span>${Object.entries(all).map(([key, x]) => `<button type="button" class="look-${what} ${what}-${key}" data-look="${what}:${key}" aria-pressed="${look[what] === key}" ${what === "paper" ? `title="${t(x)}" aria-label="${t(x)}"` : ""}>${what === "paper" ? "" : t(x.name || x)}</button>`).join("")}</div>`;
  return `<div class="book-look">${group("paper", "Paper", BOOK_PAPERS)}${group("font", "Font", BOOK_FONTS)}${group("format", "Format", BOOK_FORMATS)}</div>`;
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
      img.decoding = "sync"; // on paper there is no second look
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
