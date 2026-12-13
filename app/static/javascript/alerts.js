/**
 * Sugerencia de combos para productos por vencer.
 *
 * El precio se calcula en el servidor y se vuelve a calcular al guardar: el navegador
 * solo muestra el resultado. Si no hay combo rentable, lo dice en vez de inventar uno.
 */

(function () {
  "use strict";

  const csrfToken = document.querySelector('meta[name="csrf-token"]')?.content || "";

  async function postJson(path) {
    const response = await fetch(path, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-CSRFToken": csrfToken },
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(data.error || "No pudimos calcular el combo.");
    return data;
  }

  function render(container, alertId, data) {
    if (!data.possible) {
      container.innerHTML = '<p class="flash flash-error">' + data.message + "</p>";
      return;
    }

    const items = data.items.map((item) => item.name + " ($ " + item.price_label + ")").join(" + ");
    container.innerHTML =
      '<p class="muted">' + items + "</p>" +
      '<p><strong>Combo a $ ' + data.combo_price_label + "</strong> · costo $ " + data.cost_label +
      " · margen " + data.margin_pct + " %</p>" +
      '<form method="post" action="/ofertas/guardar" class="inline">' +
      '<input type="hidden" name="csrf_token" value="' + csrfToken + '">' +
      '<input type="hidden" name="alert_id" value="' + alertId + '">' +
      '<input name="name" placeholder="Nombre de la oferta" required>' +
      '<button type="submit">Guardar oferta</button>' +
      "</form>";
  }

  document.querySelectorAll("[data-suggest]").forEach(function (button) {
    button.addEventListener("click", async function () {
      const alertId = button.getAttribute("data-suggest");
      const row = document.getElementById("sug-" + alertId);
      const container = row.querySelector(".suggestion");
      row.hidden = false;
      container.textContent = "Calculando…";
      try {
        const data = await postJson("/api/oferta_candidatos/" + encodeURIComponent(alertId));
        render(container, alertId, data);
      } catch (error) {
        container.innerHTML = '<p class="flash flash-error">' + error.message + "</p>";
      }
    });
  });
})();
