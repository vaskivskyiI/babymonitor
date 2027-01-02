// Words, days and ages: what both the app and the page behind a private link
// (shared.html) need. Uses `state.lang` and `I18N` of whichever loaded it.

function t(str) {
  if (str == null) return str;
  const dict = I18N[state.lang];
  return (dict && dict[str]) ?? str;
}

function esc(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
}

const fill = (text, values) => t(text).replace(/\{(\w+)\}/g, (_, k) => values[k]);
const inLang = (x) => x[state.lang] || x.en;

const $ = (id) => document.getElementById(id);

// ---------- dates & ages ----------
// Moments are dated by plain calendar days ("2026-05-03"), parsed as local.

const locale = () => (state.lang === "uk" ? "uk-UA" : undefined);
const parseDay = (iso) => {
  const [y, m, d] = iso.split("-").map(Number);
  return new Date(y, m - 1, d);
};
const isoDay = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
const todayIso = () => isoDay(new Date());

function plural(n, one, few, many) {
  if (state.lang !== "uk") return `${n} ${one}${n === 1 ? "" : "s"}`;
  const form = new Intl.PluralRules("uk").select(n);
  return `${n} ${form === "one" ? one : form === "few" ? few : many}`;
}
const nYears = (n) => (state.lang === "uk" ? plural(n, "рік", "роки", "років") : plural(n, "year"));
const nMonths = (n) => (state.lang === "uk" ? plural(n, "місяць", "місяці", "місяців") : plural(n, "month"));
const nWeeks = (n) => (state.lang === "uk" ? plural(n, "тиждень", "тижні", "тижнів") : plural(n, "week"));
const nMoments = (n) => (state.lang === "uk" ? plural(n, "момент", "моменти", "моментів") : plural(n, "moment"));
const nFiles = (n) => (state.lang === "uk" ? plural(n, "файл", "файли", "файлів") : plural(n, "file"));
const nDays = (n) => (state.lang === "uk" ? plural(n, "день", "дні", "днів") : plural(n, "day"));

// Completed months and the days left over, like the server's age_in_months().
function ageParts(birthIso, onIso) {
  const b = parseDay(birthIso);
  const d = parseDay(onIso);
  const anniversary = (n) => {
    const last = new Date(b.getFullYear(), b.getMonth() + n + 1, 0).getDate();
    return new Date(b.getFullYear(), b.getMonth() + n, Math.min(b.getDate(), last));
  };
  let months = (d.getFullYear() - b.getFullYear()) * 12 + d.getMonth() - b.getMonth();
  if (anniversary(months) > d) months -= 1;
  return { months, days: Math.round((d - anniversary(months)) / 86400000), total: Math.round((d - b) / 86400000) };
}

function monthsText(months) {
  const y = Math.floor(months / 12);
  const m = months % 12;
  if (months < 24 || !y) return nMonths(months);
  return m ? `${nYears(y)} ${nMonths(m)}` : nYears(y);
}

function ageText(birthIso, onIso, precision = "day") {
  if (!birthIso || precision === "year" || precision === "unknown") return "";
  const a = ageParts(birthIso, onIso);
  if (a.total < 0) return "";
  if (precision === "month") return a.months ? monthsText(a.months) : "";
  if (a.total < 14) return nDays(a.total);
  if (a.months < 2) return nWeeks(Math.floor(a.total / 7));
  return monthsText(a.months);
}

function dateText(m) {
  if (m.date_precision === "unknown") return t("date unknown");
  const d = parseDay(m.date);
  if (m.date_precision === "year") return String(d.getFullYear());
  if (m.date_precision === "month") return d.toLocaleDateString(locale(), { month: "long", year: "numeric" });
  return d.toLocaleDateString(locale(), { day: "numeric", month: "long", year: "numeric" }) + (m.time ? `, ${m.time}` : "");
}

const YEAR_NAMES = {
  en: ["first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth", "ninth", "tenth"],
  uk: ["Перший", "Другий", "Третій", "Четвертий", "П'ятий", "Шостий", "Сьомий", "Восьмий", "Дев'ятий", "Десятий"],
};
// The n-th year of life, from 0.
function yearName(n) {
  const uk = state.lang === "uk";
  const name = YEAR_NAMES[uk ? "uk" : "en"][n];
  const end = n % 10 === 0 && n % 100 !== 10 ? "st" : n % 10 === 1 && n % 100 !== 11 ? "nd" : n % 10 === 2 && n % 100 !== 12 ? "rd" : "th"; // n + 1 is the number
  return uk ? `${name || `${n + 1}-й`} рік` : `The ${name || `${n + 1}${end}`} year`;
}
