// The backups the server makes every night: what they are set to, which there
// are, and a word on Today when one failed.

Object.assign(I18N.uk, {
  "Every night": "Щоночі",
  "The server makes a backup by itself": "Сервер сам робить резервну копію",
  "keep the last": "зберігати останніх",
  "Back up now": "Зробити копію зараз",
  "Backing up…": "Створюємо копію…",
  "Last backup: {when}": "Остання копія: {when}",
  "No backup yet. The first one is made tonight.": "Копій ще немає. Перша буде цієї ночі.",
  "In {folder}, on the same disk. That helps after a mistake, but not if the disk breaks: connect another one (BACKUP_DIR, see the README) or download a backup now and then.": "У {folder}, на тому самому диску. Це допоможе після помилки, але не якщо диск зламається: під'єднайте інший (BACKUP_DIR, див. README) або час від часу завантажуйте копію.",
  "In {folder}, on a disk of its own.": "У {folder}, на окремому диску.",
  "Kept backups": "Збережені копії",
  "{n} files were missing": "бракувало файлів: {n}",
  "Restore…": "Відновити…",
  "The last backup failed": "Остання резервна копія не вдалася",
  "No backup for more than two days": "Понад два дні без резервної копії",
  "See": "Переглянути",
  "The backup folder is not there. Is its disk connected?": "Теки для копій немає. Чи під'єднано її диск?",
  "Not enough free space for the backup": "Для копії бракує вільного місця",
  "The database is damaged": "Базу даних пошкоджено",
  "The copy differs from the original. The backup disk may be failing.": "Копія відрізняється від оригіналу. Можливо, диск для копій виходить з ладу.",
});

const nightly = { checked: 0, timer: 0 };

function nightlyHtml(n) {
  const options = (from, to, now, text) => Array.from({ length: to - from + 1 }, (_, i) => from + i).concat(now > to ? [now] : []).map((v) => `<option value="${v}" ${v === now ? "selected" : ""}>${text(v)}</option>`).join("");
  const word = n.running
    ? `<div class="restore-going"><span>${t("Backing up…")}</span><progress></progress></div>`
    : n.error
      ? `<p class="restore-warn">⚠ ${t("The last backup failed")}: ${esc(t(n.error))}</p>`
      : "";
  return `<h4 class="data-head">${t("Every night")}</h4>
    <label class="data-logins"><input type="checkbox" id="nightly-on" ${n.enabled ? "checked" : ""}> <span>${t("The server makes a backup by itself")}<small>${n.last_ok ? fill("Last backup: {when}", { when: esc(stateWhen(n.last_ok)) }) : t("No backup yet. The first one is made tonight.")}</small></span></label>
    ${word}
    <div class="row nightly-set ${n.enabled ? "" : "hidden"}">
      <label>${t("at")} <select id="nightly-hour">${options(0, 23, n.hour, (h) => `${String(h).padStart(2, "0")}:00`)}</select></label>
      <label>${t("keep the last")} <select id="nightly-keep">${options(1, 30, n.keep, String)}</select></label>
      <button type="button" class="btn secondary" id="nightly-run" ${n.running ? "disabled" : ""}>${t("Back up now")}</button></div>
    <div class="push-note">${fill(n.same_disk ? "In {folder}, on the same disk. That helps after a mistake, but not if the disk breaks: connect another one (BACKUP_DIR, see the README) or download a backup now and then." : "In {folder}, on a disk of its own.", { folder: esc(n.folder) })}</div>
    ${
      n.copies.length
        ? `<details class="push-log" id="nightly-copies"><summary>${t("Kept backups")} (${n.copies.length})</summary>${n.copies
            .map(
              (c) => `<div class="deleted-row"><span><b>${esc(dayWithYear(`${c.date}T12:00`))}</b><small>${c.contents ? stateLine(c.contents) : ""}${c.contents?.missing_files ? ` · ${fill("{n} files were missing", { n: c.contents.missing_files })}` : ""}</small></span>
              <button type="button" class="btn secondary" data-nightly="${esc(c.name)}">${t("Restore…")}</button></div>`
            )
            .join("")}</details>`
        : ""
    }`;
}

async function loadNightly() {
  clearTimeout(nightly.timer);
  const box = $("nightly-box");
  if (!box) return;
  const n = await api("/api/nightly").catch(() => null);
  if (!n || !box.isConnected) return;
  const open = $("nightly-copies")?.open;
  box.innerHTML = nightlyHtml(n);
  if (open && $("nightly-copies")) $("nightly-copies").open = true;
  showBackupWarning(n);
  const save = async () => {
    try {
      await api("/api/nightly", { method: "PUT", body: JSON.stringify({ enabled: $("nightly-on").checked, keep: Number($("nightly-keep").value), hour: Number($("nightly-hour").value) }) });
    } catch (err) {
      failed(err);
    }
    loadNightly();
  };
  for (const id of ["nightly-on", "nightly-hour", "nightly-keep"]) $(id).onchange = save;
  $("nightly-run").onclick = async () => {
    await api("/api/nightly/run", { method: "POST" }).catch(failed);
    loadNightly();
  };
  onAll(box, "[data-nightly]", async (b) => {
    b.disabled = true;
    b.textContent = t("Checking every file…");
    try {
      await askRestore(await api(`/api/nightly/${b.dataset.nightly}/prepare`, { method: "POST" }));
    } catch (err) {
      failed(err);
    }
    b.disabled = false;
    b.textContent = t("Restore…");
  });
  if (n.running) nightly.timer = setTimeout(loadNightly, 2000);
}

function showBackupWarning(n) {
  setHtml($("backup-warning"), n.warn ? `<button type="button" class="backup-warning" id="backup-see"><span>⚠ <b>${t(n.error ? "The last backup failed" : "No backup for more than two days")}</b>${n.error ? `<small>${esc(t(n.error))}</small>` : ""}</span><span>${t("See")} ›</span></button>` : "");
}

$("backup-warning").addEventListener("click", async () => {
  showTab("settings");
  for (let i = 0; i < 30 && !$("nightly-box")?.firstChild; i++) await new Promise((r) => setTimeout(r, 100));
  $("nightly-box")?.scrollIntoView({ block: "center" });
});

// With the Today page, but not every time it is drawn.
async function checkBackups() {
  if (state.me?.role !== "admin" || Date.now() - nightly.checked < 30 * 60000) return;
  nightly.checked = Date.now();
  const n = await api("/api/nightly").catch(() => null);
  if (n) showBackupWarning(n);
}
