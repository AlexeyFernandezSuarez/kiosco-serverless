/**
 * Cámara para cualquier campo de código de barras.
 *
 * Un solo componente para todos los formularios: alta de producto y registro de
 * compra. Se activa con atributos de datos, sin JavaScript propio por pantalla:
 *
 *   <button data-camara="#barcode"
 *           data-camara-stage="#scan-stage"
 *           data-camara-msg="#scan-msg">Escanear con la cámara</button>
 *
 * El motor y el recuadro viven en `barcode.js`. Acá solo se conecta el botón con el
 * campo: al leer, se completa, el recuadro verde queda visible un instante y la
 * cámara se apaga sola.
 */

(function () {
  "use strict";

  const ESPERA_PARA_VER_EL_RECUADRO = 1600;

  function conectar(boton) {
    const campo = document.querySelector(boton.dataset.camara);
    const area = document.querySelector(boton.dataset.camaraStage);
    const mensaje = document.querySelector(boton.dataset.camaraMsg);
    if (!campo || !area) return;

    const etiquetaOriginal = boton.textContent;
    let lector = null;
    let pausa = null;

    function mostrar(texto, tipo) {
      if (!mensaje) return;
      mensaje.textContent = texto;
      mensaje.className = "scanner-msg flash flash-" + (tipo || "info");
      mensaje.hidden = false;
    }

    function ocultar() {
      if (mensaje) mensaje.hidden = true;
    }

    function detener() {
      if (pausa) {
        clearTimeout(pausa);
        pausa = null;
      }
      if (lector) lector.stop();
      boton.textContent = etiquetaOriginal;
    }

    boton.addEventListener("click", function () {
      if (lector && lector.isActive()) {
        detener();
        ocultar();
        return;
      }

      ocultar();
      if (!window.BarcodeScanner) {
        mostrar("El lector no cargó. Recargá la página o escribí el código.", "error");
        return;
      }

      try {
        lector = window.BarcodeScanner({
        stage: area,
        onCode: function (codigo) {
          // Ya se leyó: se ignora otra lectura mientras se muestra el recuadro.
          if (pausa) return;
          campo.value = codigo;
          mostrar("Código leído: " + codigo, "success");
          pausa = setTimeout(function () {
            pausa = null;
            detener();
          }, ESPERA_PARA_VER_EL_RECUADRO);
        },
        onError: function (error) {
          mostrar(window.cameraErrorText(error), "error");
          detener();
        },
      });

        boton.textContent = "Detener cámara";
        lector.start();
        // En el teléfono el área de video puede quedar debajo del pliegue.
        area.scrollIntoView({ block: "center", behavior: "smooth" });
      } catch (error) {
        mostrar("No pudimos iniciar el lector. Recargá la página o escribí el código.", "error");
        detener();
      }
    });

    // Si se sale de la página con la cámara encendida, se apaga.
    boton.addEventListener("kiosco:stop-camera", function () { detener(); ocultar(); });
    window.addEventListener("pagehide", detener);
  }

  document.querySelectorAll("[data-camara]").forEach(conectar);
})();
