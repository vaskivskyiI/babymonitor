// The Today page made one's own: the child's picture, and which cards are
// shown in which order. The picture is the family's; the arrangement belongs
// to one person on one device.

Object.assign(I18N.uk, {
  "Add a photo": "Додати фото",
  "Change the photo": "Змінити фото",
  "Photo of {name}": "Фото: {name}",
  "Choose from this device": "Вибрати з цього пристрою",
  "Remove the photo": "Прибрати фото",
  "Or one that is here already": "Або одне з тих, що вже тут",
  "Show more": "Показати ще",
  "Move the photo so that the face is in the circle.": "Посуньте фото так, щоб обличчя було в колі.",
  "Size": "Розмір",
  "Other photo": "Інше фото",
  "Preparing the photo…": "Готуємо фото…",
  "This file can't be used as a photo.": "Цей файл не можна використати як фото.",
  "Arrange this page": "Налаштувати цю сторінку",
  "hidden: {n}": "приховано: {n}",
  "Drag to change the order. This applies to you on this device only; reminders still come.": "Перетягніть, щоб змінити порядок. Це стосується лише вас на цьому пристрої; нагадування надходитимуть і далі.",
  "Move up": "Вище",
  "Move down": "Нижче",
  "Drag": "Перетягнути",
  "Show {x}": "Показувати: {x}",
  "The usual order": "Звичайний порядок",
  "Look back and milestones": "Спогади та віхи",
});

// ---------- the picture ----------

const hideBroken = (box) => box.addEventListener("error", (e) => e.target.matches?.("[data-child-photo]") && e.target.remove(), true); // no connection: the letter behind it stays

function heroPhotoHtml(name) {
  const url = state.child?.photo_url;
  if (!url && !canEdit()) return "";
  const inner = url
    ? `<span aria-hidden="true">${esc([...(name || "?")][0])}</span><img src="${url}" alt="${esc(fill("Photo of {name}", { name: name || t("Child") }))}" data-child-photo>`
    : icon("camera");
  const label = t(url ? "Change the photo" : "Add a photo");
  return canEdit()
    ? `<button type="button" class="hero-photo ${url ? "" : "none"}" data-child-photo-edit title="${label}" aria-label="${label}">${inner}</button>`
    : `<span class="hero-photo">${inner}</span>`;
}

function showChildPhoto() {
  const img = document.querySelector(".brand img");
  const url = state.child?.photo_url || themedFile("/static/icon.svg");
  if (img.getAttribute("src") !== url) img.src = url;
  img.classList.toggle("is-child", !!state.child?.photo_url);
}
document.querySelector(".brand img").addEventListener("error", (e) => {
  if (e.target.classList.contains("is-child")) {
    e.target.classList.remove("is-child");
    e.target.src = themedFile("/static/icon.svg");
  }
});
hideBroken($("baby-info-bar"));
$("baby-info-bar").addEventListener("click", (e) => e.target.closest("[data-child-photo-edit]") && openChildPhoto());

const PHOTO_CHOICES = 24;
const crop = { uid: null, uploaded: false, w: 0, h: 0, x: 0.5, y: 0.5, zoom: 1 }; // x, y: the middle of the circle

async function openChildPhoto(shown = PHOTO_CHOICES) {
  if (!mc.story) await loadHomeExtras();
  const own = mc.moments.filter((m) => !m.pending).flatMap((m) => m.media.filter((f) => f.kind === "image" && f.thumb_url).map((f) => ({ ...f, favorite: m.favorite })));
  const files = [...own.filter((f) => f.favorite), ...own.filter((f) => !f.favorite)];
  openSheet(
    state.child.photo_url ? "Change the photo" : "Add a photo",
    `<div class="row photo-from"><button type="button" class="btn" data-photo-device>${icon("camera")} ${t("Choose from this device")}</button>
      ${state.child.photo_url ? `<button type="button" class="btn danger" data-photo-remove>${t("Remove the photo")}</button>` : ""}</div>
    ${
      files.length
        ? `<h3 class="h-title">${t("Or one that is here already")}</h3><div class="photo-grid photo-choice">${files
            .slice(0, shown)
            .map((f) => `<button type="button" class="tile" data-photo-use="${f.uid}"><img src="${f.thumb_url}" alt="${esc(f.filename || t("Photo"))}" loading="lazy" decoding="async"></button>`)
            .join("")}</div>${files.length > shown ? `<button type="button" class="link-btn" data-photo-more="${shown * 3}">${t("Show more")}</button>` : ""}`
        : ""
    }`
  );
}

const childPhotoInput = Object.assign(document.createElement("input"), { type: "file", accept: "image/*,.heic,.heif", hidden: true });
document.body.append(childPhotoInput);
childPhotoInput.addEventListener("change", async () => {
  const file = childPhotoInput.files[0];
  childPhotoInput.value = "";
  if (!file) return;
  openSheet("Add a photo", `<p class="muted-note" role="status">${t("Preparing the photo…")}</p>`);
  try {
    const f = await sendFile({ file, name: file.name, uid: newUid() });
    if (f.kind !== "image" || !f.thumb_url) {
      dropPhotoUpload(f.uid);
      throw new Error(t("This file can't be used as a photo."));
    }
    openCrop(f, true);
  } catch (err) {
    closeSheet();
    failed(err);
  }
});

const dropPhotoUpload = (uid) => api(`/api/media/${uid}`, { method: "DELETE" }).catch(() => {}); // else it goes by itself after a month

// A circle over the photo; what is inside becomes the picture.
function openCrop(f, uploaded) {
  Object.assign(crop, { uid: f.uid, uploaded, w: f.width || 1, h: f.height || 1, x: 0.5, y: 0.5, zoom: 1 });
  openSheet(
    "Move the photo so that the face is in the circle.",
    `<div class="crop" tabindex="0" role="application" aria-label="${t("Move the photo so that the face is in the circle.")}"><img src="${f.view_url}" alt="" draggable="false"></div>
    <label class="crop-size">${t("Size")} <input type="range" min="1" max="5" step="0.02" value="1" data-crop-zoom></label>
    <div class="form-actions"><button type="button" class="btn secondary" data-photo-other>${t("Other photo")}</button><button type="button" class="btn" data-photo-save>${t("Save")}</button></div>`
  );
  const box = document.querySelector(".crop");
  const img = box.querySelector("img");
  img.onload = () => {
    Object.assign(crop, { w: img.naturalWidth, h: img.naturalHeight }); // turned the right way
    drawCrop();
  };
  const last = new Map();
  let apart = 0;
  box.onpointerdown = (e) => {
    box.setPointerCapture(e.pointerId);
    last.set(e.pointerId, [e.clientX, e.clientY]);
    apart = 0;
  };
  box.onpointermove = (e) => {
    const from = last.get(e.pointerId);
    if (!from) return;
    last.set(e.pointerId, [e.clientX, e.clientY]);
    if (last.size > 1) {
      const [a, b] = [...last.values()];
      const now = Math.hypot(a[0] - b[0], a[1] - b[1]);
      if (apart) zoomCrop((crop.zoom * now) / apart);
      apart = now;
    } else moveCrop(e.clientX - from[0], e.clientY - from[1]);
  };
  box.onpointerup = box.onpointercancel = (e) => last.delete(e.pointerId);
  box.addEventListener("wheel", (e) => (e.preventDefault(), zoomCrop(crop.zoom * (e.deltaY < 0 ? 1.08 : 1 / 1.08))), { passive: false });
  box.onkeydown = (e) => {
    const step = { ArrowLeft: [12, 0], ArrowRight: [-12, 0], ArrowUp: [0, 12], ArrowDown: [0, -12] }[e.key];
    if (step) moveCrop(...step);
    else if (e.key === "+" || e.key === "-") zoomCrop(crop.zoom * (e.key === "+" ? 1.1 : 1 / 1.1));
    else return;
    e.preventDefault();
  };
  drawCrop();
}

const cropScale = (box) => (box.clientWidth / Math.min(crop.w, crop.h)) * crop.zoom;

function moveCrop(dx, dy) {
  const k = cropScale(document.querySelector(".crop"));
  crop.x -= dx / (crop.w * k);
  crop.y -= dy / (crop.h * k);
  drawCrop();
}

function zoomCrop(zoom) {
  crop.zoom = Math.min(5, Math.max(1, zoom));
  document.querySelector("[data-crop-zoom]").value = crop.zoom;
  drawCrop();
}

function drawCrop() {
  const box = document.querySelector(".crop");
  const side = Math.min(crop.w, crop.h) / crop.zoom;
  const inside = (v, all) => Math.min(1 - side / all / 2, Math.max(side / all / 2, v));
  crop.x = inside(crop.x, crop.w);
  crop.y = inside(crop.y, crop.h);
  const k = cropScale(box);
  const img = box.querySelector("img");
  img.style.width = `${crop.w * k}px`;
  img.style.transform = `translate(${box.clientWidth / 2 - crop.x * crop.w * k}px, ${box.clientWidth / 2 - crop.y * crop.h * k}px)`;
}

async function saveCrop(button) {
  const side = Math.min(crop.w, crop.h) / crop.zoom;
  const body = { media: crop.uid, left: Math.max(0, crop.x - side / crop.w / 2), top: Math.max(0, crop.y - side / crop.h / 2), size: 1 / crop.zoom };
  button.disabled = true;
  try {
    const { photo_url } = await api(`/api/children/${state.child.id}/photo`, { method: "PUT", body: JSON.stringify(body) });
    if (crop.uploaded) dropPhotoUpload(crop.uid);
    closeSheet();
    childPhotoChanged(photo_url);
  } catch (err) {
    button.disabled = false;
    failed(err);
  }
}

function childPhotoChanged(url) {
  state.child.photo_url = url;
  api("/api/children").catch(() => {}); // so that this device remembers it
  showChildPhoto();
  renderBabyInfoBar(state.profile, state.statuses || []);
  toast("Saved");
}

$("sheet-body").addEventListener("input", (e) => e.target.matches("[data-crop-zoom]") && zoomCrop(Number(e.target.value)));
$("sheet-body").addEventListener("click", async (e) => {
  const b = e.target.closest("button");
  if (!b) return;
  if ("photoDevice" in b.dataset) childPhotoInput.click();
  else if (b.dataset.photoMore) openChildPhoto(Number(b.dataset.photoMore));
  else if ("photoOther" in b.dataset) {
    if (crop.uploaded) dropPhotoUpload(crop.uid);
    openChildPhoto();
  } else if (b.dataset.photoUse) openCrop(mc.moments.flatMap((m) => m.media).find((f) => f.uid === b.dataset.photoUse), false);
  else if ("photoSave" in b.dataset) saveCrop(b);
  else if ("photoRemove" in b.dataset) {
    try {
      await api(`/api/children/${state.child.id}/photo`, { method: "DELETE" });
      closeSheet();
      childPhotoChanged(null);
    } catch (err) {
      failed(err);
    }
  }
});

// ---------- the order of the cards ----------

// parts of the page that are not cards: they keep their place, but can be hidden
const TODAY_PARTS = { ribbon: ["📏", "The day"], "home-plan": ["💉", "Vaccinations to plan"], "home-extras": ["🕰️", "Look back and milestones"] };
const layoutKey = () => `mc_today_${state.me?.id}_${state.child?.id}`;

function todayLayout() {
  try {
    const { order = [], hidden = [] } = JSON.parse(localStorage.getItem(layoutKey())) || {};
    return { order, hidden: new Set(hidden) };
  } catch (err) {
    return { order: [], hidden: new Set() };
  }
}

function saveLayout({ order, hidden }) {
  if (order.length || hidden.size) localStorage.setItem(layoutKey(), JSON.stringify({ order, hidden: [...hidden] }));
  else localStorage.removeItem(layoutKey());
}

// Kinds added since the page was arranged come last.
function inMyOrder(rows, key) {
  const place = new Map(todayLayout().order.map((k, i) => [k, i]));
  return [...rows].sort((a, b) => (place.get(key(a)) ?? 1000) - (place.get(key(b)) ?? 1000));
}

function myCardsHtml(statuses) {
  const { hidden } = todayLayout();
  for (const id of Object.keys(TODAY_PARTS)) $(id).classList.toggle("off", hidden.has(id));
  const rows = inMyOrder(statuses, (s) => s.chore_type);
  const n = rows.filter((s) => hidden.has(s.chore_type)).length + Object.keys(TODAY_PARTS).filter((id) => hidden.has(id)).length;
  return `${rows.filter((s) => !hidden.has(s.chore_type)).map(cardHtml).join("")}${kindHintsHtml()}<button type="button" class="link-btn arrange-btn" data-arrange>${icon("sliders")} ${t("Arrange this page")}${n ? ` · ${fill("hidden: {n}", { n })}` : ""}</button>`;
}

$("cards").addEventListener("click", (e) => e.target.closest("[data-arrange]") && openArrange());

function openArrange() {
  const { hidden } = todayLayout();
  const toggle = (key, label) => `<label class="switch"><input type="checkbox" data-show="${esc(key)}" ${hidden.has(key) ? "" : "checked"} aria-label="${esc(fill("Show {x}", { x: label }))}"><span class="slider"></span></label>`;
  const rows = inMyOrder(state.choreTypes, (ct) => ct.key);
  openSheet(
    "Arrange this page",
    `<p class="field-help">${t("Drag to change the order. This applies to you on this device only; reminders still come.")}</p>
    <div class="arrange-list">${rows
      .map((ct) => {
        const label = t(ct.label);
        const step = (by, name, title) => `<button type="button" class="icon-btn" data-step="${by}" title="${t(title)}" aria-label="${t(title)}: ${esc(label)}">${icon(name)}</button>`;
        return `<div class="arrange-row" data-key="${esc(ct.key)}"><span class="grip" title="${t("Drag")}" aria-hidden="true">${icon("grip")}</span>${badgeHtml(ct.key, ct.icon)}<span class="arrange-name">${esc(label)}</span>${step(-1, "up", "Move up")}${step(1, "down", "Move down")}${toggle(ct.key, label)}</div>`;
      })
      .join("")}</div>
    <div class="arrange-parts">${Object.entries(TODAY_PARTS)
      .map(([id, [emoji, l]]) => `<div class="arrange-row"><span class="badge-ico" aria-hidden="true">${emoji}</span><span class="arrange-name">${t(l)}</span>${toggle(id, t(l))}</div>`)
      .join("")}</div>
    <button type="button" class="link-btn" data-usual>${t("The usual order")}</button>
    <p class="field-help">${t("Not needed at this age? Pause it for the whole family: no reminders either, and what was recorded stays.")} <button type="button" class="link-btn" data-kinds>${t("What we record")}</button></p>`
  );
}

function arranged() {
  const list = document.querySelector(".arrange-list");
  const hidden = new Set([...$("sheet-body").querySelectorAll("[data-show]:not(:checked)")].map((i) => i.dataset.show));
  saveLayout({ order: [...list.children].map((r) => r.dataset.key), hidden });
  renderDashboard(state.statuses, state.profile);
  if (!hidden.has("ribbon") && !ribbon.events) loadRibbon().then(renderRibbon);
}

$("sheet-body").addEventListener("change", (e) => e.target.matches("[data-show]") && arranged());
$("sheet-body").addEventListener("click", (e) => {
  const step = e.target.closest("[data-step]");
  if (step) {
    const row = step.closest(".arrange-row");
    if (step.dataset.step === "-1") row.previousElementSibling?.before(row);
    else row.nextElementSibling?.after(row);
    step.focus();
    row.scrollIntoView({ block: "nearest" });
    arranged();
  } else if (e.target.closest("[data-usual]")) {
    saveLayout({ order: [], hidden: new Set() });
    renderDashboard(state.statuses, state.profile);
    openArrange();
  }
});
$("sheet-body").addEventListener("pointerdown", (e) => {
  const grip = e.target.closest(".grip");
  if (!grip) return;
  e.preventDefault();
  const row = grip.closest(".arrange-row");
  const list = row.parentElement;
  row.classList.add("dragged");
  const move = (ev) => {
    const over = [...list.children].find((r) => r !== row && ev.clientY >= r.getBoundingClientRect().top && ev.clientY <= r.getBoundingClientRect().bottom);
    if (over) {
      const box = over.getBoundingClientRect();
      const down = row.compareDocumentPosition(over) & Node.DOCUMENT_POSITION_FOLLOWING;
      // only once past the middle, or rows of different height would jump to and fro
      if (down && ev.clientY > box.top + box.height / 2) over.after(row);
      else if (!down && ev.clientY < box.top + box.height / 2) over.before(row);
    }
    const sheet = list.closest(".modal").getBoundingClientRect();
    if (ev.clientY > sheet.bottom - 50) list.closest(".modal").scrollBy(0, 10);
    else if (ev.clientY < sheet.top + 50) list.closest(".modal").scrollBy(0, -10);
  };
  const end = () => {
    row.classList.remove("dragged");
    document.removeEventListener("pointermove", move);
    document.removeEventListener("pointerup", end);
    document.removeEventListener("pointercancel", end);
    arranged();
  };
  // on the document: moving the row in the page would end a capture of its own
  document.addEventListener("pointermove", move);
  document.addEventListener("pointerup", end);
  document.addEventListener("pointercancel", end);
});
