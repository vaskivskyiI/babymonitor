// The electronic book: the whole story to scroll through, a volume per year,
// with everything that cannot be printed: videos play as they come into view.
// Photos keep their shape here too (collage.js).
//
// Runs in the app and on the page behind a private link (shared.js), so it
// only uses basics.js, collage.js and what `ebook.load` and `ebook.file` give.

Object.assign(I18N.uk, {
  "Electronic book": "Електронна книга",
  "{name}'s story": "Історія: {name}",
  "Our story": "Наша історія",
  "Close the book": "Закрити книгу",
  "Begin": "Почати",
  "Slideshow": "Слайд-шоу",
  "Chapter": "Розділ",
  "Cover": "Обкладинка",
  "All years": "Усі роки",
  "Newborn": "Новонароджений",
  "Before birth": "До народження",
  "Without a date": "Без дати",
  "Sometime that year": "Колись того року",
  "date unknown": "дата невідома",
  "It all began": "Так усе почалося",
  "weight": "вага",
  "length": "зріст",
  "of milk": "молока",
  "feeds": "годувань",
  "asleep": "сну",
  "diapers": "підгузків",
  "baths": "купань",
  "Month": "Місяць",
  "The month in our words": "Місяць нашими словами",
  "The year in our words": "Рік нашими словами",
  "The story goes on": "Далі буде",
  "Next": "Далі",
  "Previous": "Назад",
  "Close": "Закрити",
  "Photo": "Фото",
  "Video": "Відео",
  "Download original": "Завантажити оригінал",
  "Play": "Відтворити",
  "Pause": "Пауза",
  "Play with sound": "Відтворити зі звуком",
  "To the top": "На початок",
  "Nothing recorded yet.": "Поки що нічого не записано.",
  "This video can't be played here. Download it to watch it.": "Це відео тут не відтворюється. Завантажте його, щоб переглянути.",
});

const ebook = {
  load: (part) => api(`/api/ebook${part ? `?part=${part}` : ""}`),
  file: (f, which = "") => `/api/media/${f.uid}${which && `/${which}`}`,
  failed: (err) => failed(err),
  guest: false,
  data: null,
  shown: [], // {file, moment} in the order of the page, for the viewer
  at: 0,
  show: 0, // the slideshow's timer
  playing: false,
  from: null,
  seen: null, // IntersectionObservers
  light: null,
};

const EBOOK_TINTS = ["#e9d8bf", "#cfdcc9", "#c9d6e4", "#e8cdc6", "#d8cfe4", "#e6dcae"];
const AUTOPLAY_UP_TO = 120 * 1024 * 1024; // bigger videos wait for a tap

const calm = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
const ebThumb = (f) => ebook.file(f, "thumb");
const ebView = (f) => (f.view ? ebook.file(f, "view") : ebook.file(f));
const ebTitle = (m) => m.title || inLang(m) || "";

async function openEbook(part) {
  ebook.from = document.activeElement;
  if (!(await turnTo(part))) return;
  $("ebook").classList.remove("hidden");
  document.body.classList.add("modal-open");
  $("ebook").querySelector(".eb-go")?.focus({ preventScroll: true });
}

async function turnTo(part) {
  try {
    ebook.data = await ebook.load(part);
  } catch (err) {
    ebook.failed(err);
    return false;
  }
  drawEbook();
  $("ebook").scrollTop = 0;
  return true;
}

function closeEbook() {
  stopEbook();
  $("ebook").classList.add("hidden");
  $("ebook").innerHTML = "";
  document.body.classList.remove("modal-open");
  ebook.from?.focus?.();
}

function stopEbook() {
  ebook.seen?.disconnect();
  ebook.light?.disconnect();
}

// ---------- what it is made of ----------

function partName(part) {
  if (part.startsWith("life-")) return yearName(Number(part.slice(5)));
  if (part.length === 4) return fill("Year {y}", { y: part });
  const name = parseDay(`${part}-01`).toLocaleDateString(locale(), { month: "long", year: "numeric" });
  return name[0].toUpperCase() + name.slice(1);
}

function ebDays(from, to) {
  const f = parseDay(from);
  const z = parseDay(to);
  const day = (d, year) => d.toLocaleDateString(locale(), { day: "numeric", month: "long", ...(year ? { year: "numeric" } : {}) });
  return from === to ? day(f, true) : `${day(f, f.getFullYear() !== z.getFullYear())} – ${day(z, true)}`;
}

// Months of age, or of the calendar when the book is a calendar year.
function ebChapters({ birth, moments, words, part }) {
  const chapters = new Map();
  const into = (x, date, precision) => {
    let key;
    let title;
    if (precision === "unknown") [key, title] = ["zz", t("Without a date")];
    else if (precision === "year") [key, title] = ["z", t("Sometime that year")];
    else if (part.startsWith("life-")) {
      const n = ageParts(birth, date).months;
      [key, title] = n < 0 ? ["-", t("Before birth")] : [String(n).padStart(4, "0"), n ? monthsText(n) : t("Newborn")];
    } else {
      key = date.slice(0, 7);
      title = parseDay(date).toLocaleDateString(locale(), { month: "long" });
    }
    if (!chapters.has(key)) chapters.set(key, { title: title[0].toUpperCase() + title.slice(1), items: [], from: date, to: date, dated: !key.startsWith("z") });
    const c = chapters.get(key);
    c.items.push(x);
    if (date < c.from) c.from = date;
    if (date > c.to) c.to = date;
  };
  const all = [...moments.map((m) => [m.date, 0, m]), ...words.filter((w) => !w.of.startsWith("life-")).map((w) => [w.date, 1, w])];
  all.sort((a, b) => (a[0] < b[0] ? -1 : a[0] > b[0] ? 1 : a[1] - b[1])); // what was written about a month comes after it
  for (const [date, , x] of all) into(x, date, x.date_precision || "day");
  return [...chapters].sort((a, b) => (a[0] < b[0] ? -1 : 1)).map(([, c]) => c);
}

const wide = () => innerWidth > 760;
const roomFor = () => Math.min(innerWidth - 32, 1080);

// One photo or video in its place; a tap opens it.
function ebMedia(f, m, spot, width) {
  const i = ebook.shown.push({ file: f, moment: m }) - 1;
  const r = photoRatio(f);
  const w = (long) => Math.round(r >= 1 ? long : long * r);
  const video = f.kind === "video";
  const still = f.thumb
    ? `<img src="${ebThumb(f)}" ${f.view && !video ? `srcset="${ebThumb(f)} ${w(640)}w, ${ebView(f)} ${w(2048)}w" sizes="${Math.ceil(width)}px"` : ""} alt="${esc(f.caption || ebTitle(m))}" loading="lazy" decoding="async">`
    : "";
  return `<button type="button" class="eb-media ${video ? "is-video" : ""} ${still ? "" : "no-still"}" data-eb="${i}" style="${spot}" ${still && !video ? "" : `aria-label="${t(video ? "Play with sound" : "Photo")}"`}>${still}${video ? `<i class="eb-play" aria-hidden="true">▶</i>` : ""}${f.caption ? `<em>${esc(f.caption)}</em>` : ""}</button>`;
}

// Together as large as the window allows, without a need to scroll for one picture.
function ebGallery(files, m, room = roomFor(), most = 0.86) {
  return collageChunks(files)
    .map((part) => {
      const shape = collage(part, wide() ? 1.5 : 0.85);
      const width = Math.min(room, innerHeight * most * shape.ratio);
      return `<div class="eb-gallery" style="width:${width.toFixed(0)}px;aspect-ratio:${shape.ratio.toFixed(4)}">${part.map((f, i) => ebMedia(f, m, collageSpot(shape.places[i]), (shape.places[i].w / 100) * width)).join("")}</div>`;
    })
    .join("");
}

const ebMeta = (m) => `<p class="eb-meta">${esc([dateText(m), ageText(ebook.data.birth, m.date, m.date_precision), m.place].filter(Boolean).join(" · "))}</p>`;

function ebWords(m) {
  const title = ebTitle(m);
  return `<div class="eb-words">${m.kind === "milestone" ? `<span class="eb-star">${esc(m.icon) || "★"}</span>` : ""}${title ? `<h3>${esc(title)}</h3>` : ""}${m.story ? `<p class="eb-story">${esc(m.story)}</p>` : ""}${ebMeta(m)}${ebFiles(m)}</div>`;
}

const ebFiles = (m) => m.files.filter((f) => f.kind === "document").map((f) => `<a class="eb-doc" href="${ebook.file(f)}" target="_blank" rel="noopener">📄 ${esc(f.name || "PDF")}</a>`).join("");

const isSmall = (m, pictures) => pictures.length === 1 && (m.story || "").length < 180 && !["quote", "letter"].includes(m.kind);

function ebItems(items) {
  const out = [];
  let turned = false;
  const pictures = (m) => (m.files || []).filter((f) => f.kind !== "document");
  for (let i = 0; i < items.length; i++) {
    const m = items[i];
    if (m.words) {
      out.push(`<article class="eb-item eb-note eb-rise"><small>${esc(partName(m.of))}</small><h3>${t("The month in our words")}</h3><p class="eb-story">${esc(m.words)}</p></article>`);
      continue;
    }
    const mine = pictures(m);
    if (m.kind === "quote") {
      const said = m.story || ebTitle(m);
      out.push(`<article class="eb-item eb-quote eb-rise">${mine.length ? ebGallery(mine, m) : ""}<blockquote>${esc(said)}</blockquote>${m.story && ebTitle(m) ? `<h3>${esc(ebTitle(m))}</h3>` : ""}${ebMeta(m)}${ebFiles(m)}</article>`);
      continue;
    }
    if (m.kind === "letter") {
      out.push(`<article class="eb-item eb-rise">${mine.length ? ebGallery(mine, m) : ""}<div class="eb-letter">${ebWords(m)}</div></article>`);
      continue;
    }
    if (!mine.length) {
      out.push(`<article class="eb-item eb-only eb-rise">${ebWords(m)}</article>`);
      continue;
    }
    const next = items[i + 1];
    const one = mine.length === 1 ? mine[0] : null;
    const other = next && !next.words && isSmall(next, pictures(next)) ? pictures(next)[0] : null;
    if (wide() && one && other && isSmall(m, mine) && !m.favorite && !next.favorite && photoRatio(one) + photoRatio(other) < 3.3) {
      // two of the same height beside each other
      const both = photoRatio(one) + photoRatio(other);
      const high = Math.min((roomFor() - 40) / both, innerHeight * 0.66);
      out.push(`<div class="eb-item eb-pair">${[[m, one], [next, other]].map(([x, f]) => `<article class="eb-rise" style="width:${Math.max(200, high * photoRatio(f)).toFixed(0)}px">${ebGallery([f], x, high * photoRatio(f), 9)}${ebWords(x)}</article>`).join("")}</div>`);
      i++;
    } else if (wide() && one && photoRatio(one) < 1.05) {
      turned = !turned;
      out.push(`<article class="eb-item eb-beside eb-rise ${turned ? "turned" : ""}">${ebGallery([one], m, roomFor() * 0.58, 0.84)}${ebWords(m)}</article>`);
    } else out.push(`<article class="eb-item eb-rise">${ebGallery(mine, m)}${ebTitle(m) || m.story || one ? ebWords(m) : `<div class="eb-words">${ebMeta(m)}</div>`}</article>`);
  }
  return out.join("");
}

function ebNumbers(n) {
  const uk = state.lang === "uk";
  const count = (v, digits = 0) => v.toLocaleString(locale(), { maximumFractionDigits: digits });
  const all = [
    n.milk && [`${count(n.milk / 1000)} ${uk ? "л" : "l"}`, "of milk"],
    n.diapers && [count(n.diapers), "diapers"],
    n.sleep && [`${count(n.sleep / 60)} ${uk ? "год" : "h"}`, "asleep"],
    n.feeds && [count(n.feeds), "feeds"],
    n.baths && [count(n.baths), "baths"],
  ].filter(Boolean);
  return all.length ? `<section class="eb-numbers eb-rise">${all.map(([v, l]) => `<div><b>${v}</b><span>${t(l)}</span></div>`).join("")}</section>` : "";
}

function ebBorn(born, name) {
  const uk = state.lang === "uk";
  const number = (v, digits) => v.toLocaleString(locale(), { maximumFractionDigits: digits });
  const facts = [
    born.weight_g && [`${number(born.weight_g / 1000, 2)} ${uk ? "кг" : "kg"}`, t("weight")],
    born.length_cm && [`${number(born.length_cm, 1)} ${uk ? "см" : "cm"}`, t("length")],
  ].filter(Boolean);
  return `<section class="eb-born eb-rise"><small>${t("It all began")}</small><h2>${esc(parseDay(born.date).toLocaleDateString(locale(), { day: "numeric", month: "long", year: "numeric" }))}</h2>${born.time ? `<p class="eb-hour">${esc(born.time)}</p>` : ""}
    ${facts.length ? `<dl>${facts.map(([v, l]) => `<div><dd>${v}</dd><dt>${l}</dt></div>`).join("")}</dl>` : ""}</section>`;
}

function drawEbook() {
  stopEbook();
  const d = ebook.data;
  const box = $("ebook");
  ebook.shown = [];
  const title = d.name ? fill("{name}'s story", { name: d.name }) : t("Our story");
  const chapters = d.part ? ebChapters(d) : [];
  const single = chapters.length < 2;
  const at = d.volumes.findIndex((v) => v.part === d.part);
  const next = d.volumes[at + 1];
  const yearWords = d.words.find((w) => w.of.startsWith("life-"));
  const cover = d.cover;
  const body = chapters
    .map((c, i) => `<section class="eb-chapter" id="eb-c${i}" data-chapter="${i}" style="--tint:${EBOOK_TINTS[i % EBOOK_TINTS.length]}">${single ? "" : `<header class="eb-rise"><h2>${esc(c.title)}</h2>${c.dated ? `<p>${esc(ebDays(c.from, c.to))}</p>` : ""}</header>`}${ebItems(c.items)}</section>`)
    .join("");
  box.setAttribute("aria-label", t("Electronic book"));
  box.innerHTML = `<div class="eb-bar"><b>${esc(title)}</b>
      ${single ? "<span></span>" : `<select id="eb-chapter" aria-label="${t("Chapter")}"><option value="">${t("Cover")}</option>${chapters.map((c, i) => `<option value="${i}">${esc(c.title)}</option>`).join("")}</select>`}
      ${ebook.extra?.(d.part) || ""}
      <button type="button" class="eb-icon sheet-quit ${ebook.guest ? "hidden" : ""}" aria-label="${t("Close the book")}" title="${t("Close the book")}">✕</button><i id="eb-progress"></i></div>
    <header class="eb-cover">${cover ? `<div class="eb-haze" style="background-image:url('${ebThumb(cover)}')"></div>` : ""}
      ${cover ? `<img src="${ebView(cover)}" alt="" style="aspect-ratio:${photoRatio(cover).toFixed(4)};--r:${photoRatio(cover).toFixed(4)}">` : ""}
      <div><p>${d.part ? esc(partName(d.part)) : ""}</p><h1>${esc(d.name || t("Our story"))}</h1>
        ${d.part ? `<div class="eb-start"><button type="button" class="eb-go">${t("Begin")} ↓</button>${ebook.shown.length ? `<button type="button" class="eb-go ghost" id="eb-slides">▶ ${t("Slideshow")}</button>` : ""}</div>` : `<small>${t("Nothing recorded yet.")}</small>`}
        ${d.volumes.length > 1 ? `<nav aria-label="${t("All years")}">${d.volumes.map((v) => `<button type="button" data-part="${v.part}" ${v.part === d.part ? 'aria-current="true"' : ""}>${esc(partName(v.part))}</button>`).join("")}</nav>` : ""}</div></header>
    ${d.dedication ? `<section class="eb-dedication eb-rise"><p>${esc(d.dedication)}</p></section>` : ""}
    ${d.born ? ebBorn(d.born, d.name) : ""}
    ${body}
    ${yearWords ? `<section class="eb-chapter"><article class="eb-item eb-note eb-rise"><small>${esc(partName(yearWords.of))}</small><h3>${t("The year in our words")}</h3><p class="eb-story">${esc(yearWords.words)}</p></article></section>` : ""}
    ${ebNumbers(d.numbers)}
    ${d.part ? `<footer class="eb-end eb-rise"><p>${next ? "" : t("The story goes on")}</p>${next ? `<button type="button" class="eb-go" data-part="${next.part}">${esc(partName(next.part))} →</button>` : ""}<button type="button" class="eb-go ghost" id="eb-top">↑ ${t("To the top")}</button></footer>` : ""}`;

  box.querySelector(".sheet-quit").onclick = closeEbook;
  box.querySelector(".eb-start .eb-go")?.addEventListener("click", () => box.scrollTo({ top: box.querySelector(".eb-cover").offsetHeight - 50, behavior: calm() ? "auto" : "smooth" }));
  $("eb-slides")?.addEventListener("click", () => openEbookViewer(0, true));
  $("eb-top")?.addEventListener("click", () => box.scrollTo({ top: 0, behavior: calm() ? "auto" : "smooth" }));
  box.querySelectorAll("[data-part]").forEach((b) => (b.onclick = () => turnTo(b.dataset.part)));
  box.querySelectorAll("[data-eb]").forEach((b) => (b.onclick = () => openEbookViewer(Number(b.dataset.eb))));
  const jump = $("eb-chapter");
  if (jump) jump.onchange = () => (jump.value ? $(`eb-c${jump.value}`).scrollIntoView() : (box.scrollTop = 0));
  ebook.bind?.(box);
  watchEbook(box);
}

// ---------- while scrolling ----------

function watchEbook(box) {
  const quiet = calm();
  if (!quiet) box.classList.add("eb-moves");
  ebook.seen = new IntersectionObserver((list) => list.forEach((x) => {
    if (!x.isIntersecting) return;
    x.target.classList.add("in");
    ebook.seen.unobserve(x.target);
  }), { root: box, rootMargin: "0px 0px -6% 0px" });
  box.querySelectorAll(".eb-rise").forEach((el) => ebook.seen.observe(el));
  const thrifty = quiet || navigator.connection?.saveData;
  ebook.light = new IntersectionObserver((list) => list.forEach((x) => {
    const video = x.target.querySelector("video");
    if (x.isIntersecting && x.intersectionRatio >= 0.55) video || playSilently(x.target);
    else if (video) {
      video.removeAttribute("src"); // stops loading as well
      video.load();
      video.remove();
      x.target.classList.remove("plays");
    }
  }), { root: box, threshold: [0, 0.55] });
  if (!thrifty) box.querySelectorAll(".is-video").forEach((el) => ebook.shown[el.dataset.eb].file.size <= AUTOPLAY_UP_TO && ebook.light.observe(el));
}

function playSilently(el) {
  const { file } = ebook.shown[el.dataset.eb];
  const video = document.createElement("video");
  Object.assign(video, { muted: true, loop: true, playsInline: true, autoplay: true, tabIndex: -1, src: ebook.file(file) });
  video.setAttribute("muted", "");
  video.onplaying = () => el.classList.add("plays");
  video.onerror = () => video.remove(); // the still stays
  el.insertBefore(video, el.querySelector(".eb-play"));
}

function noteScroll() {
  const box = $("ebook");
  const bar = $("eb-progress");
  if (!bar) return;
  bar.style.transform = `scaleX(${box.scrollTop / Math.max(1, box.scrollHeight - box.clientHeight)})`;
  box.classList.toggle("eb-inside", box.scrollTop > box.clientHeight * 0.6);
  const jump = $("eb-chapter");
  if (!jump || document.activeElement === jump) return;
  let now = "";
  for (const c of box.querySelectorAll("[data-chapter]")) {
    if (c.offsetTop > box.scrollTop + box.clientHeight / 3) break;
    now = c.dataset.chapter;
  }
  if (jump.value !== now) jump.value = now;
}

let scrollNoted = false;
$("ebook").addEventListener("scroll", () => {
  if (scrollNoted) return;
  scrollNoted = true;
  requestAnimationFrame(() => {
    scrollNoted = false;
    noteScroll();
  });
}, { passive: true });

// ---------- one photo or video over the whole screen ----------

const SLIDE_MS = 5000;

function openEbookViewer(i, playing = false) {
  ebook.at = i;
  ebook.playing = playing;
  ebook.back = document.activeElement;
  $("ebook").querySelectorAll("video").forEach((v) => v.pause());
  $("ebook-view").classList.remove("hidden");
  drawEbookViewer();
  $("ebook-view").querySelector(".sheet-quit").focus();
}

function closeEbookViewer() {
  clearTimeout(ebook.show);
  $("ebook-view").classList.add("hidden");
  $("ebook-view").innerHTML = "";
  $("ebook").querySelectorAll("video").forEach((v) => v.play().catch(() => {}));
  // the book is open at what was looked at last
  const el = $("ebook").querySelector(`[data-eb="${ebook.at}"]`);
  const r = el?.getBoundingClientRect();
  if (r && (r.bottom < 60 || r.top > innerHeight - 60)) el.scrollIntoView({ block: "center" });
  (el || ebook.back)?.focus?.({ preventScroll: true });
}

function stepEbook(by) {
  const to = ebook.at + by;
  if (to < 0 || to >= ebook.shown.length) return ebook.playing && by > 0 ? ((ebook.playing = false), drawEbookViewer()) : undefined;
  ebook.at = to;
  drawEbookViewer();
}

function drawEbookViewer() {
  clearTimeout(ebook.show);
  const box = $("ebook-view");
  const { file, moment: m } = ebook.shown[ebook.at];
  const video = file.kind === "video";
  const onward = () => ebook.playing && (ebook.show = setTimeout(() => stepEbook(1), video ? 800 : SLIDE_MS));
  box.innerHTML = `<div class="ev-stage">${video ? `<video src="${ebook.file(file)}" ${file.thumb ? `poster="${ebThumb(file)}"` : ""} controls playsinline autoplay></video>` : `<img src="${ebView(file)}" alt="${esc(file.caption || ebTitle(m) || t("Photo"))}">`}</div>
    <button type="button" class="eb-icon sheet-quit" aria-label="${t("Close")}">✕</button>
    <button type="button" class="eb-icon ev-prev" aria-label="${t("Previous")}" ${ebook.at ? "" : "disabled"}>‹</button>
    <button type="button" class="eb-icon ev-next" aria-label="${t("Next")}" ${ebook.at < ebook.shown.length - 1 ? "" : "disabled"}>›</button>
    <div class="ev-foot"><div><strong>${esc(file.caption || ebTitle(m))}</strong><span>${esc([dateText(m), ageText(ebook.data.birth, m.date, m.date_precision)].filter(Boolean).join(" · "))}</span></div>
      <button type="button" class="eb-icon ev-play" aria-pressed="${ebook.playing}" aria-label="${t(ebook.playing ? "Pause" : "Slideshow")}" title="${t(ebook.playing ? "Pause" : "Slideshow")}">${ebook.playing ? "❚❚" : "▶"}</button>
      <a class="eb-icon" href="${ebook.file(file)}?download=true" download aria-label="${t("Download original")}" title="${t("Download original")}">↓</a></div>`;
  box.querySelector(".sheet-quit").onclick = closeEbookViewer;
  box.querySelector(".ev-prev").onclick = () => stepEbook(-1);
  box.querySelector(".ev-next").onclick = () => stepEbook(1);
  box.querySelector(".ev-play").onclick = () => {
    ebook.playing = !ebook.playing;
    drawEbookViewer();
    box.querySelector(".ev-play").focus();
  };
  const shown = box.querySelector("video, img");
  if (video) {
    shown.onended = onward;
    shown.onerror = () => {
      const note = document.createElement("p");
      note.textContent = t("This video can't be played here. Download it to watch it.");
      shown.replaceWith(note);
      onward();
    };
  } else {
    shown.onload = onward;
    shown.onerror = onward;
    const after = ebook.shown[ebook.at + 1]?.file;
    if (after?.kind === "image") new Image().src = ebView(after); // ready when it is its turn
  }
}

(function bindEbookViewer() {
  const box = $("ebook-view");
  let from = null;
  box.addEventListener("click", (e) => e.target.classList.contains("ev-stage") && closeEbookViewer());
  box.addEventListener("touchstart", (e) => (from = e.touches.length === 1 && e.target.tagName !== "VIDEO" ? e.touches[0].clientX : null), { passive: true });
  box.addEventListener("touchend", (e) => {
    const far = from == null ? 0 : e.changedTouches[0].clientX - from;
    if (Math.abs(far) > 50) stepEbook(far < 0 ? 1 : -1);
  });
})();

// before the page below hears of it
window.addEventListener("keydown", (e) => {
  const viewing = !$("ebook-view").classList.contains("hidden");
  if (!viewing && $("ebook").classList.contains("hidden")) return;
  if (document.querySelector(".modal-backdrop:not(.hidden)")) return; // a window over the book goes first
  if (viewing && e.key === "ArrowLeft") stepEbook(-1);
  else if (viewing && e.key === "ArrowRight") stepEbook(1);
  else if (e.key === "Escape") viewing ? closeEbookViewer() : ebook.guest || closeEbook();
  else return;
  e.preventDefault();
  e.stopImmediatePropagation();
}, true);
