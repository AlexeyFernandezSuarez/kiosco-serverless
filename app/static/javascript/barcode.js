/**
 * Lector de códigos de barras reutilizable.
 *
 * Una sola implementación de cámara para toda la aplicación: la usa la pantalla de
 * venta y también el alta de producto, para no escribir el código a mano.
 *
 * Uso:
 *   const lector = window.BarcodeScanner({ stage, onCode, onError });
 *   lector.start();  // pide la cámara y empieza a leer
 *   lector.stop();   // apaga y limpia el área
 *
 * Dibuja dos cosas sobre el video: un recuadro tenue en las zonas candidatas y uno
 * verde cuando el código se decodifica. El resto se oscurece para que la vista vaya
 * sola al código.
 */

(function () {
  "use strict";

  /** Valida el dígito verificador de EAN-13; si no es EAN-13, no bloquea. */
  function isValidEan13(code) {
    if (!/^\d{13}$/.test(code)) return true;
    let sum = 0;
    for (let i = 0; i < 12; i += 1) {
      const digit = Number(code[i]);
      sum += i % 2 === 0 ? digit : digit * 3;
    }
    return ((10 - (sum % 10)) % 10) === Number(code[12]);
  }

  /**
   * Crea un lector sobre un contenedor.
   *
   * @param {object} options
   * @param {HTMLElement} options.stage  contenedor donde se inyecta el video
   * @param {(code: string) => void} options.onCode  código válido y no repetido
   * @param {(error: Error) => void} options.onError  fallo real, con nombre de error
   * @param {() => void} [options.onCandidate]  zona candidata detectada
   */
  function createScanner(options) {
    const stage = options.stage;
    const onCode = options.onCode || function () {};
    const onError = options.onError || function () {};
    const onCandidate = options.onCandidate || function () {};

    let active = false;
    let overlay = null;
    let clearTimer = null;
    let last = { code: "", at: 0 };
    let handlersBound = false;

    function ensureOverlay() {
      if (overlay) return overlay;
      overlay = document.createElement("canvas");
      overlay.className = "scanner-overlay";
      overlay.setAttribute("aria-hidden", "true");
      stage.appendChild(overlay);
      return overlay;
    }

    /**
     * Convierte coordenadas del video a la pantalla. El video se muestra con
     * `object-fit: cover`, así que hay recorte: se calcula escala y desplazamiento
     * reales en vez de suponer que coinciden.
     */
    function mapBox(box, video) {
      const rect = stage.getBoundingClientRect();
      const vw = video.videoWidth || rect.width;
      const vh = video.videoHeight || rect.height;
      const scale = Math.max(rect.width / vw, rect.height / vh);
      return {
        x: box.x * scale + (rect.width - vw * scale) / 2,
        y: box.y * scale + (rect.height - vh * scale) / 2,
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
        ctx.fillStyle = "rgba(0, 0, 0, 0.35)";
        ctx.fillRect(0, 0, rect.width, rect.height);
        ctx.clearRect(x, y, w, h);
      }

      ctx.strokeStyle = strong ? "#22c55e" : "rgba(255, 255, 255, 0.7)";
      ctx.lineWidth = strong ? 3 : 1.5;
      ctx.strokeRect(x, y, w, h);

      if (clearTimer) clearTimeout(clearTimer);
      if (strong) clearTimer = setTimeout(clear, 1600);
    }

    function clear() {
      if (!overlay) return;
      overlay.getContext("2d").clearRect(0, 0, overlay.width, overlay.height);
    }

    function bindHandlers() {
      if (handlersBound) return;
      handlersBound = true;

      Quagga.onProcessed(function (result) {
        if (!active || !result || !result.boxes) return;
        result.boxes.filter((box) => box !== result.box).forEach((box) => {
          drawBox(box, false);
          onCandidate();
        });
      });

      Quagga.onDetected(function (result) {
        const code = result && result.codeResult && result.codeResult.code;
        if (!code || !active) return;
        if (result.box) drawBox(result.box, true);
        if (!isValidEan13(code)) return;
        const now = Date.now();
        if (code === last.code && now - last.at < 2000) return;
        last = { code: code, at: now };
        if (navigator.vibrate) navigator.vibrate(60);
        onCode(code);
      });
    }

    function start() {
      if (active) return;
      if (typeof Quagga === "undefined") {
        onError(new Error("librería no disponible"));
        return;
      }

      bindHandlers();
      Quagga.init(
        {
          inputStream: {
            type: "LiveStream",
            target: stage,
            // Restricciones blandas: pedir 640x480 exactos hace fallar a muchos teléfonos.
            constraints: {
              facingMode: { ideal: "environment" },
              width: { min: 320 },
              height: { min: 240 },
            },
          },
          decoder: { readers: ["ean_reader", "ean_8_reader", "upc_reader"] },
          locate: true,
        },
        function (error) {
          if (error) {
            onError(error);
            return;
          }
          Quagga.start();
          active = true;
          stage.classList.add("is-active");
          ensureOverlay();
        }
      );
    }

    function stop() {
      if (!active) return;
      try {
        Quagga.stop();
      } catch (error) {
        /* ya estaba detenido */
      }
      active = false;
      stage.classList.remove("is-active");
      stage.innerHTML = "";
      overlay = null;
    }

    return {
      start: start,
      stop: stop,
      isActive: function () {
        return active;
      },
    };
  }

  /** Traduce el error del navegador a una instrucción concreta para la persona. */
  function cameraErrorText(error) {
    const name = (error && (error.name || error.message)) || "";
    if (name.includes("NotAllowed") || name.includes("Security")) {
      return "No diste permiso para la cámara. Activalo en el candado de la barra y recargá, o escribí el código a mano.";
    }
    if (name.includes("NotFound") || name.includes("DevicesNotFound")) {
      return "Este dispositivo no tiene cámara disponible. Escribí el código a mano.";
    }
    if (name.includes("NotReadable") || name.includes("TrackStart")) {
      return "La cámara está ocupada por otra aplicación. Cerrala y volvé a intentar.";
    }
    if (name.includes("Overconstrained")) {
      return "La cámara no acepta la configuración pedida. Probá de nuevo o escribí el código.";
    }
    return "No pudimos abrir la cámara (" + (name || "error desconocido") + "). Escribí el código a mano.";
  }

  window.BarcodeScanner = createScanner;
  window.isValidEan13 = isValidEan13;
  window.cameraErrorText = cameraErrorText;
})();
