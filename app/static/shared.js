// The page behind a private link (app/share.py): the electronic book and
// nothing else of the app. Loaded first; starts once the page is complete.

const I18N = {
  uk: {
    "Year {y}": "{y} рік",
    "Opening the book…": "Відкриваємо книгу…",
    "This link no longer works. Ask for a new one.": "Це посилання більше не діє. Попросіть нове.",
    "The book could not be loaded. Please try again.": "Не вдалося завантажити книгу. Спробуйте ще раз.",
    "Try again": "Спробувати ще раз",
    "Light or dark": "Світла чи темна",
  },
};

const wish = (key, value) => {
  try {
    if (value) localStorage.setItem(key, value);
    return localStorage.getItem(key);
  } catch (e) {
    return null; // storage is off
  }
};
const state = { lang: wish("mc_shared_lang") || (/^uk/i.test((navigator.languages || []).find((l) => /^(uk|en)\b/i.test(l))) ? "uk" : "en") };
document.documentElement.dataset.theme = wish("mc_shared_theme") || (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");

document.addEventListener("DOMContentLoaded", () => {
  const home = location.pathname.replace(/\/$/, "");
  let part = null;
  ebook.guest = true;
  ebook.file = (f, which = "") => `${home}/media/${f.uid}${which && `/${which}`}`;
  ebook.load = async (wanted) => {
    const res = await fetch(`${home}/book${wanted ? `?part=${wanted}` : ""}`);
    if (!res.ok) throw Object.assign(new Error(), { gone: res.status === 404 });
    part = wanted;
    return res.json();
  };
  const say = (text, again) => {
    $("shared-note").textContent = t(text);
    $("shared-again").textContent = t("Try again");
    $("shared-again").hidden = !again;
    $("shared-wait").hidden = false;
  };
  ebook.failed = (err) => {
    $("ebook").classList.add("hidden");
    err.gone ? say("This link no longer works. Ask for a new one.") : say("The book could not be loaded. Please try again.", true);
  };
  ebook.extra = () => `<button type="button" class="eb-icon" id="shared-lang" lang="${state.lang === "uk" ? "en" : "uk"}">${state.lang === "uk" ? "EN" : "УК"}</button><button type="button" class="eb-icon" id="shared-theme" aria-label="${t("Light or dark")}" title="${t("Light or dark")}">◐</button>`;
  ebook.bind = () => {
    document.documentElement.lang = state.lang;
    document.title = ebook.data.name ? fill("{name}'s story", { name: ebook.data.name }) : t("Our story");
    $("shared-wait").hidden = true;
    $("shared-theme").onclick = () => {
      const { dataset } = document.documentElement;
      dataset.theme = wish("mc_shared_theme", dataset.theme === "dark" ? "light" : "dark") || (dataset.theme === "dark" ? "light" : "dark");
    };
    $("shared-lang").onclick = () => {
      state.lang = state.lang === "uk" ? "en" : "uk";
      wish("mc_shared_lang", state.lang);
      const at = $("ebook").scrollTop;
      drawEbook();
      $("ebook").scrollTop = at;
    };
  };
  const open = () => {
    say("Opening the book…");
    openEbook(part);
  };
  $("shared-again").onclick = open;

  // the browser's Back closes the photo, not the page
  const view = $("ebook-view");
  new MutationObserver(() => {
    const opened = !view.classList.contains("hidden");
    if (opened && !history.state?.photo) history.pushState({ photo: true }, "");
    else if (!opened && history.state?.photo) history.back();
  }).observe(view, { attributes: true, attributeFilter: ["class"] });
  addEventListener("popstate", () => view.classList.contains("hidden") || history.state?.photo || closeEbookViewer());
  history.replaceState(null, "");
  open();
});
