/**
 * Lector de códigos de barras con encuadre visual.
 *
 * Dos motores, misma interfaz:
 *
 * 1. `BarcodeDetector` (nativo). En Android y ChromeOS detecta EAN/UPC con mucha
 *    más precisión y velocidad que una librería en JavaScript, y devuelve la caja
 *    del código, que es justo lo que hace falta para enmarcarlo.
 * 2. QuaggaJS (respaldo). Se usa cuando el navegador no tiene detector nativo,
 *    como Safari en iOS.
 *
 * La pantalla muestra tres señales:
 * - Una guía fija para saber dónde poner el código.
 * - Un recuadro verde con esquinas cuando el código **está a la vista**, aunque
 *   todavía no se haya decodificado: así quien opera sabe que está apuntando bien.
 * - Un destello más marcado con un tilde cuando la lectura se confirma.
 *
 * Uso:
 *   const lector = window.BarcodeScanner({ stage, onCode, onError });
 *   lector.start();
 *   lector.stop();
 */

(function () {
  "use strict";

  const FORMATOS = ["ean_13", "ean_8", "upc_a", "upc_e", "code_128"];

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

  /** Traduce el error del navegador a una instrucción concreta para la persona. */
  function cameraErrorText(error) {
    // Se miran nombre y mensaje: los errores propios del lector llevan la causa
    // en el mensaje ("TiempoDeEspera") y los del navegador en el nombre.
    const name = [error && error.name, error && error.message].filter(Boolean).join(" ");
    if (name.includes("NotAllowed") || name.includes("Security")) {
      return "No diste permiso para la cámara. Activalo en el candado de la barra y recargá, o escribí el código a mano.";
    }
    if (name.includes("NotFound") || name.includes("DevicesNotFound") || name.includes("SinCamara")) {
      return "Este dispositivo no tiene cámara disponible. Escribí el código a mano.";
    }
    if (name.includes("NotReadable") || name.includes("TrackStart")) {
      return "La cámara está ocupada por otra aplicación. Cerrala y volvé a intentar.";
    }
    if (name.includes("Overconstrained")) {
      return "La cámara no acepta la configuración pedida. Probá de nuevo o escribí el código.";
    }
    if (name.includes("SinSoporte")) {
      return "Este navegador no permite usar la cámara. Escribí el código a mano o probá con uno actualizado.";
    }
    if (name.includes("TiempoDeEspera")) {
      return "La cámara no respondió a tiempo. Revisá el permiso en el candado de la barra y volvé a intentar, o escribí el código.";
    }
    return "No pudimos abrir la cámara (" + (name || "error desconocido") + "). Escribí el código a mano.";
  }

  /**
   * Crea un lector sobre un contenedor.
   *
   * @param {object} options
   * @param {HTMLElement} options.stage  contenedor donde se inyecta el video
   * @param {(code: string) => void} options.onCode  código válido y no repetido
   * @param {(error: Error) => void} options.onError  fallo real, con causa
   * @param {() => void} [options.onCandidate]  zona candidata a la vista
   */
  function createScanner(options) {
    const stage = options.stage;
    const onCode = options.onCode || function () {};
    const onError = options.onError || function () {};
    const onCandidate = options.onCandidate || function () {};

    let active = false;
    let generacion = 0;
    let backend = "—";
    let overlay = null;
    let guia = null;
    let clearTimer = null;
    let flashHasta = 0;
    let last = { code: "", at: 0 };
    let lastError = "";
    let initTimer = null;
    let dispositivosVistos = [];
    let camaraElegidaId = "";
    let brilloVideo = null;

    // Motor nativo
    let stream = null;
    let detector = null;
    let rafId = null;
    let video = null;
    let ultimoEscaneo = 0;
    let suave = null; // caja suavizada, en coordenadas de video
    let visto = 0; // última vez que se vio un código
    let erroresNativo = 0;

    // Motor Quagga
    let handlersBound = false;
    let ultimaCajaQuagga = null;
    let vistoQuagga = 0;

    // Diagnóstico (?debug=1)
    const debugActivo = new URLSearchParams(window.location.search).get("debug") === "1";
    let debugEl = null;
    let debugTimer = null;
    let frames = 0;
    let reads = 0;

    /* ----------------------------- diagnóstico ----------------------------- */

    function debugTexto() {
      const v = stage.querySelector("video");
      const rect = stage.getBoundingClientRect();
      const pista =
        v && v.srcObject && v.srcObject.getVideoTracks ? v.srcObject.getVideoTracks()[0] : null;
      const ajustes = (pista && pista.getSettings && pista.getSettings()) || {};
      const estiloVideo = v ? getComputedStyle(v) : null;
      if (v && v.readyState >= 2) {
        // Se mide el frame real: si el brillo es 0, la cámara entrega negro;
        // si es alto, el problema es de pintado del navegador.
        try {
          const muestra = document.createElement("canvas");
          muestra.width = 16;
          muestra.height = 16;
          const ctxMuestra = muestra.getContext("2d", { willReadFrequently: true });
          ctxMuestra.drawImage(v, 0, 0, 16, 16);
          const datos = ctxMuestra.getImageData(0, 0, 16, 16).data;
          let suma = 0;
          for (let i = 0; i < datos.length; i += 4) {
            suma += (datos[i] + datos[i + 1] + datos[i + 2]) / 3;
          }
          brilloVideo = Math.round(suma / (datos.length / 4));
        } catch (error) {
          brilloVideo = "?";
        }
      }
      const rectCentro = stage.getBoundingClientRect();
      const encima = document.elementFromPoint(
        rectCentro.left + rectCentro.width / 2,
        rectCentro.top + rectCentro.height / 2
      );
      let alfaCentro = "—";
      if (overlay) {
        try {
          alfaCentro = String(
            overlay
              .getContext("2d")
              .getImageData(Math.floor(overlay.width / 2), Math.floor(overlay.height / 2), 1, 1).data[3]
          );
        } catch (error) {
          alfaCentro = "?";
        }
      }
      return [
        "seguro (https): " + (window.isSecureContext ? "sí" : "NO"),
        "motor: " + backend,
        "librería Quagga: " + (typeof window.Quagga === "undefined" ? "no cargada" : "ok"),
        "cámara: " + (active ? "encendida" : "apagada"),
        "cámara física: " + (ajustes.facingMode || "—") + " · " + ((pista && pista.label) || "sin etiqueta"),
        "dispositivos: " + (dispositivosVistos.join(" | ") || "—"),
        "ZXing: " + (typeof window.ZXing === "undefined"
          ? "no cargado"
          : window.__zxingPolyfill
            ? "ok"
            : "cargado, adaptador falló: " + (window.__zxingError || "sin detalle")),
        "estado: " + (stage.dataset.estado || "—"),
        "video: " + (v
          ? (v.videoWidth || 0) + "x" + (v.videoHeight || 0) +
            " · listo=" + (v.readyState || 0) + (v.paused ? " · pausado" : "") +
            " · t=" + (v.currentTime || 0).toFixed(1)
          : "sin elemento"),
        "video css: opacidad " + (estiloVideo ? estiloVideo.opacity : "—") +
          " · filtro " + (estiloVideo ? estiloVideo.filter : "—"),
        "encima: " + (encima ? encima.tagName + "." + (encima.className || "") : "—"),
        "centro alfa: " + alfaCentro,
        "brillo video: " + (brilloVideo === null ? "—" : brilloVideo),
        "área: " + Math.round(rect.width) + "x" + Math.round(rect.height),
        "cuadros procesados: " + frames,
        "lecturas: " + reads,
        "último código: " + (last.code || "—"),
        "último error: " + (lastError || "—"),
      ].join("\n");
    }

    function pintarDebug() {
      if (!debugActivo) return;
      if (!debugEl) {
        debugEl = document.createElement("pre");
        debugEl.className = "scanner-debug";
        debugEl.setAttribute("aria-live", "polite");
        (stage.parentElement || document.body).appendChild(debugEl);
      }
      debugEl.textContent = debugTexto();
    }

    /* ------------------------- capa gráfica (encuadre) ---------------------- */

    function ensureElementos() {
      if (!guia) {
        guia = document.createElement("div");
        guia.className = "scanner-guide";
        guia.setAttribute("aria-hidden", "true");
        stage.appendChild(guia);
      }
      if (!overlay) {
        overlay = document.createElement("canvas");
        overlay.className = "scanner-overlay";
        overlay.setAttribute("aria-hidden", "true");
        stage.appendChild(overlay);
      }
      return overlay;
    }

    /**
     * Convierte coordenadas del video a la pantalla. El video se muestra con
     * `object-fit: cover`, así que hay recorte: se calcula escala y desplazamiento
     * reales en vez de suponer que coinciden.
     */
    function mapBox(box, v) {
      const rect = stage.getBoundingClientRect();
      const vw = v.videoWidth || rect.width;
      const vh = v.videoHeight || rect.height;
      const scale = Math.max(rect.width / vw, rect.height / vh);
      return {
        x: box.x * scale + (rect.width - vw * scale) / 2,
        y: box.y * scale + (rect.height - vh * scale) / 2,
        w: box.width * scale,
        h: box.height * scale,
        rect: rect,
      };
    }

    /** Suaviza la caja para que el recuadro no tiemble con cada cuadro. */
    function suavizar(box) {
      const factor = 0.35;
      if (!suave) {
        suave = { x: box.x, y: box.y, width: box.width, height: box.height };
      } else {
        suave = {
          x: suave.x + (box.x - suave.x) * factor,
          y: suave.y + (box.y - suave.y) * factor,
          width: suave.width + (box.width - suave.width) * factor,
          height: suave.height + (box.height - suave.height) * factor,
        };
      }
      return suave;
    }

    function esquinas(ctx, x, y, w, h) {
      const largo = Math.max(10, Math.min(w, h) * 0.28);
      ctx.beginPath();
      ctx.moveTo(x, y + largo);
      ctx.lineTo(x, y);
      ctx.lineTo(x + largo, y);
      ctx.moveTo(x + w - largo, y);
      ctx.lineTo(x + w, y);
      ctx.lineTo(x + w, y + largo);
      ctx.moveTo(x + w, y + h - largo);
      ctx.lineTo(x + w, y + h);
      ctx.lineTo(x + w - largo, y + h);
      ctx.moveTo(x + largo, y + h);
      ctx.lineTo(x, y + h);
      ctx.lineTo(x, y + h - largo);
      ctx.stroke();
    }

    function tachar(ctx, cx, cy) {
      // Tilde en un círculo, arriba a la derecha del código.
      ctx.fillStyle = "#22c55e";
      ctx.beginPath();
      ctx.arc(cx, cy, 11, 0, Math.PI * 2);
      ctx.fill();
      ctx.strokeStyle = "#fff";
      ctx.lineWidth = 2.5;
      ctx.beginPath();
      ctx.moveTo(cx - 5, cy);
      ctx.lineTo(cx - 1, cy + 4);
      ctx.lineTo(cx + 5, cy - 4);
      ctx.stroke();
    }

    /**
     * Dibuja el recuadro sobre el código.
     *
     * @param {object} box  caja en coordenadas de video
     * @param {boolean} confirmado  true cuando la lectura ya se decodificó
     */
    function pintarRecuadro(box, confirmado) {
      const v = stage.querySelector("video");
      if (!v || !box) return;
      const canvas = ensureElementos();
      const { x, y, w, h, rect } = mapBox(suavizar(box), v);
      const dpr = window.devicePixelRatio || 1;

      canvas.width = Math.round(rect.width * dpr);
      canvas.height = Math.round(rect.height * dpr);
      canvas.style.width = rect.width + "px";
      canvas.style.height = rect.height + "px";

      const ctx = canvas.getContext("2d");
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.clearRect(0, 0, rect.width, rect.height);

      // La atenuación se mantiene solo en el detector nativo de Android. En ZXing
      // o Quagga una caja mal mapeada oscurecía todo el visor y parecía que la
      // cámara se apagaba a los 1-2 segundos. Allí se dibuja solo el marco.
      if (confirmado && backend === "BarcodeDetector (nativo)") {
        ctx.fillStyle = "rgba(0, 0, 0, 0.38)";
        ctx.fillRect(0, 0, rect.width, rect.height);
        ctx.clearRect(x, y, w, h);
      }

      ctx.strokeStyle = "#22c55e";
      ctx.lineWidth = confirmado ? 2.5 : 2;
      ctx.strokeRect(x, y, w, h);
      ctx.lineWidth = confirmado ? 6 : 4;
      esquinas(ctx, x, y, w, h);
      if (confirmado) tachar(ctx, Math.min(x + w, rect.width - 14), Math.max(y, 14));
    }

    function limpiar() {
      if (!overlay) return;
      overlay.getContext("2d").clearRect(0, 0, overlay.width, overlay.height);
    }

    /* --------------------------- motor nativo ------------------------------ */

    function pararStream() {
      if (rafId) {
        cancelAnimationFrame(rafId);
        rafId = null;
      }
      if (stream) {
        stream.getTracks().forEach(function (track) {
          track.stop();
        });
        stream = null;
      }
      if (video) {
        video.srcObject = null;
        video = null;
      }
      detector = null;
    }

    function leerCodigo(lectura) {
      const code = lectura.rawValue;
      const box = lectura.boundingBox
        ? {
            x: lectura.boundingBox.x,
            y: lectura.boundingBox.y,
            width: lectura.boundingBox.width,
            height: lectura.boundingBox.height,
          }
        : null;

      // El encuadre se dibuja por PRESENCIA: aunque el código todavía no se pueda
      // validar, la persona ve que la cámara está apuntando a un código de barras
      // y no a otra cosa.
      if (box) pintarRecuadro(box, false);

      if (!code || !isValidEan13(code)) return;
      if (box) {
        pintarRecuadro(box, true);
        flashHasta = Date.now() + 1200;
      }
      const now = Date.now();
      if (code === last.code && now - last.at < 1500) return;
      last = { code: code, at: now };
      reads += 1;
      pintarDebug();
      if (navigator.vibrate) navigator.vibrate(60);
      onCode(code);
    }

    async function bucleNativo(ts) {
      if (!active) return;
      rafId = requestAnimationFrame(bucleNativo);
      if (ts - ultimoEscaneo < 110) return;
      ultimoEscaneo = ts;
      if (!video || video.readyState < 2 || !detector) return;
      frames += 1;
      try {
        const lecturas = await detector.detect(video);
        if (!active) return;
        if (lecturas.length) {
          visto = Date.now();
          onCandidate();
          leerCodigo(lecturas[0]);
        } else if (Date.now() - visto > 350 && Date.now() > flashHasta) {
          limpiar();
        }
      } catch (error) {
        // Un cuadro ilegible es normal. Muchos seguidos significan que el detector
        // nativo de este equipo no sirve: se cambia al respaldo sin recargar.
        erroresNativo += 1;
        if (erroresNativo > 15) {
          lastError = "nativo inestable, se pasa a Quagga";
          generacion += 1;
          active = false;
          pararStream();
          stage.innerHTML = "";
          overlay = null;
          guia = null;
          iniciarQuagga(generacion);
        }
      }
    }

    /**
     * Abre la cámara trasera.
     *
     * En algunas tablets Android `facingMode: ideal` elige la frontal. Se pide
     * primero la trasera de forma exacta; si el equipo no declara ese modo, se
     * busca por etiqueta entre los dispositivos y, como último recurso, se deja la
     * que el navegador haya abierto.
     *
     * @returns {Promise<MediaStream>} flujo de la cámara elegida.
     */
    async function abrirCamara() {
      const base = { width: { ideal: 1280 }, height: { ideal: 720 } };
      const pedir = (extra) =>
        navigator.mediaDevices.getUserMedia({
          audio: false,
          // Object.assign y no spread: hay WebViews viejos que no aceptan `{...x}`
          // y el archivo entero dejaba de ejecutarse (el botón decía "lector no cargó").
          video: Object.assign({}, base, extra),
        });

      /** Devuelve true si es trasera, false si es frontal, null si no lo informa. */
      function esTrasera(stream) {
        const pista = stream.getVideoTracks()[0];
        const ajustes = (pista && pista.getSettings && pista.getSettings()) || {};
        const etiqueta = (pista && pista.label) || "";
        if (ajustes.facingMode === "environment") return true;
        if (ajustes.facingMode === "user") return false;
        if (/back|rear|environment|trasera|posterior/i.test(etiqueta)) return true;
        if (/front|user|selfie|frontal/i.test(etiqueta)) return false;
        return null;
      }

      /** Prueba los dispositivos hasta encontrar uno que se identifique como trasero. */
      async function probarDispositivos(actual) {
        let equipos = [];
        try {
          equipos = await navigator.mediaDevices.enumerateDevices();
        } catch (error) {
          return null;
        }
        const camaras = equipos.filter((equipo) => equipo.kind === "videoinput");
        const traseras = camaras.filter((equipo) =>
          /back|rear|environment|trasera|posterior/i.test(equipo.label)
        );
        const otras = camaras.filter(
          (equipo) => !/back|rear|environment|trasera|posterior/i.test(equipo.label)
        );
        // Primero las que se anuncian como traseras; después el resto.
        const orden = traseras.concat(otras).slice(0, 4);

        for (const camara of orden) {
          if (!camara.deviceId || camara.deviceId === actual) continue;
          let prueba;
          try {
            // Sin width/height: pedir 1280x720 a la cámara trasera de una tablet
            // vieja puede fallar por restricciones y hacía que se descartara.
            prueba = await navigator.mediaDevices.getUserMedia({
              audio: false,
              video: { deviceId: { exact: camara.deviceId } },
            });
          } catch (error) {
            continue;
          }
          if (esTrasera(prueba) === true) {
            camaraElegidaId = camara.deviceId;
            return prueba;
          }
          prueba.getTracks().forEach((t) => t.stop());
        }
        return null;
      }

      const refrescarDispositivos = function () {
        if (!navigator.mediaDevices.enumerateDevices) return;
        navigator.mediaDevices
          .enumerateDevices()
          .then(function (equipos) {
            dispositivosVistos = equipos
              .filter(function (equipo) {
                return equipo.kind === "videoinput";
              })
              .map(function (equipo, indice) {
                return indice + ": " + (equipo.label || equipo.deviceId || "sin nombre");
              });
            pintarDebug();
          })
          .catch(function () {
            /* sin lista: se sigue igual */
          });
      };

      let abierta;
      try {
        abierta = await pedir({ facingMode: { exact: "environment" } });
      } catch (error) {
        const nombre = (error && error.name) || "";
        // Si el permiso fue negado no se insiste: volver a pedirlo no cambia nada.
        if (!/Overconstrained|NotFound|NotReadable|TypeError/.test(nombre)) throw error;
        abierta = await pedir({ facingMode: { ideal: "environment" } });
      }

      refrescarDispositivos();
      if (esTrasera(abierta) === true) {
        const pistaOk = abierta.getVideoTracks()[0];
        const ajustesOk = (pistaOk && pistaOk.getSettings && pistaOk.getSettings()) || {};
        camaraElegidaId = ajustesOk.deviceId || "";
        if (!camaraElegidaId) {
          // En algunas tablets getSettings no trae deviceId: se busca por etiqueta.
          try {
            const equipos = await navigator.mediaDevices.enumerateDevices();
            const etiqueta = (pistaOk && pistaOk.label) || "";
            const coincidencia = equipos
              .filter(function (equipo) {
                return equipo.kind === "videoinput";
              })
              .filter(function (equipo) {
                return etiqueta && equipo.label === etiqueta;
              })[0];
            if (coincidencia) camaraElegidaId = coincidencia.deviceId || "";
          } catch (error) {
            /* sin id: Quagga usará facingMode */
          }
        }
        return abierta;
      }

      // No se pudo confirmar que sea trasera: se libera y se prueban los equipos.
      const pista = abierta.getVideoTracks()[0];
      const actual = (pista && pista.getSettings && pista.getSettings().deviceId) || "";
      abierta.getTracks().forEach((t) => t.stop());

      const trasera = await probarDispositivos(actual);
      if (trasera) return trasera;

      camaraElegidaId = actual;
      // No apareció una trasera: se reabre la que había (por id si se conoce).
      return pedir(
        actual ? { deviceId: { exact: actual } } : { facingMode: { ideal: "environment" } }
      );
    }

    async function iniciarNativo(gen) {
      const soportados = await window.BarcodeDetector.getSupportedFormats();
      const formatos = FORMATOS.filter(function (f) {
        return soportados.includes(f);
      });
      if (!formatos.length) throw new Error("SinFormatos");
      detector = new window.BarcodeDetector({ formats: formatos });

      stream = await abrirCamara();
      if (gen !== generacion) {
        stream.getTracks().forEach(function (t) {
          t.stop();
        });
        return;
      }

      video = document.createElement("video");
      video.setAttribute("playsinline", "true");
      video.setAttribute("muted", "true");
      video.muted = true;
      video.srcObject = stream;
      stage.appendChild(video);
      await video.play();

      if (gen !== generacion) return;
      active = true;
      stage.dataset.estado = "listo";
      if (initTimer) {
        clearTimeout(initTimer);
        initTimer = null;
      }
      ensureElementos();
      pintarDebug();
      if (debugActivo && !debugTimer) debugTimer = setInterval(pintarDebug, 500);
      rafId = requestAnimationFrame(bucleNativo);
    }

    /* --------------------------- motor Quagga ------------------------------ */

    function bindQuagga() {
      if (handlersBound) return;
      handlersBound = true;

      window.Quagga.onProcessed(function (result) {
        if (!active || backend !== "Quagga") return;
        frames += 1;
        const candidatos =
          result && result.boxes ? result.boxes.filter((box) => box !== result.box) : [];
        if (!candidatos.length) {
          // Se sostiene el último recuadro medio segundo: sin esto parpadea,
          // porque el localizador no encuentra cajas en todos los cuadros.
          if (ultimaCajaQuagga && Date.now() - vistoQuagga < 600) {
            if (Date.now() > flashHasta) pintarRecuadro(ultimaCajaQuagga, false);
          } else if (Date.now() > flashHasta) {
            limpiar();
          }
          return;
        }
        onCandidate();
        vistoQuagga = Date.now();
        // Se enmarca el candidato más grande: es el que está más cerca.
        const mayor = candidatos.reduce(function (a, b) {
          return b.width * b.height > a.width * a.height ? b : a;
        });
        ultimaCajaQuagga = mayor;
        if (Date.now() > flashHasta) pintarRecuadro(mayor, false);
      });

      window.Quagga.onDetected(function (result) {
        if (!active || backend !== "Quagga") return;
        const code = result && result.codeResult && result.codeResult.code;
        if (!code) return;
        if (result.box) pintarRecuadro(result.box, true);
        flashHasta = Date.now() + 1200;
        if (!isValidEan13(code)) return;
        const now = Date.now();
        if (code === last.code && now - last.at < 1500) return;
        last = { code: code, at: now };
        reads += 1;
        pintarDebug();
        if (navigator.vibrate) navigator.vibrate(60);
        onCode(code);
      });
    }

    async function iniciarQuagga(gen) {
      backend = "Quagga";
      bindQuagga();

      // Se resuelve primero la cámara trasera y se guarda su deviceId; si se deja
      // solo `facingMode`, Quagga elige la frontal en algunas tablets.
      var deviceId = "";
      try {
        var prueba = await abrirCamara();
        var pista = prueba.getVideoTracks()[0];
        deviceId =
          camaraElegidaId ||
          (pista && pista.getSettings && pista.getSettings().deviceId) ||
          "";
        prueba.getTracks().forEach(function (t) {
          t.stop();
        });
      } catch (error) {
        /* sin permiso o sin cámara: Quagga informará el error */
      }
      if (gen !== generacion) return;

      var restricciones = {
        facingMode: { ideal: "environment" },
        width: { ideal: 1280 },
        height: { ideal: 720 },
      };
      if (deviceId) {
        delete restricciones.facingMode;
        restricciones.deviceId = { exact: deviceId };
      }

      window.Quagga.init(
        {
          inputStream: {
            type: "LiveStream",
            target: stage,
            // Resolución alta: con 320x240 los códigos chicos no se decodifican.
            constraints: restricciones,
          },
          locator: { patchSize: "medium", halfSample: false },
          decoder: {
            readers: ["ean_reader", "ean_8_reader", "upc_reader"],
            multiple: false,
          },
          locate: true,
          frequency: 10,
        },
        function (error) {
          if (error) {
            fallar(error);
            return;
          }
          if (gen !== generacion) {
            window.Quagga.stop();
            return;
          }
          if (initTimer) {
            clearTimeout(initTimer);
            initTimer = null;
          }
          window.Quagga.start();
          active = true;
          stage.dataset.estado = "listo";
          ensureElementos();
          pintarDebug();
          if (debugActivo && !debugTimer) debugTimer = setInterval(pintarDebug, 500);
        }
      );
    }

    /* ------------------------------ ciclo de vida -------------------------- */

    function fallar(error) {
      // Cancela cualquier decisión pendiente (por ejemplo, la carga del detector).
      generacion += 1;
      if (initTimer) {
        clearTimeout(initTimer);
        initTimer = null;
      }
      lastError = [error && error.name, error && error.message].filter(Boolean).join(": ");
      active = false;
      stage.classList.remove("is-active");
      delete stage.dataset.estado;
      stage.innerHTML = "";
      overlay = null;
      guia = null;
      pararStream();
      pintarDebug();
      onError(error);
    }

    function start() {
      if (active) return;
      generacion += 1;
      const gen = generacion;

      stage.classList.add("is-active");
      stage.dataset.estado = "encendiendo";
      ensureElementos();
      pintarDebug();

      // 12 s: hay navegadores que nunca contestan al pedido de cámara y la
      // pantalla quedaría en "Encendiendo…" para siempre.
      initTimer = setTimeout(function () {
        if (!active) fallar(new Error("TiempoDeEspera"));
      }, 12000);

      // En iOS el detector ZXing se carga aparte. Se espera esa carga para no
      // arrancar con Quagga por una carrera; en Android la promesa ya está resuelta.
      const decidir = function () {
        if (gen !== generacion || active) return;
        const nativo =
          typeof window.BarcodeDetector !== "undefined" &&
          typeof window.BarcodeDetector.getSupportedFormats === "function";

        if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
          fallar(new Error("SinSoporte"));
          return;
        }

        if (nativo) {
          backend = window.__zxingPolyfill
            ? "BarcodeDetector (ZXing)"
            : "BarcodeDetector (nativo)";
          iniciarNativo(gen).catch(function (error) {
            if (gen !== generacion || active) return;
            const nombre = (error && error.name) || "";
            // Si la cámara no abrió, reintentar con otra librería no aporta: se informa.
            if (/NotAllowed|NotFound|NotReadable|Overconstrained|Security/.test(nombre)) {
              fallar(error);
              return;
            }
            // El detector no sirve en este equipo: se usa Quagga.
            backend = "Quagga (respaldo)";
            iniciarQuagga(gen).catch(function () {
              if (gen === generacion) fallar(error);
            });
          });
        } else {
          iniciarQuagga(gen).catch(function (error) {
            if (gen === generacion) fallar(error);
          });
        }
      };

      // Se espera la carga del detector. El cargador resuelve también si falla y
      // el límite de 12 s de la cámara evita quedarse esperando para siempre.
      const listo = window.__detectorListo || Promise.resolve();
      Promise.resolve(listo).then(decidir, decidir);
    }

    function stop() {
      generacion += 1;
      if (initTimer) {
        clearTimeout(initTimer);
        initTimer = null;
      }
      if (debugTimer) {
        clearInterval(debugTimer);
        debugTimer = null;
      }
      if (backend.indexOf("Quagga") === 0 && typeof window.Quagga !== "undefined") {
        try {
          window.Quagga.stop();
        } catch (error) {
          /* ya estaba detenido */
        }
      }
      pararStream();
      active = false;
      stage.classList.remove("is-active");
      delete stage.dataset.estado;
      stage.innerHTML = "";
      overlay = null;
      guia = null;
      suave = null;
      ultimaCajaQuagga = null;
      vistoQuagga = 0;
      flashHasta = 0;
    }

    return {
      start: start,
      stop: stop,
      isActive: function () {
        return active;
      },
    };
  }

  document.documentElement.dataset.scannerReady = "1";
  window.BarcodeScanner = createScanner;
  window.isValidEan13 = isValidEan13;
  window.cameraErrorText = cameraErrorText;
})();
