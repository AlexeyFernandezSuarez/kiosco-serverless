/**
 * Pantalla de venta: escaneo, consulta y confirmación.
 *
 * La cámara vive en `barcode.js` (se comparte con el alta de producto). Acá se
 * decide qué hacer con el código leído y cómo se muestra el resultado.
 */

(function () {
  "use strict";

  const stage = document.getElementById("scanner-stage");
  const placeholder = document.getElementById("scanner-placeholder");
  const startBtn = document.getElementById("scanner-start");
  const stopBtn = document.getElementById("scanner-stop");
  const messageEl = document.getElementById("message");
  const resultEl = document.getElementById("result");
  const stockEl = document.getElementById("result-stock");
  const nameEl = document.getElementById("result-name");
  const priceEl = document.getElementById("result-price");
  const lotEl = document.getElementById("result-lot");
  const expiredEl = document.getElementById("result-expired");
  const confirmBtn = document.getElementById("confirm-sale");
  const manualForm = document.getElementById("manual-form");
  const barcodeInput = document.getElementById("barcode");
  const csrfToken = document.querySelector('meta[name="csrf-token"]').content;

  let currentBarcode = "";
  let lector = null;

  function showMessage(text, kind) {
    messageEl.textContent = text;
    messageEl.className = "scanner-msg flash flash-" + (kind || "info");
    messageEl.hidden = false;
  }

  function hideMessage() {
    messageEl.hidden = true;
  }

  async function api(path, body) {
    const response = await fetch(path, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-CSRFToken": csrfToken },
      body: JSON.stringify(body),
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(data.error || "No pudimos completar la operación.");
    return data;
  }

  async function lookup(code) {
    hideMessage();
    resultEl.hidden = true;
    currentBarcode = code;
    // La consulta tarda: el mensaje evita que parezca que el toque no hizo nada.
    showMessage("Buscando el código " + code + "…", "info");
    try {
      const data = await api("/scanner/lookup", { barcode: code });
      nameEl.textContent = data.product.name;
      priceEl.textContent = "Precio: $ " + data.product.price_label;
      stockEl.textContent = data.stock + " en stock";
      lotEl.textContent = data.lot
        ? "Sale el lote que vence el " + data.lot.expiry_date + " (quedan " + data.lot.quantity + ")."
        : "Sin lotes disponibles para vender.";
      expiredEl.hidden = data.expired_lots === 0;
      if (data.expired_lots > 0) {
        expiredEl.textContent = data.expired_lots + " lote(s) vencido(s) con stock: revisalos antes de vender.";
      }
      confirmBtn.disabled = data.stock <= 0;
      hideMessage();
      resultEl.hidden = false;
    } catch (error) {
      showMessage(error.message, "error");
    }
  }

  async function confirmSale() {
    if (!currentBarcode) return;
    const label = confirmBtn.textContent;
    confirmBtn.textContent = "Confirmando…";
    confirmBtn.disabled = true;
    try {
      const data = await api("/venta/confirmar", { barcode: currentBarcode });
      showMessage(
        "Venta registrada por $ " + data.sale.revenue_label + " · lote con vencimiento " + data.lot.expiry_date + ".",
        "success"
      );
      resultEl.hidden = true;
      currentBarcode = "";
      confirmBtn.textContent = label;
    } catch (error) {
      showMessage(error.message, "error");
      confirmBtn.textContent = label;
      confirmBtn.disabled = false;
    }
  }

  function startScanner() {
    if (lector && lector.isActive()) return;

    hideMessage();
    if (!window.BarcodeScanner) {
      showMessage("El lector no cargó. Recargá la página o escribí el código abajo.", "error");
      return;
    }

    try {
      lector = window.BarcodeScanner({
      stage: stage,
      onCode: function (code) {
        barcodeInput.value = code;
        lookup(code);
      },
      onError: function (error) {
        // Si la cámara no abre, se vuelve al cartel de instrucciones: dejar el
        // área vacía haría pensar que la pantalla se rompió.
        placeholder.hidden = false;
        stopBtn.hidden = true;
        showMessage(window.cameraErrorText(error), "error");
      },
      onCandidate: hideMessage,
    });

      placeholder.hidden = true;
      stopBtn.hidden = false;
      lector.start();
    } catch (error) {
      placeholder.hidden = false;
      stopBtn.hidden = true;
      showMessage("No pudimos iniciar el lector. Recargá la página o escribí el código.", "error");
    }
  }

  function stopScanner() {
    if (lector) lector.stop();
    stage.innerHTML = "";
    placeholder.hidden = false;
    stopBtn.hidden = true;
  }

  startBtn.addEventListener("click", startScanner);
  stopBtn.addEventListener("click", stopScanner);
  manualForm.addEventListener("submit", function (event) {
    event.preventDefault();
    const code = barcodeInput.value.trim();
    if (code) lookup(code);
  });
  confirmBtn.addEventListener("click", confirmSale);

  if (!window.isSecureContext) {
    startBtn.disabled = true;
    showMessage("La cámara necesita HTTPS. Escribí el código a mano.", "info");
  }
})();
