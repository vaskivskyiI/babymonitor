// Settings -> Your data: a complete backup, and putting one back exactly.

Object.assign(I18N.uk, {
  "Include logins, devices and keys": "Додати логіни, пристрої та ключі",
  "For moving the whole server. Keep that file private: it opens the accounts.": "Для перенесення всього сервера. Зберігайте цей файл у таємниці: він відкриває облікові записи.",
  "Backup": "Резервна копія",
  "Restore from a backup…": "Відновити з резервної копії…",
  "Puts everything back exactly as it is in the backup. First you see what is in the file, and you can go back afterwards.": "Повертає все точно так, як у копії. Спершу ви побачите, що є у файлі, а потім зможете повернутися назад.",
  "Add from a backup…": "Додати з резервної копії…",
  "Uploading…": "Завантаження…",
  "Checking every file…": "Перевірка кожного файлу…",
  "In the backup": "У копії",
  "Here now": "Зараз тут",
  "Made": "Створено",
  "A backup or restore is running. Try again in a moment.": "Саме створюється чи відновлюється копія. Спробуйте за мить.",
  "Diary entries": "Записи щоденника",
  "Last entry on": "Останній запис",
  "Photos and videos": "Фото й відео",
  "Moments": "Моменти",
  "Health records": "Записи про здоров’я",
  "{n} files are missing in this backup; their places will stay empty.": "У цій копії бракує файлів: {n}; їхні місця залишаться порожніми.",
  "Everything here is replaced by the backup. What was here is kept for 30 days, and you can go back to it.": "Усе тут буде замінено копією. Те, що було, зберігається 30 днів, і до нього можна повернутися.",
  "The logins come from the backup too: afterwards sign in with a name and password from there.": "Логіни теж будуть із копії: потім увійдіть з іменем і паролем звідти.",
  "Logins and devices stay as they are here.": "Логіни та пристрої залишаться як тут.",
  "Replace everything": "Замінити все",
  "Restoring…": "Відновлення…",
  "Restored ✓": "Відновлено ✓",
  "Before the restore": "Перед відновленням",
  "Go back to this": "Повернутися до цього",
  "Everything is replaced by what was here on {when}. What is here now is kept in turn. Go back?": "Усе буде замінено тим, що було тут {when}. Те, що є зараз, теж збережеться. Повернутися?",
  "Delete this earlier state for good?": "Остаточно видалити цей попередній стан?",
  "entries recorded offline are still waiting to be sent. Connect first, or they will be added to the restored data.": "записів без мережі ще чекають на надсилання. Спершу під’єднайтеся, інакше їх буде додано до відновлених даних.",
});

const RESTORED_KEY = "mc_restored";

const backupHtml = () => `
  <h4 class="data-head">${t("Backup")}</h4>
  <div class="row"><a class="btn secondary" id="backup-link" href="/api/backup" download>${t("Download everything")}</a></div>
  <label class="data-logins"><input type="checkbox" id="backup-logins"> <span>${t("Include logins, devices and keys")}<small>${t("For moving the whole server. Keep that file private: it opens the accounts.")}</small></span></label>
  <div class="push-note">${t("One zip with the database and every photo and video. Keep a copy somewhere other than this server.")}</div>
  <div id="nightly-box"></div>
  <h4 class="data-head">${t("Restore")}</h4>
  <div class="row"><button type="button" class="btn secondary" id="restore-btn">${t("Restore from a backup…")}</button><input type="file" id="restore-input" accept=".zip,.db,.bak" hidden></div>
  <div class="push-note">${t("Puts everything back exactly as it is in the backup. First you see what is in the file, and you can go back afterwards.")}</div>
  <div id="restore-box" role="status"></div>
  <div id="restore-earlier"></div>`;

// With progress, which fetch() can't tell.
function uploadBackup(file, onProgress) {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", "/api/restore");
    xhr.setRequestHeader("X-Requested-With", "MyChild");
    xhr.setRequestHeader("X-Filename", encodeURIComponent(file.name));
    xhr.upload.onprogress = (e) => e.lengthComputable && onProgress(e.loaded / e.total);
    xhr.upload.onload = () => onProgress(1);
    xhr.onerror = () => reject(new Error(t("Could not reach the server.")));
    xhr.onload = () => (xhr.status < 300 ? resolve(JSON.parse(xhr.responseText)) : reject(new Error(errorText(xhr.status, xhr.responseText))));
    xhr.send(file);
  });
}

const stateWhen = (iso) => new Date(iso).toLocaleString(locale(), { day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" });

const dayWithYear = (iso) => new Date(iso).toLocaleDateString(locale(), { day: "numeric", month: "short", year: "numeric" });

const stateLine = (c) => [c.children.join(", "), `${fmtCount(c.events)} ${t("diary entries")}`, `${fmtCount(c.moments)} ${t("moments")}`, `${fmtCount(c.files)} ${t("files")}`].filter(Boolean).map(esc).join(" · ");

async function chooseBackup(file) {
  const box = $("restore-box");
  const button = $("restore-btn");
  button.disabled = true;
  box.innerHTML = `<div class="restore-going"><span>${t("Uploading…")}</span><progress max="1" value="0"></progress></div>`;
  let found;
  try {
    found = await uploadBackup(file, (share) => {
      const bar = box.querySelector("progress");
      if (!bar) return;
      if (share < 1) return void (bar.value = share);
      bar.removeAttribute("value"); // how long the check takes is not known
      box.querySelector("span").textContent = t("Checking every file…");
    });
    await askRestore(found);
  } catch (err) {
    box.innerHTML = "";
    return failed(err);
  } finally {
    button.disabled = false;
    $("restore-input").value = "";
  }
}

// What is in it beside what is here, and whether to go on.
async function askRestore(found) {
  const box = $("restore-box");
  const here = await api("/api/data-summary");
  const c = found.contents;
  const rows = [
    ["Child", c.children.join(", ") || "–", state.children.map((x) => x.name).filter(Boolean).join(", ") || "–"],
    ["Diary entries", fmtCount(c.events), fmtCount(here.events)],
    ["Last entry on", c.last_event ? dayWithYear(`${c.last_event}T12:00`) : "–", here.last_event ? dayWithYear(here.last_event) : "–"],
    ["Moments", fmtCount(c.moments), fmtCount(here.moments)],
    ["Photos and videos", fmtCount(c.files), fmtCount(here.files - here.immich_files)],
    ["Health records", fmtCount(c.health), fmtCount(here.health)],
  ];
  const waiting = queueAll().length;
  box.innerHTML = `<div class="restore-ask">
    <table><thead><tr><td>${found.made ? `${t("Made")} ${esc(stateWhen(found.made))}` : ""}</td><th>${t("In the backup")}</th><th>${t("Here now")}</th></tr></thead>
    <tbody>${rows.map(([l, a, b]) => `<tr><th>${t(l)}</th><td>${esc(a)}</td><td>${esc(b)}</td></tr>`).join("")}</tbody></table>
    ${c.missing_files ? `<p class="restore-warn">⚠ ${fill("{n} files are missing in this backup; their places will stay empty.", { n: c.missing_files })}</p>` : ""}
    ${waiting ? `<p class="restore-warn">⚠ ${waiting} ${t("entries recorded offline are still waiting to be sent. Connect first, or they will be added to the restored data.")}</p>` : ""}
    <p>${t("Everything here is replaced by the backup. What was here is kept for 30 days, and you can go back to it.")}</p>
    <p>${t(found.logins ? "The logins come from the backup too: afterwards sign in with a name and password from there." : "Logins and devices stay as they are here.")}</p>
    <div class="row"><button type="button" class="btn danger" id="restore-go">${t("Replace everything")}</button><button type="button" class="btn secondary" id="restore-no">${t("Cancel")}</button></div>
  </div>`;
  $("restore-go").onclick = () => restoreState(found.id);
  $("restore-no").onclick = () => {
    box.innerHTML = "";
    api(`/api/restore/${found.id}`, { method: "DELETE" }).catch(() => {});
  };
  box.scrollIntoView({ block: "nearest", behavior: "smooth" });
}

async function restoreState(id) {
  const box = $("restore-box");
  document.querySelectorAll("#data-box button").forEach((b) => (b.disabled = true));
  box.innerHTML = `<div class="restore-going"><span>${t("Restoring…")}</span><progress></progress></div>`;
  box.scrollIntoView({ block: "nearest" });
  try {
    await api(`/api/restore/${id}`, { method: "POST" });
  } catch (err) {
    failed(err);
    return loadDataSettings();
  }
  // everything on the page is from before
  sessionStorage.setItem(RESTORED_KEY, "1");
  location.reload();
}

async function loadEarlierStates() {
  const box = $("restore-earlier");
  const states = await api("/api/restore").catch(() => []);
  if (!box.isConnected) return;
  box.innerHTML = states
    .map(
      (s) => `<div class="deleted-row"><span><b>${t("Before the restore")} · ${esc(stateWhen(s.made))}</b><small>${stateLine(s.contents)} · ${fmtBytes(s.bytes)}</small></span>
      <span class="row"><button type="button" class="btn secondary" data-state-back="${s.id}">${t("Go back to this")}</button>
      <button type="button" class="icon-btn" data-state-delete="${s.id}" title="${t("Delete")}" aria-label="${t("Delete")}">${icon("close")}</button></span></div>`
    )
    .join("");
  onAll(box, "[data-state-back]", (b) => {
    const s = states.find((x) => x.id === b.dataset.stateBack);
    if (confirm(fill("Everything is replaced by what was here on {when}. What is here now is kept in turn. Go back?", { when: stateWhen(s.made) }))) restoreState(s.id);
  });
  onAll(box, "[data-state-delete]", async (b) => {
    if (!confirm(t("Delete this earlier state for good?"))) return;
    await api(`/api/restore/${b.dataset.stateDelete}`, { method: "DELETE" }).catch(failed);
    loadEarlierStates();
  });
}

function bindBackup() {
  $("backup-logins").onchange = (e) => ($("backup-link").href = `/api/backup${e.target.checked ? "?logins=true" : ""}`);
  $("restore-btn").onclick = () => $("restore-input").click();
  $("restore-input").onchange = (e) => e.target.files[0] && chooseBackup(e.target.files[0]);
  loadEarlierStates();
  loadNightly();
}

if (sessionStorage.getItem(RESTORED_KEY)) {
  sessionStorage.removeItem(RESTORED_KEY);
  toast("Restored ✓");
}
