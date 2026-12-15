/** Por vencer · sugerencias del servidor, sin cambiar los precios en el cliente. */
(function () {
  "use strict";
  const root = document.getElementById("expiry-screen");
  if (!root) return;
  const csrf = document.querySelector('meta[name="csrf-token"]')?.content || "";
  const buttons = Array.from(root.querySelectorAll("[data-suggest]"));
  const picker = document.getElementById("expiry-choose");
  const resolve = document.getElementById("expiry-resolve");
  const select = document.getElementById("expiry-anchor");
  const calculate = document.getElementById("expiry-calculate");
  const add = document.getElementById("expiry-add");
  let current = null;
  let requestNumber = 0;
  const panelFor = button => document.getElementById(button.getAttribute("aria-controls"));
  function hide(button) {
    const panel = panelFor(button);
    panel.hidden = true;
    button.setAttribute("aria-expanded", "false");
    button.textContent = "Combinar";
    if (current === button) { current = null; requestNumber++; }
  }
  function openDialog(dialog) {
    if (!dialog || dialog.open) return;
    dialog.showModal();
    document.body.classList.add("expiry-dialog-open");
  }
  [picker, resolve].filter(Boolean).forEach(dialog => {
    dialog.addEventListener("close", () => document.body.classList.remove("expiry-dialog-open"));
    dialog.querySelectorAll("[data-close-dialog]").forEach(button => button.addEventListener("click", () => dialog.close()));
    dialog.addEventListener("click", event => {
      if (event.target !== dialog) return;
      const box = dialog.getBoundingClientRect();
      if (event.clientX < box.left || event.clientX > box.right || event.clientY < box.top || event.clientY > box.bottom) dialog.close();
    });
  });
  function choose(button) {
    if (!picker || !select || !calculate) return;
    select.value = "";
    // "Cambiar" permite elegir otro producto base, no simula un algoritmo distinto.
    Array.from(select.options).forEach(option => { option.disabled = !!button && option.value === button.dataset.suggest; });
    calculate.disabled = true;
    openDialog(picker);
  }
  async function suggest(button) {
    if (!button || button.disabled) return;
    if (current && current !== button) hide(current);
    current = button;
    const serial = ++requestNumber;
    const panel = panelFor(button);
    const feedback = panel.querySelector("[data-feedback]");
    const result = panel.querySelector("[data-offer-result]");
    result.hidden = true;
    feedback.classList.remove("is-error");
    feedback.textContent = "Calculando…";
    panel.hidden = false;
    button.setAttribute("aria-expanded", "true");
    button.textContent = "Cambiar";
    panel.scrollIntoView({block:"nearest",behavior:"smooth"});
    try {
      const response = await fetch(button.dataset.url, {method:"POST",headers:{"Content-Type":"application/json","X-CSRFToken":csrf}});
      const data = await response.json().catch(() => ({}));
      if (serial !== requestNumber) return;
      if (!response.ok) throw new Error(data.error || "No pudimos calcular el combo.");
      if (!data.possible) { feedback.textContent = data.message || "No hay un combo rentable."; return; }
      panel.querySelector("[data-price]").textContent = "Combo a " + money(data.combo_price_label);
      panel.querySelector("[data-cost]").textContent = "Costo " + money(data.cost_label) + " · margen " + data.margin_pct + " %";
      panel.querySelector("[data-items]").textContent = (data.items || []).map(item => item.name + " (" + money(item.price_label) + ")").join(" + ");
      feedback.textContent = "";
      result.hidden = false;
    } catch (error) {
      if (serial !== requestNumber) return;
      feedback.textContent = error.message || "No pudimos calcular el combo.";
      feedback.classList.add("is-error");
    }
  }
  function money(value) { const str = String(value ?? ""); return str.trim().startsWith("$") ? str : "$ " + str; }
  buttons.forEach(button => {
    button.addEventListener("click", () => {
      if (current === button) {
        if (buttons.some(other => other !== button && !other.disabled)) choose(button);
        else hide(button);
      } else suggest(button);
    });
    panelFor(button).querySelector("[data-hide-suggestion]").addEventListener("click", () => {hide(button);button.focus();});
  });
  if (add) {
    add.disabled = !buttons.some(button => !button.disabled);
    add.addEventListener("click", () => choose(null));
  }
  if (select && calculate) {
    select.addEventListener("change", () => {calculate.disabled = !select.value;});
    calculate.addEventListener("click", () => {
      const button = buttons.find(candidate => candidate.dataset.suggest === select.value);
      if (!button || button.disabled) return;
      picker.close();
      suggest(button);
    });
  }
  root.querySelectorAll("[data-resolve-url]").forEach(button => {
    button.addEventListener("click", () => {
      if (!resolve) return;
      document.getElementById("expiry-resolve-product").textContent = button.dataset.product;
      document.getElementById("expiry-resolve-form").setAttribute("action",button.dataset.resolveUrl);
      openDialog(resolve);
    });
  });
})();
