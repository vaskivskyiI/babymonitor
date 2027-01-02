// Private links to the electronic book, for somebody without an account
// (app/share.py): made, copied and switched off in one window.

Object.assign(I18N.uk, {
  "Share with a link": "Поділитися посиланням",
  "Share": "Поділитися",
  "Whoever has the link can look at the photos and videos, without signing in and without changing anything. Health notes and tracking are not included.":
    "Кожен, хто має посилання, може дивитися фото й відео: без входу й без змін. Записи про здоров'я та облік не показуються.",
  "What to show": "Що показати",
  "The whole story, also what comes later": "Уся історія, також те, що буде далі",
  "For whom": "Для кого",
  "Grandma and grandpa": "Бабуся й дідусь",
  "How long": "Як довго",
  "One month": "Один місяць",
  "One year": "Один рік",
  "Until I switch it off": "Доки не вимкну",
  "Leave out what I left out of the photo book": "Без того, що прибрано з фотокниги",
  "Make a link": "Створити посилання",
  "Links that work now": "Посилання, що діють",
  "Copy": "Копіювати",
  "Copied": "Скопійовано",
  "Open": "Відкрити",
  "Switch off": "Вимкнути",
  "Switch off this link? It stops working at once.": "Вимкнути це посилання? Воно одразу перестане діяти.",
  "The link is switched off": "Посилання вимкнено",
  "The whole story": "Уся історія",
  "until {date}": "до {date}",
  "without an end": "без обмеження",
  "has run out": "термін минув",
  "last opened {date}": "востаннє відкрито {date}",
  "not opened yet": "ще не відкривали",
  "This address only works at home or on this computer. For a link that works elsewhere, open the app at its public address first.":
    "Ця адреса працює лише вдома або на цьому комп'ютері. Щоб посилання діяло деінде, спершу відкрийте застосунок за його загальнодоступною адресою.",
});

const sharing = { part: "", links: [], from: null };

const linkOf = (x) => location.origin + x.path;
// not a name that the grandparents' phone could find
const atHome = () => /^(localhost|127\.|10\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.|\[)|\.(local|lan|home|internal)$|^[^.]+$/.test(location.hostname);

async function openShare(part = "") {
  sharing.part = part || "";
  sharing.from = document.activeElement;
  try {
    sharing.links = await api("/api/shares");
  } catch (err) {
    return failed(err);
  }
  drawShare();
  $("share-modal-backdrop").classList.remove("hidden");
  document.body.classList.add("modal-open");
  $("share-modal-close").focus();
}

function closeShare() {
  $("share-modal-backdrop").classList.add("hidden");
  if ($("ebook").classList.contains("hidden")) document.body.classList.remove("modal-open");
  sharing.from?.focus?.();
}

function drawShare(made) {
  const years = bookYears().filter((y) => y.life != null || !birthIso());
  const parts = [["", t("The whole story, also what comes later")], ...years.reverse().map((y) => [y.v, y.l])];
  if (sharing.part && !parts.some(([v]) => v === sharing.part)) parts.splice(1, 0, [sharing.part, partName(sharing.part)]);
  const day = (iso) => new Date(iso).toLocaleDateString(locale(), { day: "numeric", month: "long", year: "numeric" });
  $("share-modal-title").textContent = t("Share with a link");
  $("share-body").innerHTML = `<p class="field-help">${t("Whoever has the link can look at the photos and videos, without signing in and without changing anything. Health notes and tracking are not included.")}</p>
    ${atHome() ? `<p class="notice">${t("This address only works at home or on this computer. For a link that works elsewhere, open the app at its public address first.")}</p>` : ""}
    <form id="share-form">
      <label>${t("What to show")}<select id="share-part">${parts.map(([v, l]) => `<option value="${v}" ${v === sharing.part ? "selected" : ""}>${esc(l)}</option>`).join("")}</select></label>
      <label>${t("For whom")}<input type="text" id="share-name" maxlength="60" placeholder="${t("Grandma and grandpa")}"></label>
      <label>${t("How long")}<select id="share-days"><option value="31">${t("One month")}</option><option value="366" selected>${t("One year")}</option><option value="">${t("Until I switch it off")}</option></select></label>
      <label class="switch-label"><input type="checkbox" id="share-like" checked> ${t("Leave out what I left out of the photo book")}</label>
      <div class="form-actions"><button type="submit" class="btn">${t("Make a link")}</button></div></form>
    ${sharing.links.length ? `<h3>${t("Links that work now")}</h3><ul class="share-links">${sharing.links.map((x) => `<li class="${x.id === made ? "made" : ""} ${x.over ? "over" : ""}">
        <b>${esc(x.name || (x.part ? partName(x.part) : t("The whole story")))}</b>
        <small>${esc([x.name && (x.part ? partName(x.part) : t("The whole story")), x.over ? t("has run out") : x.until ? fill("until {date}", { date: day(x.until) }) : t("without an end"), x.seen ? fill("last opened {date}", { date: day(x.seen) }) : t("not opened yet")].filter(Boolean).join(" · "))}</small>
        ${x.over ? "" : `<input type="text" readonly value="${esc(linkOf(x))}" aria-label="${t("Share with a link")}">`}
        <div>${x.over ? "" : `<button type="button" class="btn" data-copy="${x.id}">${t(navigator.share ? "Share" : "Copy")}</button><a class="btn secondary" href="${esc(x.path)}" target="_blank" rel="noopener">${t("Open")}</a>`}<button type="button" class="btn secondary" data-stop="${x.id}">${t("Switch off")}</button></div></li>`).join("")}</ul>` : ""}`;
  $("share-form").onsubmit = async (e) => {
    e.preventDefault();
    const button = e.submitter || $("share-form").querySelector("button");
    button.disabled = true;
    try {
      const x = await api("/api/shares", { method: "POST", body: JSON.stringify({ part: $("share-part").value || null, name: $("share-name").value, days: Number($("share-days").value) || null, like_book: $("share-like").checked }) });
      sharing.links = [...sharing.links.filter((y) => !y.over), x];
      drawShare(x.id);
      const made = $("share-body").querySelector(".made");
      made.scrollIntoView({ block: "center" });
      made.querySelector("[data-copy]").focus({ preventScroll: true });
    } catch (err) {
      button.disabled = false;
      failed(err);
    }
  };
  onAll($("share-body"), ".share-links input", (el) => el.select());
  onAll($("share-body"), "[data-copy]", async (b) => {
    const x = sharing.links.find((l) => l.id === b.dataset.copy);
    if (navigator.share) return navigator.share({ url: linkOf(x) }).catch(() => {});
    try {
      await navigator.clipboard.writeText(linkOf(x)); // HTTPS only
      toast(t("Copied"));
    } catch (err) {
      b.closest("li").querySelector("input").select();
    }
  });
  onAll($("share-body"), "[data-stop]", async (b) => {
    const x = sharing.links.find((l) => l.id === b.dataset.stop);
    if (!x.over && !confirm(t("Switch off this link? It stops working at once."))) return;
    try {
      await api(`/api/shares/${x.id}`, { method: "DELETE" });
    } catch (err) {
      return failed(err);
    }
    sharing.links = sharing.links.filter((l) => l !== x);
    drawShare();
    toast(t("The link is switched off"));
  });
}

$("share-modal-close").onclick = closeShare;
$("share-modal-backdrop").addEventListener("click", (e) => e.target === e.currentTarget && closeShare());
window.addEventListener("keydown", (e) => {
  if (e.key !== "Escape" || $("share-modal-backdrop").classList.contains("hidden")) return;
  e.stopImmediatePropagation();
  closeShare();
}, true);

// the book in the app has a button for it
ebook.extra = (part) => (part && canEdit() ? `<button type="button" class="eb-icon" id="eb-share" aria-label="${t("Share with a link")}" title="${t("Share with a link")}"><svg class="ico" aria-hidden="true"><use href="#i-share"/></svg></button>` : "");
ebook.bind = () => $("eb-share") && ($("eb-share").onclick = () => openShare());
