/**
 * Escáner de códigos de barras y venta FEFO.
 *
 * Tres decisiones que se ven en la pantalla:
 *
 * 1. La cámara no arranca sola: se enciende con un botón y el área de video
 *    reemplaza al cartel de instrucciones (nada de rectángulos negros).
 * 2. Mientras Quagga busca, dibuja un recuadro tenue sobre la zona candidata; cuando
 *    decodifica, el recuadro se vuelve verde y se confirma. Es la señal que el
 *    empleado necesita para saber que apuntó bien.
 * 3. Todo error se muestra con su causa real (permiso, cámara ocupada, etc.). Antes
 *    el botón no hacía nada si la librería no cargaba: eso era un fallo silencioso.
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

  let scanning = false;
  let currentBarcode = "";
  let lastRead = { code: "", at: 0 };
  let overlay = null;
  let clearTimer = null;

  /* ------------------------------- mensajes ------------------------------- */

  function showMessage(text, kind) {
    messageEl.textContent = text;
    messageEl.className = "scanner-msg flash flash-" + (kind || "info");
    messageEl.hidden = false;
  }

  function hideMessage() {
    messageEl.hidden = true;
  }

  /** Traduce el error del navegador a una instrucción concreta. */
  function cameraErrorText(error) {
    const name = (error && (error.name || error.message)) || "";
    if (name.includes("NotAllowed") || name.includes("Security")) {
      return "No diste permiso para la cámara. Activalo en el candado de la barra y recargá, o escribí el código abajo.";
    }
    if (name.includes("NotFound") || name.includes("DevicesNotFound")) {
      return "Este dispositivo no tiene cámara disponible. Escribí el código abajo.";
    }
    if (name.includes("NotReadable") || name.includes("TrackStart")) {
      return "La cámara está ocupada por otra aplicación. Cerrala y volvé a intentar.";
    }
    if (name.includes("Overconstrained")) {
      return "La cámara no acepta la configuración pedida. Probá de nuevo o escribí el código.";
    }
    return "No pudimos abrir la cámara (" + (name || "error desconocido") + "). Escribí el código abajo.";
  }

  /* -------------------------- capa del recuadro --------------------------- */

  function ensureOverlay() {
    if (overlay) return overlay;
    overlay = document.createElement("canvas");
    overlay.className = "scanner-overlay";
    overlay.setAttribute("aria-hidden", "true");
    stage.appendChild(overlay);
    return overlay;
  }

  /**
   * Convierte coordenadas del video a la pantalla.
   * El video se muestra con `object-fit: cover`, así que hay recorte: se calcula la
   * escala y el desplazamiento reales en vez de suponer que coinciden.
   */
  function mapBox(box, video) {
    const rect = stage.getBoundingClientRect();
    const vw = video.videoWidth || rect.width;
    const vh = video.videoHeight || rect.height;
    const scale = Math.max(rect.width / vw, rect.height / vh);
    const offsetX = (rect.width - vw * scale) / 2;
    const offsetY = (rect.height - vh * scale) / 2;
    return {
      x: box.x * scale + offsetX,
      y: box.y * scale + offsetY,
      w: box.width * scale,
      h: box.height * scale,
      rect: rect,
    };
  }

  function drawBox(box, strong) {
    const video = stage.querySelector("video");
    if (!video || !box) return;
    const canvas = ensureOverlay();
    const { x, y, w, h, rect } = mapBox(box, video);
    const dpr = window.devicePixelRatio || 1;

    canvas.width = Math.round(rect.width * dpr);
    canvas.height = Math.round(rect.height * dpr);
    canvas.style.width = rect.width + "px";
    canvas.style.height = rect.height + "px";

    const ctx = canvas.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, rect.width, rect.height);

    if (strong) {
      // Oscurece todo menos el código: el contraste hace obvio dónde está.
      ctx.fillStyle = "rgba(0, 0, 0, 0.35)";
      ctx.fillRect(0, 0, rect.width, rect.height);
      ctx.clearRect(x, y, w, h);
    }

    ctx.strokeStyle = strong ? "#22c55e" : "rgba(255, 255, 255, 0.7)";
    ctx.lineWidth = strong ? 3 : 1.5;
    ctx.strokeRect(x, y, w, h);

    if (clearTimer) clearTimeout(clearTimer);
    if (strong) {
      clearTimer = setTimeout(clearOverlay, 1600);
    }
  }

  function clearOverlay() {
    if (!overlay) return;
    const ctx = overlay.getContext("2d");
    ctx.clearRect(0, 0, overlay.width, overlay.height);
  }

  /* -------------------------------- API ---------------------------------- */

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

  function isValidEan13(code) {
    if (!/^\d{13}$/.test(code)) return true;
    let sum = 0;
    for (let i = 0; i < 12; i += 1) {
      const digit = Number(code[i]);
      sum += i % 2 === 0 ? digit : digit * 3;
    }
    return ((10 - (sum % 10)) % 10) === Number(code[12]);
  }

  async function lookup(code) {
    hideMessage();
    resultEl.hidden = true;
    currentBarcode = code;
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
      resultEl.hidden = false;
    } catch (error) {
      showMessage(error.message, "error");
    }
  }

  async function confirmSale() {
    if (!currentBarcode) return;
    confirmBtn.disabled = true;
    try {
      const data = await api("/venta/confirmar", { barcode: currentBarcode });
      showMessage(
        "Venta registrada por $ " + data.sale.revenue_label + " · lote con vencimiento " + data.lot.expiry_date + ".",
        "success"
      );
      resultEl.hidden = true;
      currentBarcode = "";
    } catch (error) {
      showMessage(error.message, "error");
      confirmBtn.disabled = false;
    }
  }

  /* ------------------------------- cámara -------------------------------- */

  function startScanner() {
    if (scanning) return;
    if (typeof Quagga === "undefined") {
      showMessage("No se pudo cargar el lector de códigos. Recargá la página o escribí el código abajo.", "error");
      return;
    }

    Quagga.init(
      {
        inputStream: {
          type: "LiveStream",
          target: stage,
          // Restricciones blandas: pedir 640x480 exactos hace fallar a muchos teléfonos.
          constraints: { facingMode: { ideal: "environment" }, width: { min: 320 }, height: { min: 240 } },
        },
        decoder: { readers: ["ean_reader", "ean_8_reader", "upc_reader"] },
        locate: true,
      },
      function (error) {
        if (error) {
          showMessage(cameraErrorText(error), "error");
          return;
        }
        Quagga.start();
        scanning = true;
        placeholder.hidden = true;
        stage.classList.add("is-active");
        stopBtn.hidden = false;
        hideMessage();
        ensureOverlay();
      }
    );

    Quagga.onProcessed(function (result) {
      if (!result || !result.boxes) return;
      const located = result.boxes.filter((box) => box !== result.box);
      located.forEach((box) => drawBox(box, false));
    });

    Quagga.onDetected(function (result) {
      const code = result && result.codeResult && result.codeResult.code;
      if (!code) return;
      // El recuadro se dibuja en cada lectura válida, aunque se ignore el duplicado.
      if (result.box) drawBox(result.box, true);
      if (!isValidEan13(code)) {
        showMessage("El código " + code + " no parece válido. Probá de nuevo.", "error");
        return;
      }
      const now = Date.now();
      if (code === lastRead.code && now - lastRead.at < 2000) return;
      lastRead = { code: code, at: now };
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
      /* ya estaba detenido */
    }
    scanning = false;
    stage.classList.remove("is-active");
    stage.innerHTML = "";
    placeholder.hidden = false;
    stopBtn.hidden = true;
    overlay = null;
  }

  startBtn.addEventListener("click", startScanner);
  stopBtn.addEventListener("click", stopScanner);
  manualForm.addEventListener("submit", function (event) {
    event.preventDefault();
    const code = barcodeInput.value.trim();
    if (code) lookup(code);
  });
  confirmBtn.addEventListener("click", confirmSale);
  window.addEventListener("resize", clearOverlay);

  if (!window.isSecureContext) {
    startBtn.disabled = true;
    showMessage("La cámara necesita HTTPS. Escribí el código a mano.", "info");
  }
})();
