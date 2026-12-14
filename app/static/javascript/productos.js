/**
 * Cámara en el alta de producto.
 *
 * El código de barras es el dato más fácil de tipear mal, así que se lee con la
 * cámara y se completa el campo. Al confirmar la lectura la cámara se apaga sola:
 * el formulario sigue siendo un formulario, no una pantalla de escaneo.
 */

(function () {
  "use strict";

  const button = document.getElementById("scan-barcode");
  const stage = document.getElementById("product-scan-stage");
  const input = document.getElementById("barcode");
  const message = document.getElementById("scan-msg");

  if (!button || !stage || !input) return;

  let lector = null;

  function show(text, kind) {
    message.textContent = text;
    message.className = "scanner-msg flash flash-" + (kind || "info");
    message.hidden = false;
  }

  function hide() {
    message.hidden = true;
  }

  function detener() {
    if (lector) lector.stop();
    button.textContent = "Escanear con la cámara";
  }

  button.addEventListener("click", function () {
    if (lector && lector.isActive()) {
      detener();
      hide();
      return;
    }

    hide();
    lector = window.BarcodeScanner({
      stage: stage,
      onCode: function (code) {
        input.value = code;
        show("Código leído: " + code, "success");
        detener();
        input.focus();
      },
      onError: function (error) {
        show(window.cameraErrorText(error), "error");
        detener();
      },
    });

    button.textContent = "Detener cámara";
    lector.start();
  });

  // Si el formulario se envía con la cámara encendida, se apaga al salir.
  window.addEventListener("pagehide", detener);
})();
