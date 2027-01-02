// On a phone: a card on Today pulled to the left shows "Edit" and "Delete" for
// its last entry. The pencil and the entry's form do the same, so nothing
// depends on knowing this.

const swipe = { card: null, panel: null, from: null, width: 0, open: false, moved: false };

const SWIPE_EDGE = 24; // here the phone's own "back" begins

function swipePanel(card) {
  const panel = document.createElement("div");
  panel.className = "card-swipe";
  panel.innerHTML = `<button type="button" data-swipe="edit">${icon("edit")}<span>${t("Edit")}</span></button><button type="button" class="danger" data-swipe="delete">${icon("trash")}<span>${t("Delete")}</span></button>`;
  card.append(panel);
  return panel;
}

function closeSwipe() {
  const { panel } = swipe;
  swipe.card = swipe.panel = swipe.from = null;
  swipe.open = false;
  if (!panel) return;
  panel.style.transform = "";
  setTimeout(() => panel.remove(), 200);
}

$("cards").addEventListener("touchstart", (e) => {
  swipe.moved = false;
  const card = e.target.closest("[data-card]");
  if (e.target.closest(".card-swipe")) return;
  if (swipe.open) {
    closeSwipe();
    swipe.moved = true; // this tap only closes
    return;
  }
  const { clientX: x, clientY: y } = e.touches[0];
  if (!card || e.touches.length > 1 || !canEdit() || !statusOf(card.dataset.card)?.last_event || x < SWIPE_EDGE || x > innerWidth - SWIPE_EDGE) return;
  swipe.card = card;
  swipe.from = [x, y];
}, { passive: true });

$("cards").addEventListener("touchmove", (e) => {
  if (!swipe.from) return;
  const dx = e.touches[0].clientX - swipe.from[0];
  const dy = e.touches[0].clientY - swipe.from[1];
  if (!swipe.panel) {
    if (Math.abs(dy) > 10 || dx > 10) return void (swipe.from = swipe.card = null); // scrolling
    if (dx > -12 || Math.abs(dx) < 2 * Math.abs(dy)) return;
    swipe.panel = swipePanel(swipe.card);
    swipe.width = swipe.panel.offsetWidth;
  }
  if (e.cancelable) e.preventDefault(); // the page stays where it is
  swipe.moved = true;
  swipe.shown = Math.min(swipe.width, Math.max(0, -dx));
  swipe.panel.style.transition = "none";
  swipe.panel.style.transform = `translateX(${swipe.width - swipe.shown}px)`;
}, { passive: false });

for (const type of ["touchend", "touchcancel"])
  $("cards").addEventListener(type, () => {
    if (!swipe.panel || swipe.open) return void (swipe.from = null);
    swipe.from = null;
    swipe.panel.style.transition = "";
    if (type === "touchcancel" || swipe.shown < swipe.width * 0.4) return closeSwipe();
    swipe.open = true;
    swipe.panel.style.transform = "translateX(0)";
  });

// The tap that ends a swipe opens nothing.
$("cards").addEventListener("click", (e) => {
  const button = e.target.closest("[data-swipe]");
  if (!button && !swipe.moved) return;
  e.stopPropagation();
  e.preventDefault();
  swipe.moved = false;
  if (!button) return;
  const key = button.closest("[data-card]").dataset.card;
  const last = statusOf(key)?.last_event;
  closeSwipe();
  if (!last) return;
  if (button.dataset.swipe === "edit") editLastEntry(key, last.id).catch(failed);
  else deleteEvent(last.id);
}, true);

document.addEventListener("touchstart", (e) => swipe.open && !e.target.closest("#cards") && closeSwipe(), { passive: true });
