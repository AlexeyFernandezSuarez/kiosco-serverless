/**
 * Cámara en el alta de producto.
 *
 * El código de barras es el dato más fácil de tipear mal, así que se lee con la
 * cámara y se completa el campo.
 *
 * Usa el mismo componente que la pantalla de venta (`barcode.js`): mismo motor de
 * detección y mismo recuadro verde sobre el código. La diferencia es el final: acá
 * la cámara se apaga sola, pero recién después de un instante, para que la persona
 * alcance a ver el recuadro y el tilde de confirmación.
 */

(function () {
  "use strict";

  const button = document.getElementById("scan-barcode");
  const stage = document.getElementById("product-scan-stage");
  const input = document.getElementById("barcode");
  const message = document.getElementById("scan-msg");

  if (!button || !stage || !input) return;

  const ESPERA_PARA_VER_EL_RECUADRO = 1600;

  let lector = null;
  let pausa = null;

  function show(text, kind) {
    message.textContent = text;
    message.className = "scanner-msg flash flash-" + (kind || "info");
    message.hidden = false;
  }

  function hide() {
    message.hidden = true;
  }

  function detener() {
    if (pausa) {
      clearTimeout(pausa);
      pausa = null;
    }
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
        // Ya se leyó: se ignora otra lectura mientras se muestra el recuadro.
        if (pausa) return;
        input.value = code;
        show("Código leído: " + code, "success");
        // Sin `focus()`: en el teléfono abriría el teclado y taparía el recuadro
        // verde justo cuando la persona necesita verlo.
        pausa = setTimeout(function () {
          pausa = null;
          detener();
        }, ESPERA_PARA_VER_EL_RECUADRO);
      },
      onError: function (error) {
        show(window.cameraErrorText(error), "error");
        detener();
      },
    });

    button.textContent = "Detener cámara";
    lector.start();
    // En el teléfono el área de video puede quedar debajo del pliegue: se centra
    // para que el recuadro verde se vea sin que haya que buscarlo.
    stage.scrollIntoView({ block: "center", behavior: "smooth" });
  });

  // Si el formulario se envía con la cámara encendida, se apaga al salir.
  window.addEventListener("pagehide", detener);
})();
