// Sign-in, the signed-in person's account, and the household's logins.
// Loaded last: it finds out who is using the app and then starts it.

Object.assign(I18N.uk, {
  "Welcome back": "З поверненням",
  "Sign in to open your child's story.": "Увійдіть, щоб відкрити історію вашої дитини.",
  "Create the first account": "Створіть перший обліковий запис",
  "From now on MyChild opens only for people with a login. You will be the admin and can add the rest of the family in Settings.":
    "Відтепер MyChild відкривається лише тим, хто має логін. Ви будете адміністратором і зможете додати решту родини в налаштуваннях.",
  "Your name": "Ваше ім'я",
  "If you already log entries under a name, use the same one.": "Якщо ви вже робили записи під якимось ім'ям, вкажіть те саме.",
  "Username": "Логін",
  "Password": "Пароль",
  "Sign in": "Увійти",
  "Create account": "Створити",
  "Show password": "Показати пароль",
  "Forgot it? An admin can set a new one in Settings.": "Забули? Адміністратор може задати новий у налаштуваннях.",
  "Could not reach the server.": "Не вдалося з'єднатися із сервером.",
  "Try again": "Спробувати ще",
  "At least 8 characters": "Щонайменше 8 символів",
  "My account": "Мій обліковий запис",
  "Sign out": "Вийти",
  "Change password": "Змінити пароль",
  "Current password": "Поточний пароль",
  "New password": "Новий пароль",
  "Password changed. Your other devices were signed out.": "Пароль змінено. Інші ваші пристрої відключено.",
  "Signed-in devices": "Пристрої, де ви ввійшли",
  "this device": "цей пристрій",
  "last used": "востаннє",
  "API keys": "Ключі API",
  "For Home Assistant and scripts. A key can read and record, but not manage accounts.":
    "Для Home Assistant і скриптів. Ключ дає змогу читати й записувати, але не керувати обліковими записами.",
  "Name, e.g. Home Assistant": "Назва, напр. Home Assistant",
  "Create key": "Створити ключ",
  "Copy it now - it won't be shown again:": "Скопіюйте зараз — більше він не показуватиметься:",
  "Copy": "Копіювати",
  "Copied": "Скопійовано",
  "Revoke": "Відкликати",
  "admin": "адміністратор",
  "member": "учасник",
  "viewer": "глядач",
  "Can do": "Права",
  "Admin - everything, incl. logins and backup": "Адміністратор — усе, зокрема логіни й копії",
  "Member - records and edits": "Учасник — записує й редагує",
  "Viewer - looks, changes nothing": "Глядач — лише дивиться",
  "+ Add login": "+ Додати логін",
  "no login": "без логіна",
  "Login": "Логін",
  "Set a new password": "Задати новий пароль",
  "Remove login": "Прибрати логін",
  "Remove the login of {x}? Everything they recorded stays.": "Прибрати логін {x}? Усі записи залишаться.",
  "Login created. Tell them the username and password.": "Логін створено. Передайте логін і пароль.",
  "They were signed out everywhere.": "Усі пристрої цієї людини відключено.",
  "Show older": "Показати старіші",
  // answers from the server
  "Wrong username or password": "Неправильний логін або пароль",
  "Please sign in": "Увійдіть, будь ласка",
  "This username is taken": "Цей логін уже зайнятий",
  "There must be at least one admin": "Має бути щонайменше один адміністратор",
  "The current password is wrong": "Поточний пароль неправильний",
  "The password needs at least 8 characters": "Пароль має містити щонайменше 8 символів",
  "The username needs 2 to 40 characters, without spaces": "Логін: від 2 до 40 символів, без пробілів",
  "This account can look but not change anything": "Цей обліковий запис може лише переглядати",
  "This person has a login - an admin has to remove that first": "Ця людина має логін — спершу його має прибрати адміністратор",
  "An account already exists - please sign in": "Обліковий запис уже існує — увійдіть",
});

const ROLE_OPTIONS = [
  ["member", "Member - records and edits"],
  ["viewer", "Viewer - looks, changes nothing"],
  ["admin", "Admin - everything, incl. logins and backup"],
];
const roleSelect = (current) =>
  `<select class="role-select" aria-label="${t("Can do")}">${ROLE_OPTIONS.map(([v, l]) => `<option value="${v}" ${v === current ? "selected" : ""}>${t(l)}</option>`).join("")}</select>`;

// ---------- sign-in screen ----------

let appStarted = false;

async function checkSignIn() {
  let s;
  try {
    s = await api("/api/auth/state");
  } catch (err) {
    $("auth-screen").innerHTML = `<div class="auth-card"><h1>MyChild</h1><p>${t("Could not reach the server.")}</p><button type="button" class="btn">${t("Try again")}</button></div>`;
    $("auth-screen").querySelector("button").onclick = checkSignIn;
    return;
  }
  if (s.me) enter(s.me);
  else showSignIn(s.setup_needed);
}

function enter(me) {
  // someone else's screen contents must not linger under a new sign-in
  if (appStarted && me.id !== state.me.id) return location.reload();
  state.me = me;
  document.body.classList.toggle("viewer", me.role === "viewer");
  document.body.classList.remove("signed-out");
  $("auth-screen").innerHTML = "";
  if (appStarted) return loadTab(state.tab); // the session had ended; carry on, drafts included
  appStarted = true;
  startApp()
    .then(() => location.hash.length > 1 && state.tab === "dashboard" && showTab(location.hash.slice(1)))
    .catch((err) => toast("Error: " + err.message));
}

// Called on any 401: signed out elsewhere, password reset, expired.
function sessionEnded() {
  if (!document.body.classList.contains("signed-out")) showSignIn(false);
}

function showSignIn(setup) {
  document.body.classList.add("signed-out");
  const draw = () => {
    $("auth-screen").innerHTML = `<form class="auth-card">
      <img src="${themedFile("/static/icon.svg")}" alt="">
      <h1>${t(setup ? "Create the first account" : "Welcome back")}</h1>
      <p>${t(setup ? "From now on MyChild opens only for people with a login. You will be the admin and can add the rest of the family in Settings." : "Sign in to open your child's story.")}</p>
      ${
        setup
          ? `<div class="field"><label for="au-name">${t("Your name")}</label><input type="text" id="au-name" autocomplete="name" maxlength="64" required>
             <div class="field-help">${t("If you already log entries under a name, use the same one.")}</div></div>`
          : ""
      }
      <div class="field"><label for="au-user">${t("Username")}</label><input type="text" id="au-user" autocomplete="username" autocapitalize="none" spellcheck="false" maxlength="40" required></div>
      <div class="field"><label for="au-pass">${t("Password")}</label><input type="password" id="au-pass" autocomplete="${setup ? "new-password" : "current-password"}" maxlength="200" ${setup ? 'minlength="8"' : ""} required>
        ${setup ? `<div class="field-help">${t("At least 8 characters")}</div>` : ""}</div>
      <label class="switch-label"><input type="checkbox" id="au-show"> ${t("Show password")}</label>
      <div class="auth-error" role="alert"></div>
      <button type="submit" class="btn">${t(setup ? "Create account" : "Sign in")}</button>
      <div class="auth-foot"><span>${setup ? "" : t("Forgot it? An admin can set a new one in Settings.")}</span>
        <button type="button" class="link-btn" id="au-lang">${state.lang === "uk" ? "English" : "Українська"}</button></div>
    </form>`;
    const form = $("auth-screen").querySelector("form");
    $("au-show").onchange = (e) => ($("au-pass").type = e.target.checked ? "text" : "password");
    $("au-lang").onclick = () => {
      state.lang = state.lang === "uk" ? "en" : "uk";
      setCookie("bm_lang", state.lang);
      document.documentElement.lang = state.lang;
      $("lang-switcher").value = state.lang;
      applyStaticTranslations();
      draw();
    };
    form.onsubmit = async (e) => {
      e.preventDefault();
      const button = form.querySelector("[type=submit]");
      const error = form.querySelector(".auth-error");
      button.disabled = true;
      error.textContent = "";
      try {
        const body = { username: $("au-user").value, password: $("au-pass").value };
        if (setup) body.name = $("au-name").value;
        enter(await api(`/api/auth/${setup ? "setup" : "login"}`, { method: "POST", body: JSON.stringify(body) }));
      } catch (err) {
        error.textContent = err.message;
        button.disabled = false;
      }
    };
    form.querySelector("input").focus();
  };
  draw();
}

// ---------- Settings: my account ----------

Object.assign(I18N.uk, {
  "Calendar on your phone": "Календар на телефоні",
  "Calendar link": "Посилання на календар",
  "created": "створено",
  "Create link": "Створити посилання",
  "Open in calendar app": "Відкрити в календарі",
  "A link that your calendar app subscribes to: planned vaccinations and visits of all children, birthdays, the months of the first year, first holidays and your traditions appear there and stay up to date. Whoever has the link can see them, without your questions and notes.":
    "Посилання, на яке підписується застосунок календаря: там з'являються й оновлюються заплановані щеплення та візити всіх дітей, дні народження, місяці першого року, перші свята й ваші традиції. Хто має посилання, той бачить їх, але без ваших запитань і нотаток.",
  "Only vaccinations and visits": "Лише щеплення та візити",
  "iPhone and Mac: the first button. Android: add it in an app that supports subscriptions, such as ICSx5. Google Calendar fetches it from the internet, so it works only if this address can be reached from outside your home.": "iPhone і Mac: перша кнопка. Android: додайте його в застосунку, що підтримує підписки, напр. ICSx5. Google Календар завантажує його з інтернету, тож це працює, лише якщо адреса доступна ззовні.",
});

async function copyFrom(text, button, shown) {
  try {
    await navigator.clipboard.writeText(text); // HTTPS only
    button.textContent = t("Copied");
  } catch (err) {
    getSelection().selectAllChildren(shown); // one tap away from copying
  }
}

async function loadAccountSettings() {
  const box = $("account-box");
  let tokens;
  try {
    tokens = await api("/api/auth/tokens");
  } catch (err) {
    return failed(err);
  }
  const when = (iso) => new Date(iso).toLocaleDateString(locale(), { day: "numeric", month: "short", year: "numeric" });
  const row = (x) => `<div class="token-row"><div>${esc(x.name)}${x.current ? ` <b>(${t("this device")})</b>` : ""}<small>${t("last used")} ${when(x.last_used_at)}</small></div>
    ${x.current ? "" : `<button type="button" class="btn secondary" data-revoke="${x.id}">${t(x.kind === "key" ? "Revoke" : "Sign out")}</button>`}</div>`;
  const sessions = tokens.filter((x) => x.kind === "session");
  const keys = tokens.filter((x) => x.kind === "key");
  const calendars = tokens.filter((x) => x.kind === "calendar");
  const open = new Set([...box.querySelectorAll("details[open]")].map((d) => d.dataset.part));
  const details = (part, title, inner) => `<details data-part="${part}" ${open.has(part) ? "open" : ""}><summary>${title}</summary>${inner}</details>`;
  box.innerHTML = `
    <div class="token-row" style="border:0"><div><strong>${esc(state.me.name)}</strong><small>${esc(state.me.username)} · ${t(state.me.role)}</small></div>
      <button type="button" class="btn secondary" id="sign-out-btn">${t("Sign out")}</button></div>
    ${details(
      "password",
      t("Change password"),
      `<form class="account-form" id="password-form">
        <input type="text" autocomplete="username" value="${esc(state.me.username)}" hidden>
        <label>${t("Current password")}<input type="password" name="current" autocomplete="current-password" maxlength="200" required></label>
        <label>${t("New password")} · ${t("At least 8 characters")}<input type="password" name="new" autocomplete="new-password" minlength="8" maxlength="200" required></label>
        <button type="submit" class="btn">${t("Change password")}</button></form>`
    )}
    ${details("devices", `${t("Signed-in devices")} (${sessions.length})`, sessions.map(row).join(""))}
    ${details(
      "calendar",
      `${t("Calendar on your phone")} (${calendars.length})`,
      `<div class="push-note">${t("A link that your calendar app subscribes to: planned vaccinations and visits of all children, birthdays, the months of the first year, first holidays and your traditions appear there and stay up to date. Whoever has the link can see them, without your questions and notes.")}</div>${calendars
        .map((x) => `<div class="token-row"><div>${t("Calendar link")}<small>${t("created")} ${when(x.created_at)} · ${t("last used")} ${when(x.last_used_at)}</small></div><button type="button" class="btn secondary" data-revoke="${x.id}">${t("Revoke")}</button></div>`)
        .join("")}<label class="switch-label"><input type="checkbox" id="calendar-health"> ${t("Only vaccinations and visits")}</label><button type="button" class="btn secondary" id="calendar-link">${t("Create link")}</button><div id="new-calendar"></div>`
    )}
    ${details(
      "keys",
      `${t("API keys")} (${keys.length})`,
      `<div class="push-note">${t("For Home Assistant and scripts. A key can read and record, but not manage accounts.")}</div>${keys.map(row).join("")}
       <form class="row" id="key-form"><input type="text" name="name" maxlength="60" required placeholder="${t("Name, e.g. Home Assistant")}" aria-label="${t("Name")}">
       <button type="submit" class="btn secondary">${t("Create key")}</button></form><div id="new-key"></div>`
    )}`;
  $("sign-out-btn").onclick = async () => {
    try {
      await api("/api/auth/logout", { method: "POST" });
      forgetKept();
      location.replace(location.pathname);
    } catch (err) {
      failed(err);
    }
  };
  onAll(box, "[data-revoke]", async (b) => {
    try {
      await api(`/api/auth/tokens/${b.dataset.revoke}`, { method: "DELETE" });
      loadAccountSettings();
    } catch (err) {
      failed(err);
    }
  });
  $("password-form").onsubmit = async (e) => {
    e.preventDefault();
    const f = e.target.elements;
    try {
      await api("/api/auth/password", { method: "POST", body: JSON.stringify({ current: f.current.value, new: f.new.value }) });
      box.querySelector("[data-part=password]").open = false;
      toast(t("Password changed. Your other devices were signed out."));
      loadAccountSettings();
    } catch (err) {
      failed(err);
    }
  };
  $("calendar-link").onclick = async () => {
    const only = $("calendar-health").checked ? "&only=health" : "";
    try {
      const { path } = await api("/api/auth/calendar", { method: "POST" });
      await loadAccountSettings();
      const url = `${location.origin}${path}?lang=${state.lang}${only}`;
      $("new-calendar").innerHTML = `<div class="new-key">${t("Copy it now - it won't be shown again:")}<code>${esc(url)}</code>
        <div class="row"><a class="btn" href="${esc(url.replace(/^https?:/, "webcal:"))}">${t("Open in calendar app")}</a><button type="button" class="btn secondary">${t("Copy")}</button></div></div>
        <div class="push-note">${t("iPhone and Mac: the first button. Android: add it in an app that supports subscriptions, such as ICSx5. Google Calendar fetches it from the internet, so it works only if this address can be reached from outside your home.")}</div>`;
      $("new-calendar").querySelector("button").onclick = (ev) => copyFrom(url, ev.target, $("new-calendar").querySelector("code"));
    } catch (err) {
      failed(err);
    }
  };
  $("key-form").onsubmit = async (e) => {
    e.preventDefault();
    try {
      const made = await api("/api/auth/keys", { method: "POST", body: JSON.stringify({ name: e.target.elements.name.value }) });
      await loadAccountSettings();
      $("new-key").innerHTML = `<div class="new-key">${t("Copy it now - it won't be shown again:")}<code>${esc(made.key)}</code><button type="button" class="btn secondary">${t("Copy")}</button></div>`;
      $("new-key").querySelector("button").onclick = (ev) => copyFrom(made.key, ev.target, $("new-key").querySelector("code"));
    } catch (err) {
      failed(err);
    }
  };
}

// ---------- Settings: people and their logins ----------

async function loadPeopleSettings() {
  const box = $("people-manager");
  const isAdmin = state.me.role === "admin";
  let accounts = [];
  try {
    if (isAdmin) accounts = await api("/api/auth/accounts");
  } catch (err) {
    failed(err);
  }
  const run = async (fn, done) => {
    try {
      await fn();
      await loadPeople();
      await loadPeopleSettings();
      if (done) toast(t(done));
    } catch (err) {
      failed(err);
    }
  };
  box.innerHTML = "";
  state.people.forEach((p) => {
    const acc = accounts.find((a) => a.person_id === p.id);
    const mine = p.id === state.me.person_id;
    const row = document.createElement("div");
    row.className = "person-row";
    row.innerHTML = `
      <input type="text" class="person-name-input" maxlength="64" aria-label="${t("Name")}" value="${esc(p.name)}">
      ${acc || mine ? "" : `<button type="button" class="icon-btn person-delete-btn" title="${t("Delete")}" aria-label="${t("Delete")}">${icon("trash")}</button>`}
      ${
        !isAdmin
          ? ""
          : acc
            ? `<details class="person-login"><summary>${esc(acc.username)} · ${t(acc.role)}</summary><div class="account-form">
                <label>${t("Can do")}${roleSelect(acc.role)}</label>
                ${
                  mine
                    ? ""
                    : `<form class="account-form reset-form"><label>${t("Set a new password")} · ${t("At least 8 characters")}<input type="text" name="password" autocomplete="off" minlength="8" maxlength="200" required></label>
                       <button type="submit" class="btn secondary">${t("Save")}</button></form>
                       <button type="button" class="btn danger remove-login">${t("Remove login")}</button>`
                }</div></details>`
            : `<details class="person-login"><summary>${t("+ Add login")}</summary><form class="account-form add-login">
                <label>${t("Username")}<input type="text" name="username" autocomplete="off" autocapitalize="none" spellcheck="false" maxlength="40" required></label>
                <label>${t("Password")} · ${t("At least 8 characters")}<input type="text" name="password" autocomplete="off" minlength="8" maxlength="200" required></label>
                <label>${t("Can do")}${roleSelect("member")}</label>
                <button type="submit" class="btn">${t("Create account")}</button></form></details>`
      }`;
    const input = row.querySelector(".person-name-input");
    input.addEventListener("change", () => {
      const name = input.value.trim();
      if (!name) return void (input.value = p.name);
      run(() => api(`/api/people/${p.id}`, { method: "PUT", body: JSON.stringify({ name }) }));
    });
    row.querySelector(".person-delete-btn")?.addEventListener("click", () => {
      if (confirm(`${t("Delete")} "${p.name}"? ${t("Their logged events stay, just unassigned.")}`)) run(() => api(`/api/people/${p.id}`, { method: "DELETE" }));
    });
    row.querySelector(".add-login")?.addEventListener("submit", (e) => {
      e.preventDefault();
      const f = e.target.elements;
      const body = { person_id: p.id, username: f.username.value, password: f.password.value, role: e.target.querySelector(".role-select").value };
      run(() => api("/api/auth/accounts", { method: "POST", body: JSON.stringify(body) }), "Login created. Tell them the username and password.");
    });
    if (acc) {
      const put = (body) => api(`/api/auth/accounts/${acc.id}`, { method: "PUT", body: JSON.stringify(body) });
      const role = row.querySelector(".role-select");
      role.addEventListener("change", async () => {
        try {
          await put({ role: role.value });
          if (mine) return location.reload(); // own rights changed
          await loadPeopleSettings();
        } catch (err) {
          role.value = acc.role;
          failed(err);
        }
      });
      row.querySelector(".reset-form")?.addEventListener("submit", (e) => {
        e.preventDefault();
        run(() => put({ password: e.target.elements.password.value }), "They were signed out everywhere.");
      });
      row.querySelector(".remove-login")?.addEventListener("click", () => {
        if (confirm(t("Remove the login of {x}? Everything they recorded stays.").replace("{x}", p.name))) run(() => api(`/api/auth/accounts/${acc.id}`, { method: "DELETE" }));
      });
    }
    box.appendChild(row);
  });
  const add = document.createElement("form");
  add.className = "row";
  add.innerHTML = `<input type="text" name="name" maxlength="64" required placeholder="${t("Add person")}" aria-label="${t("Add person")}"><button type="submit" class="btn secondary">${t("+ Add")}</button>`;
  add.onsubmit = (e) => {
    e.preventDefault();
    run(() => api("/api/people", { method: "POST", body: JSON.stringify({ name: add.elements.name.value.trim() }) }));
  };
  box.appendChild(add);
}

applyStaticTranslations();
checkSignIn();
