// Which probiotic (or vitamin D) it was and how much of it, what it contains,
// and merging a kind of one's own into another. See app/products.py and
// app/merge_kinds.py.

Object.assign(I18N.uk, {
  "Products and amounts": "Препарати й кількість",
  "Which one you give, and how much of it. After a switch the old one stays in the history.": "Що саме ви даєте і скільки. Після заміни попередній залишається в історії.",
  "No products yet.": "Препаратів ще немає.",
  "+ Add a product": "+ Додати препарат",
  "Add a product": "Додати препарат", "Change the product": "Змінити препарат",
  "given now": "даємо зараз",
  "contains {x}": "містить: {x}",
  "Mark past entries": "Позначити минулі записи",
  "Entries without a product: {n}": "Записів без препарату: {n}",
  "Usual amount": "Звичайна кількість", "Unit": "Одиниця",
  "drops": "крапель", "tablets": "таблеток", "capsules": "капсул", "sachets": "саше", "puffs": "впорскувань",
  "It also contains": "Також містить",
  "Giving it then counts as that too, marked with where it comes from. This goes for past entries as well.": "Тоді він зараховується й туди, з позначкою, звідки. Це стосується і минулих записів.",
  "We give it now": "Даємо його зараз",
  "Instead of what we gave before": "Замість того, що давали досі",
  "A new amount counts from now on. Past entries keep theirs.": "Нова кількість діятиме відтепер. Минулі записи залишать свою.",
  "Delete this product": "Видалити цей препарат",
  "Which one was it in the past? Leave a day empty for “from the beginning” or “until now”.": "Що саме ви давали раніше? Порожній день означає «від початку» або «дотепер».",
  "From": "Від", "Until (that day too)": "До (включно)",
  "Also entries that already name another product": "Також записи, де вже вказано інший препарат",
  "Mark": "Позначити",
  "Entries marked: {n}": "Позначено записів: {n}",
  "No entries to mark in that time": "За цей час немає записів, які треба позначити",
  "Enter a name": "Введіть назву",
  "There is one with this name already": "Такий уже є",
  "There are entries with it. Take it out of use instead": "З ним уже є записи. Краще просто зніміть позначку, що даєте його",
  "The end is before the start": "Кінець раніше за початок",
  "Comes from {x}: change it there": "Це з «{x}»: змініть там",
  // merging
  "Merge into another kind": "Об'єднати з іншим видом",
  "All entries of {x} move to the kind you choose, for every child, and {x} goes away. What the other kind has no field for is kept in the notes. This can't be undone.": "Усі записи «{x}» перейдуть до вибраного виду, для кожної дитини, а «{x}» зникне. Те, для чого там немає поля, збережеться в нотатках. Скасувати це не можна.",
  "Merge into": "Об'єднати з",
  "built-in": "вбудований",
  "Merge now": "Об'єднати",
  "Merged. Entries moved: {n}": "Об'єднано. Перенесено записів: {n}",
  "These two are recorded too differently": "Ці два види записуються надто по-різному",
});

const PRODUCT_UNITS = ["drops", "ml", "tablets", "capsules", "sachets", "puffs"];
const prod = { kind: null, items: [], unmarked: null };
const productError = (err) => toast(t("Error: ") + t(err.message));
const shortNumber = (n) => n.toLocaleString(locale(), { maximumFractionDigits: 2 });
const productDay = (iso) => parseDay(iso).toLocaleDateString(locale(), { day: "numeric", month: "short", year: iso.slice(0, 4) === todayIso().slice(0, 4) ? undefined : "numeric" });
const productAmount = (p) => (p.amount ? `${shortNumber(p.amount)} ${t(p.unit)}` : "");

// ---------- the list ----------

async function openProducts(kind) {
  try {
    Object.assign(prod, { kind, ...(await api(`/api/products/${kind}`)) });
  } catch (err) {
    return productError(err);
  }
  const label = (key) => t(choreType(key)?.label || key);
  const row = (p) => {
    const contains = p.contains.length ? fill("contains {x}", { x: p.contains.map(label).join(", ") }) : "";
    const span = p.records ? `${fill("entries: {n}", { n: p.records })}, ${productDay(p.first)} – ${productDay(p.last)}` : "";
    return `<div class="kind-row product-row"><span class="kind-what"><b>${esc(p.name)}${p.in_use ? ` <span class="custom-pill">${t("given now")}</span>` : ""}</b><small>${esc([productAmount(p), contains].filter(Boolean).join(" · "))}</small><small>${esc(span)}</small></span>
      <span class="product-btns"><button type="button" class="btn secondary" data-product-edit="${p.id}">${t("Edit")}</button><button type="button" class="link-btn" data-product-past="${p.id}">${t("Mark past entries")}</button></span></div>`;
  };
  openSheet(
    "Products and amounts",
    `<p class="field-help"><b>${esc(label(kind))}.</b> ${t("Which one you give, and how much of it. After a switch the old one stays in the history.")}</p>
    ${prod.items.map(row).join("") || `<p class="muted-note">${t("No products yet.")}</p>`}
    ${prod.items.length && prod.unmarked.records ? `<p class="field-help">${esc(fill("Entries without a product: {n}", { n: prod.unmarked.records }))} (${productDay(prod.unmarked.first)} – ${productDay(prod.unmarked.last)})</p>` : ""}
    <button type="button" class="btn" data-product-edit="">${t("+ Add a product")}</button>`
  );
}

function openProduct(p) {
  const others = prod.items.some((x) => x.in_use && x.id !== p?.id);
  // the built-in kinds with products, and the simple ones of one's own
  const fits = (ct) => ct.key !== prod.kind && ((ct.is_builtin && ct.products) || (!ct.is_builtin && ct.per_child && !ct.has_start_end));
  const kinds = state.knownTypes.filter((ct) => fits(ct) || p?.contains.includes(ct.key));
  openSheet(
    p ? "Change the product" : "Add a product",
    `<form class="product-form" data-product-form="${p?.id || ""}">
      <div class="field"><label for="p-name">${t("Name")}</label><input type="text" id="p-name" maxlength="80" required autocomplete="off" value="${esc(p?.name || "")}"></div>
      <div class="product-two"><div class="field"><label for="p-amount">${t("Usual amount")}</label><input type="number" id="p-amount" step="any" min="0" inputmode="decimal" value="${p?.amount ?? ""}"></div>
      <div class="field"><label for="p-unit">${t("Unit")}</label><select id="p-unit">${PRODUCT_UNITS.map((u) => `<option value="${u}" ${u === (p?.unit || "drops") ? "selected" : ""}>${t(u)}</option>`).join("")}</select></div></div>
      ${p?.records ? `<p class="field-help">${t("A new amount counts from now on. Past entries keep theirs.")}</p>` : ""}
      ${kinds.length ? `<h4>${t("It also contains")}</h4>${kinds.map((ct) => `<label class="kind-tick"><input type="checkbox" data-contains="${esc(ct.key)}" ${p?.contains.includes(ct.key) ? "checked" : ""}> ${esc(ct.icon)} ${esc(t(ct.label))}${ct.is_builtin ? "" : ` <span class="custom-pill">${t("custom")}</span>`}</label>`).join("")}<p class="field-help">${t("Giving it then counts as that too, marked with where it comes from. This goes for past entries as well.")}</p>` : ""}
      <label class="kind-tick"><input type="checkbox" id="p-now" ${!p || p.in_use ? "checked" : ""}> ${t("We give it now")}</label>
      ${others ? `<label class="kind-tick"><input type="checkbox" id="p-instead" ${p ? "" : "checked"}> ${t("Instead of what we gave before")}</label>` : ""}
      <div class="modal-actions"><button type="submit" class="btn">${t("Save")}</button><button type="button" class="btn secondary" data-products="${esc(prod.kind)}">${t("Back")}</button>${p && !p.records ? `<button type="button" class="btn danger" data-product-delete="${p.id}">${t("Delete this product")}</button>` : ""}</div>
    </form>`
  );
}

function openPast(p) {
  openSheet(
    "Mark past entries",
    `<form class="product-form" data-past-form="${p.id}"><p class="field-help"><b>${esc(p.name)}.</b> ${t("Which one was it in the past? Leave a day empty for “from the beginning” or “until now”.")}</p>
      <div class="product-two"><div class="field"><label for="past-since">${t("From")}</label><input type="date" id="past-since" max="${todayIso()}"></div>
      <div class="field"><label for="past-until">${t("Until (that day too)")}</label><input type="date" id="past-until" max="${todayIso()}"></div></div>
      <div class="field"><label for="past-amount">${t("Amount")} (${t(p.unit)})</label><input type="number" id="past-amount" step="any" min="0" inputmode="decimal" value="${p.amount ?? ""}"></div>
      <label class="kind-tick"><input type="checkbox" id="past-all"> ${t("Also entries that already name another product")}</label>
      <div class="modal-actions"><button type="submit" class="btn">${t("Mark")}</button><button type="button" class="btn secondary" data-products="${esc(prod.kind)}">${t("Back")}</button></div></form>`
  );
}

const numberOf = (id) => Number($(id).value) || null;

async function saveProduct(id) {
  const body = {
    name: $("p-name").value, amount: numberOf("p-amount"), unit: $("p-unit").value, in_use: $("p-now").checked, replaces: !!$("p-instead")?.checked,
    contains: [...$("sheet-body").querySelectorAll("[data-contains]:checked")].map((x) => x.dataset.contains),
  };
  await api(`/api/products/${prod.kind}${id ? `/${id}` : ""}`, { method: id ? "PUT" : "POST", body: JSON.stringify(body) });
  toast("Saved");
}

async function markPast(id) {
  const body = { product: id, amount: numberOf("past-amount"), since: $("past-since").value || null, until: $("past-until").value || null, overwrite: $("past-all").checked };
  const { marked } = await api(`/api/products/${prod.kind}/mark`, { method: "POST", body: JSON.stringify(body) });
  toast(marked ? fill("Entries marked: {n}", { n: marked }) : t("No entries to mark in that time"));
}

async function productsChanged() {
  refreshCurrentView();
  if (state.tab === "settings") await loadChoreTypesManager();
  await openProducts(prod.kind);
}

$("sheet-body").addEventListener("submit", async (e) => {
  const { productForm, pastForm, mergeForm } = e.target.dataset;
  if (productForm == null && pastForm == null && mergeForm == null) return;
  e.preventDefault();
  const button = e.target.querySelector('[type="submit"]');
  button.disabled = true;
  try {
    if (mergeForm != null) return await mergeKind(mergeForm);
    await (pastForm != null ? markPast(pastForm) : saveProduct(productForm));
    await productsChanged();
  } catch (err) {
    button.disabled = false;
    productError(err);
  }
});

$("sheet-body").addEventListener("click", async (e) => {
  const button = e.target.closest("[data-product-edit], [data-product-past], [data-product-delete]");
  if (!button) return;
  const { productEdit, productPast, productDelete } = button.dataset;
  if (productEdit != null) return openProduct(prod.items.find((p) => p.id === productEdit));
  if (productPast) return openPast(prod.items.find((p) => p.id === productPast));
  try {
    await api(`/api/products/${prod.kind}/${productDelete}`, { method: "DELETE" });
    await productsChanged();
  } catch (err) {
    productError(err);
  }
});

// the buttons that lead here: in Settings, in the form and back from a product
document.addEventListener("click", (e) => {
  const { products, mergeKind: merging } = e.target.closest("[data-products], [data-merge-kind]")?.dataset || {};
  if (products) {
    if (e.target.closest("#modal-form")) closeModal();
    openProducts(products);
  } else if (merging) openMerge(merging);
});

// ---------- in the form of an entry ----------

const productsLinkHtml = (ct) => (ct.products ? `<button type="button" class="link-btn" data-products="${esc(ct.key)}">${t("Products and amounts")}</button>` : "");

// Another product comes with its own usual amount.
$("modal-form").addEventListener(
  "change",
  (e) => {
    if (e.target.name !== "product") return;
    const p = choreType(e.currentTarget.dataset.kind)?.products?.find((x) => x.id === e.target.value);
    $("f_amount").value = p?.amount ?? "";
    amountUnit(e.currentTarget);
  },
  true // before it is saved
);

function amountUnit(form) {
  const p = choreType(form.dataset.kind)?.products?.find((x) => x.id === $("f_product")?.value);
  const label = form.querySelector('label[for="f_amount"]');
  if (label && $("f_product")) label.textContent = `${t("Amount")}${p ? ` (${t(p.unit)})` : ""}`;
}

// Vitamin D from a probiotic is changed in the probiotic's entry.
async function openWhereItComesFrom(ev) {
  try {
    const source = await api(`/api/events/${ev.data.from_event}`);
    openForm(source.chore_type, "edit", source);
    toast(fill("Comes from {x}: change it there", { x: t(choreType(source.chore_type).label) }));
  } catch (err) {
    productError(err);
  }
}

// ---------- merging ----------

async function openMerge(key) {
  const mine = (state.allTypes || state.knownTypes).find((ct) => ct.key === key);
  let targets;
  try {
    targets = await api(`/api/chore-types/${key}/merge`);
  } catch (err) {
    return productError(err);
  }
  const likely = targets[0]?.likely;
  openSheet(
    "Merge into another kind",
    `<form data-merge-form="${esc(key)}"><p class="field-help">${esc(fill("All entries of {x} move to the kind you choose, for every child, and {x} goes away. What the other kind has no field for is kept in the notes. This can't be undone.", { x: t(mine.label) }))} ${esc(fill("entries: {n}", { n: mine.records }))}.</p>
      <div class="field"><label for="merge-into">${t("Merge into")}</label><select id="merge-into" required>${likely ? "" : `<option value="">–</option>`}${targets.map((x) => `<option value="${esc(x.key)}">${esc(x.icon)} ${esc(t(x.label))}${x.is_builtin ? ` (${t("built-in")})` : ""}</option>`).join("")}</select></div>
      <div class="modal-actions"><button type="submit" class="btn">${t("Merge now")}</button></div></form>`
  );
}

async function mergeKind(key) {
  const { moved, into } = await api(`/api/chore-types/${key}/merge`, { method: "POST", body: JSON.stringify({ into: $("merge-into").value }) });
  closeSheet();
  await kindsChanged();
  toast(fill("Merged. Entries moved: {n}", { n: moved }));
  if (choreType(into)?.products?.length === 0) openProducts(into);
}
