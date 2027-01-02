// What goes into the photo book and in which order. Without a choice everything
// is in, by date; only what was changed by hand is kept (on the server, so for
// everybody and for every book the photo belongs to).

Object.assign(I18N.uk, {
  "Choose photos": "Вибрати фото",
  "Photos in the book": "Фото у книзі",
  "Tap a photo to leave it out or take it back in. The arrows change the order.": "Торкніться фото, щоб прибрати його або повернути. Стрілки змінюють порядок.",
  "Undo all choices for this year": "Скасувати весь вибір за цей рік",
  "Put everything of this year back in, by date?": "Повернути все за цей рік, за датою?",
  "in the book": "у книзі",
  "left out": "не у книзі",
  "earlier in the book": "раніше у книзі",
  "later in the book": "пізніше у книзі",
  "{n} of {all} photos": "{n} з {all} фото",
  "Back to the book": "Назад до книги",
  "Without photos": "Без фото",
});

const picks = { hidden: new Set(), moments: [], photos: [], covers: {}, timer: 0, chapters: [] };

const allPhotos = (m) => m.media.filter((f) => f.thumb_url);

async function loadPicks() {
  if (picks.timer) return; // a change is still on its way there
  const got = await api("/api/book").catch(() => null);
  if (got) Object.assign(picks, got, { hidden: new Set(got.hidden) });
}

function savePicks() {
  clearTimeout(picks.timer);
  picks.timer = setTimeout(async () => {
    picks.timer = 0;
    try {
      await api("/api/book", { method: "PUT", body: JSON.stringify({ hidden: [...picks.hidden], moments: picks.moments, photos: picks.photos, covers: picks.covers }) });
    } catch (err) {
      failed(err);
    }
  }, 500);
}

// In the chosen order; what has come since keeps its place after its neighbour.
function inBookOrder(list, order) {
  if (!order.length) return list;
  const rank = new Map(order.map((uid, i) => [uid, i]));
  const out = list.filter((x) => rank.has(x.uid)).sort((a, b) => rank.get(a.uid) - rank.get(b.uid));
  if (!out.length) return list;
  list.forEach((x, i) => rank.has(x.uid) || out.splice(i ? out.indexOf(list[i - 1]) + 1 : 0, 0, x));
  return out;
}

const isPicked = (m) => !picks.hidden.has(m.uid);

// ---------- choosing ----------

function pickMomentHtml(m, first, last) {
  const photos = inBookOrder(allPhotos(m), picks.photos);
  const on = isPicked(m);
  const arrow = (to, off, name, attr) => `<button type="button" ${attr}="${to}" ${off ? "disabled" : ""} title="${t(name)}" aria-label="${t(name)}">`;
  return `<article class="pick-moment ${on ? "" : "out"}" data-pick-moment="${m.uid}">
    <header><label><input type="checkbox" data-pick-on ${on ? "checked" : ""} aria-label="${t("in the book")}"> <span><b>${esc(momentTitle(m) || (m.story || "").slice(0, 60) || t(kindOf(m.kind).label))}</b><small>${esc(dateText(m))}${photos.length ? "" : ` · ${t("Without photos")}`}</small></span></label>
      ${arrow(-1, first, "earlier in the book", "data-move-moment")}↑</button>${arrow(1, last, "later in the book", "data-move-moment")}↓</button></header>
    ${
      photos.length
        ? `<div class="pick-photos">${photos
            .map((f, i) => {
              const into = !picks.hidden.has(f.uid);
              return `<div class="pick-photo ${into ? "" : "out"}" data-pick-photo="${f.uid}"><button type="button" class="pick-tap" aria-pressed="${into}" aria-label="${t(into ? "in the book" : "left out")}"><img src="${f.thumb_url}" alt="" loading="lazy" decoding="async"><i>${into ? "✓" : ""}</i></button>
                ${photos.length > 1 ? `<div>${arrow(-1, !i, "earlier in the book", "data-move-photo")}←</button>${arrow(1, i === photos.length - 1, "later in the book", "data-move-photo")}→</button></div>` : ""}</div>`;
            })
            .join("")}</div>`
        : ""
    }</article>`;
}

const pickChapterHtml = (c) => `<h3>${esc(c.title)}</h3>${c.items.map((m, i) => pickMomentHtml(m, !i, i === c.items.length - 1)).join("")}`;

function pickCount() {
  const photos = picks.chapters.flatMap((c) => c.items).flatMap((m) => allPhotos(m).map((f) => isPicked(m) && !picks.hidden.has(f.uid)));
  $("pick-count").textContent = fill("{n} of {all} photos", { n: photos.filter(Boolean).length, all: photos.length });
}

function openPicker() {
  const y = bookYears().find((x) => x.v === book.year);
  picks.chapters = bookChapters(y, bookMoments(y, true));
  const box = $("book-pick");
  box.setAttribute("aria-label", t("Photos in the book"));
  box.innerHTML = `<div class="sheet-bar book-bar pick-bar"><strong>${t("Photos in the book")}</strong><span id="pick-count"></span>
      <button type="button" class="btn secondary" id="pick-reset">${t("Undo all choices for this year")}</button>
      <button type="button" class="btn sheet-quit">${t("Back to the book")}</button></div>
    <div class="pick-body"><p class="push-note">${t("Tap a photo to leave it out or take it back in. The arrows change the order.")}</p>
      ${picks.chapters.map((c, i) => `<section data-pick-chapter="${i}">${pickChapterHtml(c)}</section>`).join("")}</div>`;
  box.querySelector(".sheet-quit").onclick = closePicker;
  $("pick-reset").onclick = () => {
    if (!confirm(t("Put everything of this year back in, by date?"))) return;
    const gone = new Set(picks.chapters.flatMap((c) => c.items).flatMap((m) => [m.uid, ...m.media.map((f) => f.uid)]));
    picks.hidden = new Set([...picks.hidden].filter((u) => !gone.has(u)));
    picks.moments = picks.moments.filter((u) => !gone.has(u));
    picks.photos = picks.photos.filter((u) => !gone.has(u));
    savePicks();
    openPicker();
  };
  pickCount();
  box.classList.remove("hidden");
  box.scrollTop = 0;
}

function closePicker() {
  $("book-pick").classList.add("hidden");
  $("book-pick").innerHTML = "";
  const at = $("print-sheet").scrollTop;
  renderBook();
  $("print-sheet").scrollTop = at;
  $("book-choose")?.focus({ preventScroll: true });
}

// One step earlier or later; returns the whole order with that change in it.
function moved(list, uid, by, order) {
  const uids = list.map((x) => x.uid);
  const i = uids.indexOf(uid);
  if (uids[i + by] == null) return order;
  [uids[i], uids[i + by]] = [uids[i + by], uids[i]];
  const mine = new Set(uids);
  return [...order.filter((u) => !mine.has(u)), ...uids];
}

$("book-pick").addEventListener("click", (e) => {
  const section = e.target.closest("[data-pick-chapter]");
  const el = e.target.closest("[data-pick-moment]");
  const button = e.target.closest("button, input");
  if (!el || !button) return;
  const chapter = picks.chapters[section.dataset.pickChapter];
  const m = chapter.items.find((x) => x.uid === el.dataset.pickMoment);
  const photo = e.target.closest("[data-pick-photo]")?.dataset.pickPhoto;
  const flip = (uid) => picks.hidden.delete(uid) || picks.hidden.add(uid);
  let again = `[data-pick-moment="${m.uid}"]`;
  if (button.matches("[data-pick-on]")) {
    flip(m.uid);
    again += " [data-pick-on]";
  } else if (button.matches("[data-move-moment]")) {
    picks.moments = moved(chapter.items, m.uid, Number(button.dataset.moveMoment), picks.moments);
    chapter.items = inBookOrder(chapter.items, picks.moments);
    again += ` [data-move-moment="${button.dataset.moveMoment}"]`;
  } else if (button.matches("[data-move-photo]")) {
    picks.photos = moved(inBookOrder(allPhotos(m), picks.photos), photo, Number(button.dataset.movePhoto), picks.photos);
    again += ` [data-pick-photo="${photo}"] [data-move-photo="${button.dataset.movePhoto}"]`;
  } else {
    flip(photo);
    again += ` [data-pick-photo="${photo}"] .pick-tap`;
  }
  savePicks();
  const top = el.getBoundingClientRect().top;
  section.innerHTML = pickChapterHtml(chapter);
  const target = section.querySelector(again);
  target?.focus({ preventScroll: true });
  // what was moved stays under the finger
  if (target) $("book-pick").scrollTop += target.closest("[data-pick-moment]").getBoundingClientRect().top - top;
  pickCount();
});

// before the book below hears of it
window.addEventListener("keydown", (e) => {
  if (e.key !== "Escape" || $("book-pick").classList.contains("hidden")) return;
  e.stopImmediatePropagation();
  closePicker();
}, true);
