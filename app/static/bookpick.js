// What goes into the photo book and in which order. Without a choice everything
// is in, by date; only what was changed by hand is kept (on the server, so for
// everybody and for every book the photo belongs to).

Object.assign(I18N.uk, {
  "Arrange the book": "Упорядкувати книгу",
  "Tap a photo to leave it out or take it back in. Hold and drag it to change the order; moments are moved by ⠿.": "Торкніться фото, щоб прибрати його або повернути. Утримуйте й перетягніть, щоб змінити порядок; моменти пересувають за ⠿.",
  "Move: drag, or tap for arrows": "Пересунути: перетягніть або торкніться, щоб побачити стрілки",
  "Dedication on the first page": "Присвята на першій сторінці",
  "For example: For you, so that you know how it all began.": "Наприклад: Тобі, щоб ти знала, як усе починалося.",
  "Caption…": "Підпис…",
  "Done": "Готово",
  "Caption in the book": "Підпис у книзі",
  "On a page of its own": "На окрему сторінку",
  "a page of its own": "окрема сторінка",
  "Undo all choices for this year": "Скасувати весь вибір за цей рік",
  "Put everything of this year back in, by date? Captions and the dedication stay.": "Повернути все за цей рік, за датою? Підписи та присвята залишаться.",
  "in the book": "у книзі",
  "left out": "не у книзі",
  "earlier in the book": "раніше у книзі",
  "later in the book": "пізніше у книзі",
  "{n} of {all} photos": "{n} з {all} фото",
  "Back to the book": "Назад до книги",
  "Without photos": "Без фото",
});

const picks = { hidden: new Set(), moments: [], photos: [], covers: {}, whole: [], captions: {}, dedications: {}, look: {}, timer: 0, chapters: [],
  editing: null, // the photo whose caption is open
  arrows: null, // the moment that shows ↑ ↓
  dragging: false, dropped: false };

const allPhotos = (m) => m.media.filter((f) => f.thumb_url && f.kind === "image");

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
      await api("/api/book", { method: "PUT", body: JSON.stringify({ hidden: [...picks.hidden], moments: picks.moments, photos: picks.photos, covers: picks.covers, whole: picks.whole, captions: picks.captions, dedications: picks.dedications, look: picks.look }) });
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

const pickArrow = (to, off, name, attr, sign) => `<button type="button" ${attr}="${to}" ${off ? "disabled" : ""} title="${t(name)}" aria-label="${t(name)}">${sign}</button>`;

function pickMomentHtml(m, first, last) {
  const photos = inBookOrder(allPhotos(m), picks.photos);
  const on = isPicked(m);
  const title = momentTitle(m) || (m.story || "").slice(0, 60) || t(kindOf(m.kind).label);
  const edited = photos.findIndex((f) => f.uid === picks.editing);
  return `<article class="pick-moment ${on ? "" : "out"}" data-pick-moment="${m.uid}">
    <header><label><input type="checkbox" data-pick-on ${on ? "checked" : ""} aria-label="${t("in the book")}"> <span><b>${esc(title)}</b><small>${esc(dateText(m))}${photos.length ? "" : ` · ${t("Without photos")}`}</small></span></label>
      ${picks.arrows === m.uid ? pickArrow(-1, first, "earlier in the book", "data-move-moment", "↑") + pickArrow(1, last, "later in the book", "data-move-moment", "↓") : ""}
      ${first && last ? "" : `<button type="button" class="pick-grip" data-grip aria-expanded="${picks.arrows === m.uid}" title="${t("Move: drag, or tap for arrows")}" aria-label="${t("Move: drag, or tap for arrows")}">⠿</button>`}</header>
    ${photos.length ? `<div class="pick-photos">${photos.map(pickPhotoHtml).join("")}</div>${edited < 0 ? "" : pickEditHtml(photos[edited], !edited, edited === photos.length - 1)}` : ""}</article>`;
}

function pickPhotoHtml(f) {
  const into = !picks.hidden.has(f.uid);
  return `<div class="pick-photo ${into ? "" : "out"}" data-pick-photo="${f.uid}"><button type="button" class="pick-tap" aria-pressed="${into}" aria-label="${t(into ? "in the book" : "left out")}"><img src="${f.thumb_url}" alt="" loading="lazy" decoding="async" draggable="false"><i>${into ? "✓" : ""}</i>${picks.whole.includes(f.uid) ? `<span title="${t("a page of its own")}">⛶</span>` : ""}</button>
    <button type="button" class="pick-caption ${picks.captions[f.uid] ? "" : "none"}" data-edit-photo aria-expanded="${picks.editing === f.uid}">${esc(picks.captions[f.uid] || t("Caption…"))}</button></div>`;
}

// Below the photos: the words for one of them, and moving it without dragging.
const pickEditHtml = (f, first, last) => `<div class="pick-edit" data-pick-photo="${f.uid}"><img src="${f.view_url || f.thumb_url}" alt="">
    <div><label>${t("Caption in the book")}<input type="text" maxlength="160" data-caption value="${esc(picks.captions[f.uid] || "")}"></label>
      ${f.kind === "image" ? `<label class="pick-whole"><input type="checkbox" data-whole ${picks.whole.includes(f.uid) ? "checked" : ""}> ${t("On a page of its own")}</label>` : ""}
      <div>${first && last ? "" : pickArrow(-1, first, "earlier in the book", "data-move-photo", "←") + pickArrow(1, last, "later in the book", "data-move-photo", "→")}<button type="button" class="btn secondary" data-edit-done>${t("Done")}</button></div></div></div>`;

const pickChapterHtml = (c) => `<h3>${esc(c.title)}</h3>${c.items.map((m, i) => pickMomentHtml(m, !i, i === c.items.length - 1)).join("")}`;

function pickCount() {
  const photos = picks.chapters.flatMap((c) => c.items).flatMap((m) => allPhotos(m).map((f) => isPicked(m) && !picks.hidden.has(f.uid)));
  $("pick-count").textContent = fill("{n} of {all} photos", { n: photos.filter(Boolean).length, all: photos.length });
}

function openPicker() {
  const y = bookYears().find((x) => x.v === book.year);
  picks.chapters = bookChapters(y, bookMoments(y, true));
  picks.editing = picks.arrows = null;
  const box = $("book-pick");
  box.setAttribute("aria-label", t("Arrange the book"));
  box.innerHTML = `<div class="sheet-bar book-bar pick-bar"><strong>${t("Arrange the book")}</strong><span id="pick-count"></span>
      <button type="button" class="btn secondary" id="pick-reset">${t("Undo all choices for this year")}</button>
      <button type="button" class="btn sheet-quit">${t("Back to the book")}</button></div>
    <div class="pick-body"><p class="push-note">${t("Tap a photo to leave it out or take it back in. Hold and drag it to change the order; moments are moved by ⠿.")}</p>
      <label class="pick-dedication">${t("Dedication on the first page")}<textarea id="pick-words" rows="3" maxlength="1500" placeholder="${t("For example: For you, so that you know how it all began.")}">${esc(picks.dedications[y.v] || "")}</textarea></label>
      ${picks.chapters.map((c, i) => `<section data-pick-chapter="${i}">${pickChapterHtml(c)}</section>`).join("")}</div>`;
  box.querySelector(".sheet-quit").onclick = closePicker;
  $("pick-words").oninput = (e) => noteWords(picks.dedications, y.v, e.target.value);
  $("pick-reset").onclick = () => {
    if (!confirm(t("Put everything of this year back in, by date? Captions and the dedication stay."))) return;
    const gone = new Set(picks.chapters.flatMap((c) => c.items).flatMap((m) => [m.uid, ...m.media.map((f) => f.uid)]));
    picks.hidden = new Set([...picks.hidden].filter((u) => !gone.has(u)));
    picks.moments = picks.moments.filter((u) => !gone.has(u));
    picks.photos = picks.photos.filter((u) => !gone.has(u));
    picks.whole = picks.whole.filter((u) => !gone.has(u));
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

function noteWords(where, key, text) {
  if (text.trim()) where[key] = text;
  else delete where[key];
  savePicks();
}

// The order of these (as they stand now), within the order of everything else.
const withOrder = (order, uids) => [...order.filter((u) => !uids.includes(u)), ...uids];

// One step earlier or later; returns the whole order with that change in it.
function moved(list, uid, by, order) {
  const uids = list.map((x) => x.uid);
  const i = uids.indexOf(uid);
  if (uids[i + by] == null) return order;
  [uids[i], uids[i + by]] = [uids[i + by], uids[i]];
  return withOrder(order, uids);
}

// Only what changed is drawn again: a month can hold a hundred photos.
function redrawMoment(el) {
  const { items } = picks.chapters[el.closest("[data-pick-chapter]").dataset.pickChapter];
  const i = items.findIndex((m) => m.uid === el.dataset.pickMoment);
  const fresh = document.createElement("div");
  fresh.innerHTML = pickMomentHtml(items[i], !i, i === items.length - 1);
  const now = fresh.firstElementChild;
  const next = items[i + 1] && el.parentElement.querySelector(`[data-pick-moment="${items[i + 1].uid}"]`);
  if (next) next.before(now);
  else el.parentElement.append(now);
  el.remove();
  return now;
}

// What was changed or moved stays under the finger, also while the moments
// around it find their height again.
function holdAt(el, top) {
  let frames = 8;
  const step = () => {
    if (!el.isConnected) return;
    $("book-pick").scrollTop += el.getBoundingClientRect().top - top;
    if (--frames) requestAnimationFrame(step);
  };
  step();
}

$("book-pick").addEventListener("click", (e) => {
  const el = e.target.closest("[data-pick-moment]");
  const button = e.target.closest("button, input[type=checkbox]");
  if (!el || !button || picks.dropped) return;
  const section = el.closest("[data-pick-chapter]");
  const chapter = picks.chapters[section.dataset.pickChapter];
  const m = chapter.items.find((x) => x.uid === el.dataset.pickMoment);
  const photo = e.target.closest("[data-pick-photo]")?.dataset.pickPhoto;
  const flip = (uid) => picks.hidden.delete(uid) || picks.hidden.add(uid);
  let again = `[data-pick-photo="${photo}"] `;
  let other = null; // a second moment that looks different now
  let changed = true;
  if (button.matches("[data-pick-on]")) {
    flip(m.uid);
    again = "[data-pick-on]";
  } else if (button.matches("[data-grip]")) {
    other = $("book-pick").querySelector("[data-move-moment]")?.closest("[data-pick-moment]");
    picks.arrows = picks.arrows === m.uid ? null : m.uid;
    again = "[data-grip]";
    changed = false;
  } else if (button.matches("[data-move-moment]")) {
    picks.moments = moved(chapter.items, m.uid, Number(button.dataset.moveMoment), picks.moments);
    chapter.items = inBookOrder(chapter.items, picks.moments);
    again = `[data-move-moment="${button.dataset.moveMoment}"]`;
  } else if (button.matches("[data-move-photo]")) {
    picks.photos = moved(inBookOrder(allPhotos(m), picks.photos), photo, Number(button.dataset.movePhoto), picks.photos);
    again += `[data-move-photo="${button.dataset.movePhoto}"]`;
  } else if (button.matches("[data-edit-photo]")) {
    other = $("book-pick").querySelector(".pick-edit")?.closest("[data-pick-moment]");
    picks.editing = picks.editing === photo ? null : photo;
    again += picks.editing ? "[data-caption]" : "[data-edit-photo]";
    changed = false;
  } else if (button.matches("[data-edit-done]")) {
    picks.editing = null;
    again += "[data-edit-photo]";
    changed = false;
  } else if (button.matches("[data-whole]")) {
    picks.whole = button.checked ? [...picks.whole, photo] : picks.whole.filter((u) => u !== photo);
    if (button.checked) picks.hidden.delete(photo);
    again += "[data-whole]";
  } else {
    flip(photo);
    if (picks.hidden.has(photo)) picks.whole = picks.whole.filter((u) => u !== photo);
    again += ".pick-tap";
  }
  if (changed) savePicks();
  const top = el.getBoundingClientRect().top;
  if (other && other !== el) redrawMoment(other);
  const now = redrawMoment(el);
  now.querySelector(again)?.focus({ preventScroll: true });
  holdAt(now, top);
  pickCount();
});

$("book-pick").addEventListener("input", (e) => {
  if (!e.target.matches("[data-caption]")) return;
  const uid = e.target.closest("[data-pick-photo]").dataset.pickPhoto;
  noteWords(picks.captions, uid, e.target.value);
  const shown = $("book-pick").querySelector(`.pick-photo[data-pick-photo="${uid}"] .pick-caption`);
  shown.textContent = picks.captions[uid] || t("Caption…");
  shown.classList.toggle("none", !picks.captions[uid]);
});
$("book-pick").addEventListener("keydown", (e) => {
  if (e.key === "Enter" && e.target.matches("[data-caption]")) e.target.closest(".pick-edit").querySelector("[data-edit-done]").click();
});

// ---------- dragging ----------
// A mouse drags at once. A finger has to rest on a photo first, because moving
// it means scrolling; the grip of a moment has no other use and follows at once.

$("book-pick").addEventListener("pointerdown", (e) => {
  const grip = e.target.closest("[data-grip]");
  const el = grip ? grip.closest(".pick-moment") : e.target.closest(".pick-tap")?.parentElement;
  if (!el || e.button || picks.dragging || (!grip && el.parentElement.children.length < 2)) return;
  const box = $("book-pick");
  const rest = !grip && e.pointerType !== "mouse";
  const from = { x: e.clientX, y: e.clientY };
  const at = { ...from };
  let ghost = null;
  const off = new AbortController();
  const timer = rest && setTimeout(begin, 280);

  function begin() {
    picks.dragging = true;
    const r = (grip ? el.querySelector("header") : el.querySelector(".pick-tap")).getBoundingClientRect();
    ghost = document.createElement("div");
    ghost.className = `pick-ghost ${grip ? "words" : ""}`;
    ghost.style.width = `${r.width}px`;
    ghost.append(grip ? el.querySelector("header b").cloneNode(true) : el.querySelector("img").cloneNode());
    document.body.append(ghost);
    el.classList.add("dragged");
    if (grip) {
      // without their photos a month of moments fits the screen
      el.parentElement.classList.add("ordering");
      box.scrollTop += el.getBoundingClientRect().top + 24 - at.y;
    } else if (rest) navigator.vibrate?.(15);
    follow();
  }

  function follow() {
    if (!ghost) return;
    ghost.style.transform = `translate(${at.x - ghost.offsetWidth * (grip ? 0.9 : 0.5)}px, ${at.y - ghost.offsetHeight / 2}px)`;
    const edge = at.y < 130 ? at.y - 130 : at.y > innerHeight - 80 ? at.y - innerHeight + 80 : 0;
    if (edge) {
      box.scrollTop += Math.max(-16, Math.min(16, edge / 4));
      place();
    }
    requestAnimationFrame(follow);
  }

  function place() {
    const others = [...el.parentElement.children].filter((x) => x !== el && x.matches(grip ? ".pick-moment" : ".pick-photo"));
    if (grip) {
      const next = others.find((x) => {
        const r = x.getBoundingClientRect();
        return at.y < r.top + r.height / 2;
      });
      if (next) next !== el.nextElementSibling && next.before(el);
      else if (others.at(-1) !== el.previousElementSibling) others.at(-1).after(el);
      return;
    }
    const over = others.find((x) => {
      const r = x.getBoundingClientRect();
      return at.x >= r.left && at.x <= r.right && at.y >= r.top && at.y <= r.bottom;
    });
    if (over) el.compareDocumentPosition(over) & Node.DOCUMENT_POSITION_FOLLOWING ? over.after(el) : over.before(el);
  }

  const end = (ev) => {
    clearTimeout(timer);
    off.abort();
    if (!ghost) return;
    ghost.remove();
    ghost = null;
    picks.dragging = false;
    picks.dropped = true; // the click that may follow chooses nothing
    setTimeout(() => (picks.dropped = false), 60);
    const section = el.closest("[data-pick-chapter]");
    const chapter = picks.chapters[section.dataset.pickChapter];
    if (ev.type !== "pointercancel") {
      if (grip) {
        picks.moments = withOrder(picks.moments, [...section.querySelectorAll("[data-pick-moment]")].map((x) => x.dataset.pickMoment));
        chapter.items = inBookOrder(chapter.items, picks.moments);
      } else picks.photos = withOrder(picks.photos, [...el.parentElement.children].map((x) => x.dataset.pickPhoto));
      savePicks();
    }
    section.classList.remove("ordering");
    const moment = el.closest("[data-pick-moment]");
    const top = grip ? at.y - 24 : moment.getBoundingClientRect().top;
    holdAt(redrawMoment(moment), top);
  };

  const on = (type, fn) => document.addEventListener(type, fn, { signal: off.signal });
  on("pointermove", (ev) => {
    if (ev.pointerId !== e.pointerId) return;
    [at.x, at.y] = [ev.clientX, ev.clientY];
    if (ghost) return place();
    const far = Math.hypot(at.x - from.x, at.y - from.y);
    if (rest) far > 8 && end(ev);
    else if (far > 5) begin();
  });
  on("pointerup", end);
  on("pointercancel", end);
});
// while dragging, the page must not scroll along with the finger
$("book-pick").addEventListener("touchmove", (e) => picks.dragging && e.cancelable && e.preventDefault(), { passive: false });
$("book-pick").addEventListener("contextmenu", (e) => e.target.closest(".pick-tap, [data-grip]") && e.preventDefault());

// before the book below hears of it
window.addEventListener("keydown", (e) => {
  if (e.key !== "Escape" || $("book-pick").classList.contains("hidden")) return;
  e.stopImmediatePropagation();
  closePicker();
}, true);
