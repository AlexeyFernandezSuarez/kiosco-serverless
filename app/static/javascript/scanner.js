/**
 * Escáner de códigos de barras y venta FEFO.
 *
 * Usa QuaggaJS (vendorizado, no hay CDN por la política CSP) para leer EAN/UPC con la
 * cámara, valida el dígito verificador antes de consultar y evita lecturas repetidas
 * del mismo código en una ventana corta. La venta siempre la confirma una persona:
 * el escaneo nunca descuenta stock por sí solo.
 */

(function () {
  "use strict";

  const csrfToken = document.querySelector('meta[name="csrf-token"]').content;
  const messageEl = document.getElementById("message");
  const resultEl = document.getElementById("result");
  const stockEl = document.getElementById("result-stock");
  const nameEl = document.getElementById("result-name");
  const priceEl = document.getElementById("result-price");
  const lotEl = document.getElementById("result-lot");
  const expiredEl = document.getElementById("result-expired");
  const confirmBtn = document.getElementById("confirm-sale");
  const startBtn = document.getElementById("scanner-start");
  const stopBtn = document.getElementById("scanner-stop");
  const manualForm = document.getElementById("manual-form");
  const barcodeInput = document.getElementById("barcode");

  let scanning = false;
  let currentBarcode = "";
  let lastRead = { code: "", at: 0 };

  /** Muestra un mensaje humano en el lugar donde está mirando el empleado. */
  function showMessage(text, kind) {
    messageEl.textContent = text;
    messageEl.hidden = false;
    messageEl.className = "flash flash-" + (kind || "info");
  }

  function hideMessage() {
    messageEl.hidden = true;
  }

  /** Valida el dígito verificador de EAN-13; si el código no es EAN-13, no bloquea. */
  function isValidEan13(code) {
    if (!/^\d{13}$/.test(code)) return true;
    let sum = 0;
    for (let i = 0; i < 12; i += 1) {
      const digit = Number(code[i]);
      sum += i % 2 === 0 ? digit : digit * 3;
    }
    const check = (10 - (sum % 10)) % 10;
    return check === Number(code[12]);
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

  /** Consulta el producto sin tocar stock. */
  async function lookup(code) {
    hideMessage();
    resultEl.hidden = true;
    currentBarcode = code;
    try {
      const data = await api("/scanner/lookup", { barcode: code });
      nameEl.textContent = data.product.name;
      priceEl.textContent = "Precio: $ " + data.product.price_label;
      stockEl.textContent = data.stock + " en stock";
      if (data.lot) {
        lotEl.textContent = "Sale el lote que vence el " + data.lot.expiry_date +
          " (quedan " + data.lot.quantity + ").";
      } else {
        lotEl.textContent = "Sin lotes disponibles para vender.";
      }
      if (data.expired_lots > 0) {
        expiredEl.hidden = false;
        expiredEl.textContent = data.expired_lots + " lote(s) vencido(s) con stock: revisalos antes de vender.";
      } else {
        expiredEl.hidden = true;
      }
      confirmBtn.disabled = data.stock <= 0;
      resultEl.hidden = false;
    } catch (error) {
      showMessage(error.message, "error");
    }
  }

  /** Confirma la venta de una unidad. */
  async function confirmSale() {
    if (!currentBarcode) return;
    confirmBtn.disabled = true;
    try {
      const data = await api("/venta/confirmar", { barcode: currentBarcode });
      showMessage(
        "Venta registrada por $ " + data.sale.revenue_label +
          " · lote con vencimiento " + data.lot.expiry_date + ".",
        "success"
      );
      resultEl.hidden = true;
      currentBarcode = "";
    } catch (error) {
      showMessage(error.message, "error");
      confirmBtn.disabled = false;
    }
  }

  /** Inicia Quagga sobre el contenedor de la cámara. */
  function startScanner() {
    if (scanning || typeof Quagga === "undefined") return;

    Quagga.init(
      {
        inputStream: {
          type: "LiveStream",
          target: document.getElementById("scanner-view"),
          constraints: { facingMode: "environment", width: 640, height: 480 },
        },
        decoder: { readers: ["ean_reader", "ean_8_reader", "upc_reader"] },
        locate: true,
      },
      function (error) {
        if (error) {
          showMessage("No pudimos abrir la cámara. Escribí el código abajo.", "error");
          return;
        }
        Quagga.start();
        scanning = true;
        startBtn.hidden = true;
        stopBtn.hidden = false;
      }
    );

    Quagga.onDetected(function (result) {
      const code = result && result.codeResult && result.codeResult.code;
      if (!code) return;
      const now = Date.now();
      // Evita consultar 10 veces por segundo el mismo código.
      if (code === lastRead.code && now - lastRead.at < 2000) return;
      lastRead = { code: code, at: now };
      if (!isValidEan13(code)) {
        showMessage("El código " + code + " no parece válido. Probá de nuevo.", "error");
        return;
      }
      if (navigator.vibrate) navigator.vibrate(60);
      barcodeInput.value = code;
      lookup(code);
    });
  }

  function stopScanner() {
    if (!scanning) return;
    try {
      Quagga.stop();
    } catch (error) {
      /* el escáner ya estaba detenido */
    }
    scanning = false;
    startBtn.hidden = false;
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

  // La cámara solo tiene sentido en un contexto seguro (HTTPS o localhost).
  if (!window.isSecureContext) {
    startBtn.disabled = true;
    showMessage("La cámara necesita HTTPS. Escribí el código a mano.", "info");
  }
})();
