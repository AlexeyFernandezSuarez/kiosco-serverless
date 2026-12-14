/**
 * Carga el detector ZXing solo cuando el navegador no trae uno nativo.
 *
 * Android y macOS ya tienen `BarcodeDetector`: acá no se descarga nada y el lector
 * sigue usando el motor nativo. En iPhone (WebKit) y Firefox se carga ZXing, que
 * entrega la misma información (código y caja) para que el recuadro se comporte
 * igual. Si la carga falla, `barcode.js` mantiene Quagga como último respaldo.
 *
 * `window.__detectorListo` es la promesa que espera el lector antes de encender la
 * cámara, para no arrancar con Quagga por una carrera de carga.
 */

(function () {
  "use strict";

  if (typeof window.BarcodeDetector !== "undefined") {
    window.__detectorListo = Promise.resolve();
    return;
  }

  // Se hereda la versión (`?v=`) del propio script para que los tres archivos
  // que carga (polyfills, ZXing y adaptador) no queden en caché vieja.
  var version = "";
  try {
    var coincidencia = /[?&]v=([^&]+)/.exec(document.currentScript.src);
    if (coincidencia) version = "?v=" + coincidencia[1];
  } catch (error) {
    /* sin versión */
  }

  function cargar(src) {
    return new Promise(function (listo) {
      const script = document.createElement("script");
      script.src = src;
      script.async = false;
      script.onload = listo;
      script.onerror = listo; // se sigue sin detector: queda Quagga
      document.head.appendChild(script);
    });
  }

  window.addEventListener("error", function (evento) {
    var archivo = evento.filename || "";
    if (/zxing\.min\.js/.test(archivo)) {
      window.__zxingLibError = evento.message || "error al ejecutar ZXing";
    } else if (/zxing_detector\.js/.test(archivo)) {
      window.__zxingError = evento.message || "error al cargar el adaptador";
    }
  });

  window.__detectorListo = cargar("/static/javascript/polyfills_lector.js" + version)
    .then(function () {
      return cargar("/static/vendor/zxing.min.js" + version);
    })
    .then(function () {
      return cargar("/static/javascript/zxing_detector.js" + version);
    })
    .catch(function () {
      /* se sigue con Quagga */
    });
})();
