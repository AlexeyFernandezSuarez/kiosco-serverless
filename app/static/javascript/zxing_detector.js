/**
 * Detector de códigos con ZXing para navegadores sin `BarcodeDetector` nativo.
 *
 * En Android y macOS el navegador trae un detector nativo y este archivo no hace
 * nada: `window.BarcodeDetector` ya existe. En iPhone (Safari y Chrome, que usan
 * WebKit) y en Firefox no existe, y hasta ahora se usaba Quagga, que detecta
 * bastante peor. Acá se publica una implementación con la misma interfaz que el
 * detector nativo (`getSupportedFormats`, `detect` con `rawValue` y `boundingBox`),
 * así el resto del lector —y el recuadro— funcionan igual que en Android.
 *
 * ZXing-js se sirve vendorizado (`vendor/zxing.min.js`), sin CDN ni WebAssembly.
 */

(function () {
  "use strict";

  if (typeof window.BarcodeDetector !== "undefined") return;
  const ZX = window.ZXing;
  if (!ZX) return; // sin librería se mantiene Quagga como respaldo

  const FORMATOS = {
    ean_13: ZX.BarcodeFormat.EAN_13,
    ean_8: ZX.BarcodeFormat.EAN_8,
    upc_a: ZX.BarcodeFormat.UPC_A,
    upc_e: ZX.BarcodeFormat.UPC_E,
    code_128: ZX.BarcodeFormat.CODE_128,
  };

  const ANCHO_MAX = 1280;

  /** Nombre público del formato a partir del formato de ZXing. */
  function nombreFormato(formato) {
    const encontrado = Object.keys(FORMATOS).find((clave) => FORMATOS[clave] === formato);
    return encontrado || "ean_13";
  }

  /**
   * Convierte la fuente (video, canvas o imagen) en píxeles y devuelve lecturas.
   *
   * Las coordenadas de la caja se devuelven en el sistema de la fuente original,
   * que es lo que necesita el recuadro para dibujarse sobre el video.
   */
  class DetectorZXing {
    static async getSupportedFormats() {
      return Object.keys(FORMATOS);
    }

    constructor(opciones = {}) {
      const pedidos = opciones.formats || Object.keys(FORMATOS);
      this.formatos = pedidos.filter((f) => FORMATOS[f]);
    }

    async detect(fuente) {
      const ancho = fuente.videoWidth || fuente.naturalWidth || fuente.width || 0;
      const alto = fuente.videoHeight || fuente.naturalHeight || fuente.height || 0;
      if (!ancho || !alto) return [];

      const escala = Math.min(1, ANCHO_MAX / ancho);
      const anchoLienzo = Math.max(1, Math.round(ancho * escala));
      const altoLienzo = Math.max(1, Math.round(alto * escala));
      const lienzo = document.createElement("canvas");
      lienzo.width = anchoLienzo;
      lienzo.height = altoLienzo;

      const contexto = lienzo.getContext("2d", { willReadFrequently: true });
      contexto.drawImage(fuente, 0, 0, anchoLienzo, altoLienzo);

      const luminancia = new ZX.HTMLCanvasElementLuminanceSource(lienzo);
      const imagen = new ZX.BinaryBitmap(new ZX.HybridBinarizer(luminancia));
      const pistas = new Map();
      pistas.set(
        ZX.DecodeHintType.POSSIBLE_FORMATS,
        this.formatos.map((f) => FORMATOS[f])
      );
      // Los códigos de barras 1D se leen mejor con el modo insistente.
      pistas.set(ZX.DecodeHintType.TRY_HARDER, true);

      const lector = new ZX.MultiFormatReader();
      lector.setHints(pistas);

      try {
        const resultado = lector.decode(imagen);
        const puntos = resultado.getResultPoints() || [];
        let caja = null;
        if (puntos.length) {
          const xs = puntos.map((p) => p.getX());
          const ys = puntos.map((p) => p.getY());
          const x0 = Math.min(...xs);
          const x1 = Math.max(...xs);
          const y0 = Math.min(...ys);
          const y1 = Math.max(...ys);

          // En 1D los puntos marcan la línea leída, no la altura de las barras:
          // se abre una banda vertical para que el recuadro sea visible.
          const altoBanda = Math.max(y1 - y0, altoLienzo * 0.22);
          const centroY = (y0 + y1) / 2;
          const top = Math.max(0, centroY - altoBanda / 2);

          caja = {
            x: x0 / escala,
            y: top / escala,
            width: Math.max(1, (x1 - x0) / escala),
            height: Math.min(alto - top / escala, altoBanda / escala),
          };
        }
        return [
          {
            rawValue: resultado.getText(),
            format: nombreFormato(resultado.getBarcodeFormat()),
            boundingBox: caja,
          },
        ];
      } catch (error) {
        // No se encontró un código en este cuadro: es lo normal entre lecturas.
        return [];
      } finally {
        lector.reset();
      }
    }
  }

  window.__zxingPolyfill = true;
  window.BarcodeDetector = DetectorZXing;
})();
