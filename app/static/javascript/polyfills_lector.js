/**
 * Compatibilidad para ZXing en navegadores viejos.
 *
 * La librería usa APIs de ES2015 en adelante. En un WebView antiguo una sola de
 * ellas faltando hace que su inicialización se corte y el detector no quede
 * registrado. Estas son las que ZXing necesita y son fáciles de completar sin
 * librerías externas. Se carga solo cuando el navegador no trae `BarcodeDetector`.
 */

(function () {
  "use strict";

  // ZXing referencia `globalThis` directamente; en WebViews viejos no existe.
  if (typeof globalThis === "undefined") {
    window.globalThis = window;
  }

  if (!Object.assign) {
    Object.assign = function (destino) {
      if (destino == null) throw new TypeError("No se puede convertir undefined o null");
      var salida = Object(destino);
      for (var i = 1; i < arguments.length; i += 1) {
        var origen = arguments[i];
        if (origen == null) continue;
        for (var clave in origen) {
          if (Object.prototype.hasOwnProperty.call(origen, clave)) salida[clave] = origen[clave];
        }
      }
      return salida;
    };
  }

  if (!Array.from) {
    Array.from = function (parecido, transformar) {
      var salida = [];
      if (parecido == null) return salida;
      var largo = Number(parecido.length) || 0;
      for (var i = 0; i < largo; i += 1) {
        salida.push(transformar ? transformar(parecido[i], i) : parecido[i]);
      }
      return salida;
    };
  }

  if (!Array.prototype.find) {
    Array.prototype.find = function (prueba) {
      for (var i = 0; i < this.length; i += 1) {
        if (prueba(this[i], i, this)) return this[i];
      }
      return undefined;
    };
  }

  if (!Array.prototype.includes) {
    Array.prototype.includes = function (buscado) {
      for (var i = 0; i < this.length; i += 1) {
        if (this[i] === buscado) return true;
      }
      return false;
    };
  }

  if (!Array.prototype.fill) {
    Array.prototype.fill = function (valor, desde, hasta) {
      var fin = hasta === undefined ? this.length : hasta;
      for (var i = desde || 0; i < fin; i += 1) this[i] = valor;
      return this;
    };
  }

  if (!String.prototype.includes) {
    String.prototype.includes = function (buscado) {
      return this.indexOf(buscado) !== -1;
    };
  }

  if (!String.prototype.startsWith) {
    String.prototype.startsWith = function (buscado) {
      return this.substr(0, String(buscado).length) === String(buscado);
    };
  }

  if (!String.prototype.endsWith) {
    String.prototype.endsWith = function (buscado) {
      var texto = String(this);
      var buscadoTexto = String(buscado);
      return texto.substr(texto.length - buscadoTexto.length) === buscadoTexto;
    };
  }

  if (!String.prototype.padStart) {
    String.prototype.padStart = function (largo, relleno) {
      var texto = String(this);
      var con = relleno === undefined ? " " : String(relleno);
      while (texto.length < largo) texto = con + texto;
      return texto;
    };
  }

  if (!Object.entries) {
    Object.entries = function (objeto) {
      var salida = [];
      for (var clave in objeto) {
        if (Object.prototype.hasOwnProperty.call(objeto, clave)) salida.push([clave, objeto[clave]]);
      }
      return salida;
    };
  }

  if (!Object.values) {
    Object.values = function (objeto) {
      var salida = [];
      for (var clave in objeto) {
        if (Object.prototype.hasOwnProperty.call(objeto, clave)) salida.push(objeto[clave]);
      }
      return salida;
    };
  }

  if (!Math.trunc) {
    Math.trunc = function (numero) {
      return numero < 0 ? Math.ceil(numero) : Math.floor(numero);
    };
  }

  if (!Number.isInteger) {
    Number.isInteger = function (numero) {
      return typeof numero === "number" && isFinite(numero) && Math.floor(numero) === numero;
    };
  }

  // ZXing decodifica texto con TextDecoder; en navegadores sin él se usa un
  // decodificador UTF-8 mínimo, suficiente para los códigos de barras.
  if (typeof TextDecoder === "undefined") {
    window.TextDecoder = function () {};
    window.TextDecoder.prototype.decode = function (entrada) {
      var bytes = entrada instanceof Uint8Array ? entrada : new Uint8Array(entrada);
      var salida = "";
      for (var i = 0; i < bytes.length; i += 1) {
        var byte = bytes[i];
        if (byte < 128) {
          salida += String.fromCharCode(byte);
        } else if (byte > 191 && byte < 224) {
          salida += String.fromCharCode(((byte & 31) << 6) | (bytes[i + 1] & 63));
          i += 1;
        } else if (byte > 239 && byte < 365) {
          var punto =
            ((byte & 7) << 18) | ((bytes[i + 1] & 63) << 12) | ((bytes[i + 2] & 63) << 6) | (bytes[i + 3] & 63);
          punto -= 65536;
          salida += String.fromCharCode(55296 + (punto >> 10), 56320 + (punto & 1023));
          i += 3;
        } else {
          salida += String.fromCharCode(((byte & 15) << 12) | ((bytes[i + 1] & 63) << 6) | (bytes[i + 2] & 63));
          i += 2;
        }
      }
      return salida;
    };
  }
})();
