// The browser's Back (and the back gesture or button of a phone): one step per
// page, per view inside a page and per window opened over it.
//
// A page is an address after the #: "health", "story/photos", "stats/feeding".
// A window has no address; its entry in the history only says how many are open
// (`depth`). Pages and windows open and close as they like: what is open is
// compared with the history afterwards (see syncWindows).

const nav = {
  depth: 0, // windows the current entry of the history stands for
  open: [], // the windows that are open, the last one on top
  moving: false, // a step back of our own is on its way
};

// The views that get an address of their own. `set` only notes the choice;
// showTab() draws it.
const NAV_VIEWS = {
  story: {
    all: ["timeline", "photos", "calendar", "month", "years", "siblings"],
    get: () => (mc.view === "month" ? `month/${monthly.month}` : mc.view),
    set: (v, month) => {
      mc.view = v;
      if (/^(\d{4}-(0[1-9]|1[0-2])|life-\d{1,3})$/.test(month)) monthly.month = month;
    },
  },
  milestones: { all: ["list", "chart"], get: () => mc.mView, set: (v) => (mc.mView = v) },
  health: { all: ["vaccine", "illness", "medicine", "appointment", "food", "tooth"], get: () => hl.view, set: (v) => (hl.view = v) },
};

function pageAddress() {
  if (state.tab === "stats") return state.statsOf ? `stats/${state.statsOf}` : "stats";
  const view = NAV_VIEWS[state.tab]?.get();
  return state.tab === "dashboard" ? "" : view ? `${state.tab}/${view}` : state.tab;
}

// Called whenever another page or view is shown.
function went() {
  if (nav.moving) return; // once it has arrived
  const to = pageAddress();
  const now = location.hash.slice(1);
  if (to === now) return;
  const url = to ? `#${to}` : location.pathname + location.search;
  // "health" becoming "health/food" is the same step; and a page chosen in a
  // window takes the place of that window
  if (nav.depth || nav.following || (NAV_VIEWS[now] && to.startsWith(`${now}/`))) history.replaceState({ depth: 0 }, "", url);
  else {
    keepScroll();
    history.pushState({ depth: 0 }, "", url);
  }
  nav.depth = 0;
}

const keepScroll = () => history.replaceState({ ...history.state, depth: nav.depth, y: Math.round(window.scrollY) }, "");

// ---------- windows ----------

const navWindows = [...document.querySelectorAll(".modal-backdrop, .lightbox, .print-sheet, .ebook")];
const isOpen = (el) => !el.classList.contains("hidden");

const windowWatch = new MutationObserver(() => {
  nav.open = nav.open.filter(isOpen);
  nav.open.push(...navWindows.filter((el) => isOpen(el) && !nav.open.includes(el)));
  setTimeout(syncWindows); // one window often makes room for the next
});
navWindows.forEach((el) => windowWatch.observe(el, { attributes: true, attributeFilter: ["class"] }));

function syncWindows() {
  if (nav.moving) return;
  const want = nav.open.length;
  if (want > nav.depth) {
    keepScroll();
    while (nav.depth < want) history.pushState({ depth: ++nav.depth }, "");
  } else if (want < nav.depth) {
    nav.moving = true;
    nav.patience = setTimeout(arrived, 1000); // should the browser never answer
    history.go(want - nav.depth);
  }
}

function arrived() {
  clearTimeout(nav.patience);
  nav.moving = false;
  nav.depth = history.state?.depth || 0;
  went();
  syncWindows();
}

// From the top down to `depth`, as if its ✕ was tapped: a form with something
// in it asks first, and stays if the answer is no.
function closeWindows(depth) {
  for (const el of nav.open.slice(depth).reverse()) {
    el.querySelector(".modal-header .icon-btn, .lb-close, .sheet-quit")?.click();
    if (isOpen(el)) return false;
  }
  return true;
}

// ---------- back and forward ----------

window.addEventListener("popstate", () => {
  if (nav.moving) return arrived();
  nav.depth = history.state?.depth || 0;
  if (!state.child || document.body.classList.contains("signed-out")) return;
  const closed = closeWindows(nav.depth);
  setTimeout(syncWindows); // also when a window stayed, or when going forward to one that is gone
  const to = location.hash.slice(1);
  if (!closed || to === pageAddress()) return;
  nav.following = true;
  showTab(to || "dashboard");
  nav.following = false;
  scrollBackTo(history.state?.y || 0);
});

// The page is drawn again and may take a moment to be as long as it was.
function scrollBackTo(y) {
  const until = Date.now() + 1500;
  const stop = new AbortController();
  for (const type of ["wheel", "touchstart", "keydown", "pointerdown"]) addEventListener(type, () => stop.abort(), { once: true, signal: stop.signal, passive: true });
  const step = () => {
    if (stop.signal.aborted) return;
    window.scrollTo(0, y);
    if (Math.abs(window.scrollY - y) > 2 && Date.now() < until) return setTimeout(step, 60);
    stop.abort();
  };
  if (y) step();
}

history.scrollRestoration = "manual";
history.replaceState({ depth: 0 }, ""); // after a reload no window is open
