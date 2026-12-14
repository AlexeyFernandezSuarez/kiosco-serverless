/**
 * Detector de códigos con ZXing para navegadores sin `BarcodeDetector` nativo.
 *
 * En Android y macOS el navegador trae un detector nativo y este archivo no hace
 * nada: `window.BarcodeDetector` ya existe. En iPhone (Safari y Chrome, que usan
 * WebKit), en Firefox y en tablets con WebViews viejos no existe, y hasta ahora se
 * usaba Quagga, que detecta peor. Acá se publica una implementación con la misma
 * interfaz que el detector nativo (`getSupportedFormats`, `detect` con `rawValue`
 * y `boundingBox`), así el resto del lector —y el recuadro— funcionan igual.
 *
 * Está escrito en ES5 a propósito: `class`, `async` o el spread de objetos hacían
 * que el archivo no se ejecutara en el WebView de algunas tablets. Las promesas y
 * `Map` sí están disponibles en cualquier navegador que use este camino.
 *
 * ZXing-js se sirve vendorizado (`vendor/zxing.min.js`), sin CDN ni WebAssembly.
 */

(function () {
  "use strict";

  try {
    if (typeof window.BarcodeDetector !== "undefined") return;
    var ZX = window.ZXing;
    if (!ZX) {
      window.__zxingError = "librería ZXing no disponible";
      return;
    }
    if (!ZX.BarcodeFormat || !ZX.MultiFormatReader || !ZX.DecodeHintType) {
      window.__zxingError =
        window.__zxingLibError || "ZXing cargó incompleta (BarcodeFormat ausente)";
      return;
    }

    var FORMATOS = {
      ean_13: ZX.BarcodeFormat.EAN_13,
      ean_8: ZX.BarcodeFormat.EAN_8,
      upc_a: ZX.BarcodeFormat.UPC_A,
      upc_e: ZX.BarcodeFormat.UPC_E,
      code_128: ZX.BarcodeFormat.CODE_128,
    };
    var ANCHO_MAX = 1280;

    /** Nombre público del formato a partir del formato de ZXing. */
    function nombreFormato(formato) {
      var claves = Object.keys(FORMATOS);
      for (var i = 0; i < claves.length; i += 1) {
        if (FORMATOS[claves[i]] === formato) return claves[i];
      }
      return "ean_13";
    }

    /** Medidas de la fuente, sin depender de una sola API. */
    function medidas(fuente) {
      return {
        ancho: fuente.videoWidth || fuente.naturalWidth || fuente.width || 0,
        alto: fuente.videoHeight || fuente.naturalHeight || fuente.height || 0,
      };
    }

    function DetectorZXing(opciones) {
      opciones = opciones || {};
      var pedidos = opciones.formats || Object.keys(FORMATOS);
      this.formatos = [];
      for (var i = 0; i < pedidos.length; i += 1) {
        if (FORMATOS[pedidos[i]]) this.formatos.push(pedidos[i]);
      }
    }

    DetectorZXing.getSupportedFormats = function () {
      return Promise.resolve(Object.keys(FORMATOS));
    };

    /**
     * Convierte la fuente (video, canvas o imagen) en píxeles y devuelve lecturas.
     * Las coordenadas de la caja quedan en el sistema de la fuente original, que es
     * lo que necesita el recuadro para dibujarse sobre el video.
     */
    DetectorZXing.prototype.detect = function (fuente) {
      var self = this;
      return new Promise(function (resolver) {
        var m = medidas(fuente);
        if (!m.ancho || !m.alto) {
          resolver([]);
          return;
        }

        var escala = Math.min(1, ANCHO_MAX / m.ancho);
        var anchoLienzo = Math.max(1, Math.round(m.ancho * escala));
        var altoLienzo = Math.max(1, Math.round(m.alto * escala));
        var lienzo = document.createElement("canvas");
        lienzo.width = anchoLienzo;
        lienzo.height = altoLienzo;

        var contexto = lienzo.getContext("2d", { willReadFrequently: true });
        contexto.drawImage(fuente, 0, 0, anchoLienzo, altoLienzo);

        var luminancia = new ZX.HTMLCanvasElementLuminanceSource(lienzo);
        var imagen = new ZX.BinaryBitmap(new ZX.HybridBinarizer(luminancia));
        var pistas = new Map();
        var formatos = [];
        for (var i = 0; i < self.formatos.length; i += 1) {
          formatos.push(FORMATOS[self.formatos[i]]);
        }
        pistas.set(ZX.DecodeHintType.POSSIBLE_FORMATS, formatos);
        // Los códigos 1D se leen mejor con el modo insistente.
        pistas.set(ZX.DecodeHintType.TRY_HARDER, true);

        var lector = new ZX.MultiFormatReader();
        lector.setHints(pistas);

        try {
          var resultado = lector.decode(imagen);
          var puntos = resultado.getResultPoints() || [];
          var caja = null;
          if (puntos.length) {
            var xs = [];
            var ys = [];
            for (var j = 0; j < puntos.length; j += 1) {
              xs.push(puntos[j].getX());
              ys.push(puntos[j].getY());
            }
            var x0 = Math.min.apply(null, xs);
            var x1 = Math.max.apply(null, xs);
            var y0 = Math.min.apply(null, ys);
            var y1 = Math.max.apply(null, ys);

            // En 1D los puntos marcan la línea leída, no la altura de las barras:
            // se abre una banda vertical para que el recuadro sea visible.
            var altoBanda = Math.max(y1 - y0, altoLienzo * 0.22);
            var centroY = (y0 + y1) / 2;
            var arriba = Math.max(0, centroY - altoBanda / 2);

            caja = {
              x: x0 / escala,
              y: arriba / escala,
              width: Math.max(1, (x1 - x0) / escala),
              height: Math.min(m.alto - arriba / escala, altoBanda / escala),
            };
          }
          resolver([
            {
              rawValue: resultado.getText(),
              format: nombreFormato(resultado.getBarcodeFormat()),
              boundingBox: caja,
            },
          ]);
        } catch (error) {
          // No hay código en este cuadro: es lo normal entre lecturas.
          resolver([]);
        } finally {
          lector.reset();
        }
      });
    };

    window.__zxingPolyfill = true;
    window.BarcodeDetector = DetectorZXing;
  } catch (error) {
    window.__zxingError = (error && (error.message || error.name)) || "error al cargar";
  }
})();
