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

  window.__detectorListo = cargar("/static/vendor/zxing.min.js")
    .then(function () {
      return cargar("/static/javascript/zxing_detector.js");
    })
    .catch(function () {
      /* se sigue con Quagga */
    });
})();
