/**
 * Genera el PDF del informe con portada sin número, índice en romanos y cuerpo
 * numerado desde 1.
 *
 * Chrome no sabe cambiar el estilo de numeración a mitad de documento. Por eso se
 * imprimen tres piezas y se unen:
 *
 * 1. Portada, sin pie.
 * 2. Índice, una página por vez con pie romano (i, ii, …).
 * 3. Cuerpo, con pie arábigo desde 1.
 *
 * Las páginas del índice salen del esquema (outline) que Chrome genera al imprimir
 * el cuerpo: los títulos de sección quedan asociados a su página real, sin calcular
 * nada a mano. La unión de PDFs se hace acá, sin librerías.
 *
 * Uso:
 *   node scripts/build_report.js
 *
 * Requisitos: Chrome en la ruta de abajo (o variable CHROME_PATH).
 */

"use strict";

const { spawn } = require("node:child_process");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");

const RAIZ = path.resolve(__dirname, "..");
const HTML = path.join(RAIZ, "docs", "report", "informe.html");
const PDF = path.join(RAIZ, "docs", "report", "Informe-Migracion.pdf");
const CHROME =
  process.env.CHROME_PATH || "C:/Program Files/Google/Chrome/Application/chrome.exe";
const PUERTO = 9333;

const PAGINA = {
  paperWidth: 8.27,
  paperHeight: 11.69,
  marginTop: 0.7087,
  marginBottom: 0.7874,
  marginLeft: 0.6299,
  marginRight: 0.6299,
};

const ESTILO_PIE =
  "width:100%; font-family:'Segoe UI', Arial, sans-serif; font-size:8px; color:#8a8275;";

function pie(derecha) {
  return `
<div style="${ESTILO_PIE}">
  <table style="width:100%; border:0; border-collapse:collapse;"><tr>
    <td style="text-align:left;">Kiosco Serverless — Informe técnico de migración</td>
    <td style="text-align:right; padding-right:16mm;">${derecha}</td>
  </tr></table>
</div>`;
}

function esperar(ms) {
  return new Promise((resolver) => setTimeout(resolver, ms));
}

async function leerWs() {
  for (let intento = 0; intento < 40; intento += 1) {
    try {
      const r = await fetch(`http://127.0.0.1:${PUERTO}/json/version`);
      if (r.ok) return (await r.json()).webSocketDebuggerUrl;
    } catch (error) {
      /* Chrome todavía no levantó */
    }
    await esperar(250);
  }
  throw new Error("Chrome no respondió en el puerto " + PUERTO);
}

function conectar(url) {
  const ws = new WebSocket(url);
  const pendientes = new Map();
  let siguiente = 1;

  ws.addEventListener("message", (evento) => {
    const mensaje = JSON.parse(evento.data);
    if (!mensaje.id) return;
    const pendiente = pendientes.get(mensaje.id);
    if (!pendiente) return;
    pendientes.delete(mensaje.id);
    if (mensaje.error) pendiente.rechazar(new Error(JSON.stringify(mensaje.error)));
    else pendiente.resolver(mensaje.result);
  });

  return new Promise((resolver, rechazar) => {
    ws.addEventListener("open", () => {
      resolver({
        enviar(method, params = {}, sessionId) {
          const id = siguiente++;
          ws.send(JSON.stringify({ id, method, params, sessionId }));
          return new Promise((ok, mal) => pendientes.set(id, { resolver: ok, rechazar: mal }));
        },
        cerrar() {
          ws.close();
        },
      });
    });
    ws.addEventListener("error", rechazar);
  });
}

/* ----------------------------- PDF: lectura ------------------------------ */

/** Lee objetos, páginas y catálogo de un PDF generado por Chrome (xref clásica). */
function leerPdf(buf) {
  const texto = buf.toString("latin1");
  const fin = texto.lastIndexOf("startxref");
  if (fin < 0) throw new Error("PDF sin startxref");
  const xrefInicio = Number(texto.slice(fin).match(/startxref\s+(\d+)/)[1]);
  const xref = texto.slice(xrefInicio, fin);
  const offsets = [...xref.matchAll(/(\d{10})\s+\d{5}\s+n/g)]
    .map((m) => Number(m[1]))
    .sort((a, b) => a - b);

  const objetos = new Map();
  for (let i = 0; i < offsets.length; i += 1) {
    const desde = offsets[i];
    const hasta = i + 1 < offsets.length ? offsets[i + 1] : xrefInicio;
    const trozo = texto.slice(desde, hasta);
    const cabecera = trozo.match(/^(\d+)\s+0\s+obj/);
    if (!cabecera) continue;
    const cierre = trozo.lastIndexOf("endobj");
    objetos.set(Number(cabecera[1]), trozo.slice(cabecera[0].length, cierre));
  }

  // El trailer está antes de startxref.
  const trailer = texto.slice(Math.max(0, fin - 4096), fin).match(/trailer\s*<<([\s\S]*?)>>/);
  const root = Number(trailer[1].match(/\/Root\s+(\d+)\s+0\s+R/)[1]);
  const catalogo = objetos.get(root) || "";
  const pagesId = Number((catalogo.match(/\/Pages\s+(\d+)\s+0\s+R/) || [])[1]);

  const paginas = [];
  const visitar = (id) => {
    const cuerpo = objetos.get(id);
    if (!cuerpo) return;
    if (/\/Type\s*\/Pages\b/.test(cuerpo)) {
      const kids = cuerpo.match(/\/Kids\s*\[([\s\S]*?)\]/);
      if (kids) for (const k of kids[1].matchAll(/(\d+)\s+0\s+R/g)) visitar(Number(k[1]));
    } else if (/\/Type\s*\/Page(?![s])/.test(cuerpo)) {
      paginas.push(id);
    }
  };
  visitar(pagesId);

  return { objetos, paginas, catalogo };
}

/** Decodifica un texto PDF: literal con escapes u hex UTF-16BE. */
function textoPdf(valor) {
  if (valor.startsWith("<")) {
    const hex = valor.slice(1, -1).replace(/\s/g, "");
    let salida = "";
    for (let i = 0; i < hex.length; i += 4) {
      salida += String.fromCharCode(parseInt(hex.slice(i, i + 4), 16));
    }
    return salida;
  }
  const mapa = { n: "\n", r: "\r", t: "\t", b: "\b", f: "\f", "(": "(", ")": ")", "\\": "\\" };
  return valor.slice(1, -1).replace(/\\([nrtbf()\\]|[0-7]{1,3})/g, (todo, clave) =>
    /^[0-7]+$/.test(clave) ? String.fromCharCode(parseInt(clave, 8)) : mapa[clave] || clave
  );
}

/** Devuelve las secciones del esquema con su página (1-based) del cuerpo. */
function leerIndice(pdf) {
  const out = [];
  const idOutlines = (pdf.catalogo.match(/\/Outlines\s+(\d+)\s+0\s+R/) || [])[1];
  if (!idOutlines) return out;
  const raiz = pdf.objetos.get(Number(idOutlines)) || "";
  let actual = (raiz.match(/\/First\s+(\d+)\s+0\s+R/) || [])[1];
  const vistos = new Set();

  while (actual && !vistos.has(actual)) {
    vistos.add(actual);
    const cuerpo = pdf.objetos.get(Number(actual)) || "";
    const tituloCrudo = (cuerpo.match(/\/Title\s*(\((?:\\.|[^\\()])*\)|<[0-9A-Fa-f\s]+>)/) || [])[1];
    const destino =
      cuerpo.match(/\/Dest\s*\[\s*(\d+)\s+0\s+R/) ||
      cuerpo.match(/\/A\s*<<[\s\S]*?\/D\s*\[\s*(\d+)\s+0\s+R/);
    if (tituloCrudo && destino) {
      const titulo = textoPdf(tituloCrudo).trim();
      const pagina = pdf.paginas.indexOf(Number(destino[1]));
      if (pagina >= 0 && /^(\d+\.\s|Equipo y roles)/.test(titulo)) {
        out.push({ titulo, pagina: pagina + 1 });
      }
    }
    actual = (cuerpo.match(/\/Next\s+(\d+)\s+0\s+R/) || [])[1];
  }
  return out;
}

/* ----------------------------- PDF: escritura ---------------------------- */

/** Remapea referencias indirectas sin tocar el contenido de los streams. */
function reescribir(cuerpo, mapa) {
  const referencias = (parte) =>
    parte.replace(/(\d+)\s+0\s+R/g, (todo, n) => {
      const nuevo = mapa.get(Number(n));
      return nuevo ? `${nuevo} 0 R` : todo;
    });
  const inicio = cuerpo.indexOf("stream");
  if (inicio < 0) return referencias(cuerpo);
  const fin = cuerpo.indexOf("endstream", inicio);
  if (fin < 0) return cuerpo;
  return referencias(cuerpo.slice(0, inicio)) + cuerpo.slice(inicio, fin) + referencias(cuerpo.slice(fin));
}

/** Une varios PDFs en uno, en el orden recibido. */
function unir(documentos, enlaces = []) {
  let siguiente = 1;
  const mapas = documentos.map((doc) => {
    const mapa = new Map();
    for (const id of doc.objetos.keys()) mapa.set(id, siguiente++);
    return mapa;
  });

  const paginasId = siguiente;
  const catalogoId = siguiente + 1;
  const infoId = siguiente + 2;
  const salida = new Map();

  documentos.forEach((doc, i) => {
    for (const [id, cuerpo] of doc.objetos) {
      salida.set(mapas[i].get(id), reescribir(cuerpo, mapas[i]));
    }
  });

  const incluidas = [];
  documentos.forEach((doc, i) => {
    for (const id of doc.paginas) incluidas.push(mapas[i].get(id));
  });
  for (const id of incluidas) {
    salida.set(id, salida.get(id).replace(/\/Parent\s+\d+\s+0\s+R/, `/Parent ${paginasId} 0 R`));
  }

  salida.set(
    paginasId,
    `<< /Type /Pages /Kids [${incluidas.map((id) => `${id} 0 R`).join(" ")}] /Count ${incluidas.length} >>`
  );
  salida.set(catalogoId, `<< /Type /Catalog /Pages ${paginasId} 0 R >>`);

  const utf16 = (texto) =>
    Buffer.from("\uFEFF" + texto, "utf16le").swap16().toString("hex").toUpperCase();
  salida.set(
    infoId,
    `<< /Title <${utf16("Informe técnico de migración - Kiosco Serverless")}> ` +
      `/Author <${utf16("Florencia Sombra, Alexey Fernández Suárez")}> ` +
      "/Creator (scripts/build_report.js) >>"
  );

  // Enlaces internos: cada fila del índice apunta a la página de su sección.
  let ultimo = infoId;
  const anotaciones = new Map();
  for (const enlace of enlaces) {
    const destino = documentos[enlace.destinoDoc];
    const idDestino = mapas[enlace.destinoDoc].get(destino.paginas[enlace.destinoPagina]);
    const idPagina = mapas[enlace.docIndice].get(
      documentos[enlace.docIndice].paginas[enlace.paginaIndice]
    );
    if (!idDestino || !idPagina) continue;
    const idAnot = (ultimo += 1);
    const rect = enlace.rect.map((n) => n.toFixed(2)).join(" ");
    salida.set(
      idAnot,
      `<< /Type /Annot /Subtype /Link /Rect [${rect}] /Border [0 0 0] ` +
        `/Dest [${idDestino} 0 R /XYZ 0 842 0] >>`
    );
    if (!anotaciones.has(idPagina)) anotaciones.set(idPagina, []);
    anotaciones.get(idPagina).push(idAnot);
  }
  for (const [idPagina, ids] of anotaciones) {
    const pagina = salida.get(idPagina) || "";
    const lista = ids.map((id) => `${id} 0 R`).join(" ");
    salida.set(
      idPagina,
      /\/Annots\s*\[/.test(pagina)
        ? pagina.replace(/\/Annots\s*\[([^\]]*)\]/, (todo, dentro) => `/Annots [${dentro} ${lista}]`)
        : pagina.replace(/\s*>>\s*$/, ` /Annots [${lista}] >>`)
    );
  }

  let pdf = "%PDF-1.7\n%\xE2\xE3\xCF\xD3\n";
  const offsets = [];
  for (let id = 1; id <= ultimo; id += 1) {
    offsets[id] = Buffer.byteLength(pdf, "latin1");
    const contenido = salida.get(id);
    pdf += contenido === undefined ? `${id} 0 obj\nnull\nendobj\n` : `${id} 0 obj${contenido}endobj\n`;
  }
  const xref = Buffer.byteLength(pdf, "latin1");
  pdf += `xref\n0 ${ultimo + 1}\n0000000000 65535 f \n`;
  for (let id = 1; id <= ultimo; id += 1) {
    pdf += `${String(offsets[id]).padStart(10, "0")} 00000 n \n`;
  }
  pdf += `trailer\n<< /Size ${ultimo + 1} /Root ${catalogoId} 0 R /Info ${infoId} 0 R >>\nstartxref\n${xref}\n%%EOF\n`;
  return Buffer.from(pdf, "latin1");
}

/* -------------------------------- varias -------------------------------- */

function romano(numero) {
  const tabla = [
    [1000, "M"], [900, "CM"], [500, "D"], [400, "CD"], [100, "C"], [90, "XC"],
    [50, "L"], [40, "XL"], [10, "X"], [9, "IX"], [5, "V"], [4, "IV"], [1, "I"],
  ];
  let n = numero;
  let salida = "";
  for (const [valor, letra] of tabla) {
    while (n >= valor) {
      salida += letra;
      n -= valor;
    }
  }
  return salida;
}

function documentoHtml(css, cuerpoHtml, extraCss = "") {
  return `<!doctype html><html lang="es"><head><meta charset="utf-8"><style>${css}\n${extraCss}</style></head><body>${cuerpoHtml}</body></html>`;
}

function htmlIndice(entradas) {
  const filas = entradas
    .map(
      (e) =>
        `<tr><td class="titulo">${e.titulo}</td>` +
        `<td class="puntos"></td><td class="pagina">${e.pagina}</td></tr>`
    )
    .join("\n");
  return `<h1 class="indice-titulo">Índice</h1>
<table class="indice">
${filas}
</table>`;
}

const CSS_INDICE = `
  .indice-titulo { margin-top: 0; }
  table.indice { width: 100%; border-collapse: collapse; margin-top: 14pt; font-size: 10.5pt; }
  table.indice td { border: 0; padding: 4pt 0; vertical-align: bottom; }
  table.indice tr { page-break-inside: avoid; }
  table.indice .titulo { white-space: nowrap; padding-right: 4pt; }
  table.indice .puntos { border-bottom: 1px dotted #b8ae9c; width: 100%; }
  table.indice .pagina { text-align: right; width: 2.5em; padding-left: 4pt; }
`;

/* -------------------------------- build --------------------------------- */

async function main() {
  if (!fs.existsSync(CHROME)) throw new Error("No se encontró Chrome en " + CHROME);

  const fuente = fs.readFileSync(HTML, "utf8");
  const css = (fuente.match(/<style>([\s\S]*?)<\/style>/) || [])[1];
  const portada = (fuente.match(/<section class="cover">[\s\S]*?<\/section>/) || [])[0];
  if (!css || !portada) throw new Error("No se pudo separar portada y cuerpo de informe.html");
  const cuerpo = fuente.slice(fuente.indexOf(portada) + portada.length, fuente.lastIndexOf("</body>"));

  const temporal = (nombre) => path.join(RAIZ, "docs", "report", nombre);
  const archivos = {
    portada: temporal(".build-portada.html"),
    indice: temporal(".build-indice.html"),
    cuerpo: temporal(".build-cuerpo.html"),
  };
  fs.writeFileSync(archivos.portada, documentoHtml(css, portada));
  fs.writeFileSync(archivos.cuerpo, documentoHtml(css, cuerpo));

  const perfil = fs.mkdtempSync(path.join(os.tmpdir(), "informe-cdp-"));
  const chrome = spawn(
    CHROME,
    [
      "--headless=new",
      "--disable-gpu",
      `--remote-debugging-port=${PUERTO}`,
      `--user-data-dir=${perfil}`,
      "about:blank",
    ],
    { stdio: "ignore" }
  );

  try {
    const cdp = await conectar(await leerWs());
    const { targetId } = await cdp.enviar("Target.createTarget", { url: "about:blank" });
    const { sessionId } = await cdp.enviar("Target.attachToTarget", { targetId, flatten: true });
    const enviar = (method, params) => cdp.enviar(method, params, sessionId);
    await enviar("Page.enable");

    const imprimir = async (archivo, extra) => {
      await enviar("Page.navigate", { url: "file:///" + archivo.replace(/\\/g, "/") });
      await esperar(1800);
      const { data } = await enviar("Page.printToPDF", {
        printBackground: true,
        preferCSSPageSize: false,
        displayHeaderFooter: true,
        headerTemplate: "<span></span>",
        footerTemplate: pie(""),
        ...PAGINA,
        ...extra,
      });
      return Buffer.from(data, "base64");
    };

    // Portada: sin pie.
    const portadaPdf = await imprimir(archivos.portada, { displayHeaderFooter: false });

    // Cuerpo: pie arábigo desde 1 y esquema para saber dónde cae cada sección.
    const cuerpoPdf = await imprimir(archivos.cuerpo, {
      footerTemplate: pie('Página <span class="pageNumber"></span>'),
      generateDocumentOutline: true,
    });
    const docCuerpo = leerPdf(cuerpoPdf);
    const entradas = leerIndice(docCuerpo);
    if (!entradas.length) throw new Error("Chrome no generó el esquema del cuerpo");

    // Índice: se pagina solo, cada página lleva su romano y cada fila, su enlace.
    fs.writeFileSync(archivos.indice, documentoHtml(css, htmlIndice(entradas), CSS_INDICE));
    await enviar("Emulation.setDeviceMetricsOverride", {
      width: 673, // 178 mm de contenido a 96 dpi
      height: 1000,
      deviceScaleFactor: 1,
      mobile: false,
    });
    await enviar("Page.navigate", { url: "file:///" + archivos.indice.replace(/\\/g, "/") });
    await esperar(1500);
    const medido = await enviar("Runtime.evaluate", {
      expression:
        'JSON.stringify([...document.querySelectorAll("table.indice tr")].map((tr) => {' +
        " const r = tr.getBoundingClientRect();" +
        " return { top: r.top + window.scrollY, height: r.height }; }))",
      returnByValue: true,
    });
    const filas = JSON.parse(medido.result.value);
    await enviar("Emulation.clearDeviceMetricsOverride");
    if (filas.length !== entradas.length) {
      throw new Error(`El índice tiene ${filas.length} filas y ${entradas.length} secciones`);
    }

    const imprimirIndice = (extra) =>
      enviar("Page.printToPDF", {
        printBackground: true,
        preferCSSPageSize: false,
        displayHeaderFooter: true,
        headerTemplate: "<span></span>",
        footerTemplate: pie(""),
        ...PAGINA,
        ...extra,
      });

    const indiceBase = Buffer.from((await imprimirIndice({})).data, "base64");
    const totalIndice = leerPdf(indiceBase).paginas.length;
    const paginasIndice = [];
    for (let i = 1; i <= totalIndice; i += 1) {
      const { data } = await imprimirIndice({
        pageRanges: String(i),
        footerTemplate: pie("Índice " + romano(i).toLowerCase()),
      });
      paginasIndice.push(Buffer.from(data, "base64"));
    }

    // Rectángulos de cada fila en puntos PDF para las anotaciones de enlace.
    const PT = 72 / 96;
    const ALTO_PT = 841.89;
    const ANCHO_PT = 595.28;
    const MARGEN_SUP_PT = (18 * 72) / 25.4;
    const MARGEN_IZQ_PT = (16 * 72) / 25.4;
    const ALTO_CONTENIDO_PX = ((297 - 18 - 20) * 96) / 25.4;
    const enlaces = filas.map((fila, i) => {
      const paginaToc = Math.min(totalIndice - 1, Math.floor(fila.top / ALTO_CONTENIDO_PX));
      const top = fila.top - paginaToc * ALTO_CONTENIDO_PX;
      const y1 = ALTO_PT - MARGEN_SUP_PT - top * PT;
      const y0 = y1 - fila.height * PT;
      return {
        docIndice: 1 + paginaToc,
        paginaIndice: 0,
        rect: [MARGEN_IZQ_PT, y0, ANCHO_PT - MARGEN_IZQ_PT, y1],
        destinoDoc: 1 + totalIndice,
        destinoPagina: Math.min(docCuerpo.paginas.length - 1, entradas[i].pagina - 1),
      };
    });

    const documento = unir(
      [leerPdf(portadaPdf), ...paginasIndice.map(leerPdf), docCuerpo],
      enlaces
    );
    fs.writeFileSync(PDF, documento);

    // Verificación: cada enlace tiene que caer en la página que anuncia el índice.
    const finalDoc = leerPdf(documento);
    const destinos = [...finalDoc.objetos.values()]
      .filter((cuerpo) => cuerpo.includes("/Subtype /Link"))
      .map((cuerpo) => {
        const destino = cuerpo.match(/\/Dest \[(\d+) 0 R/);
        return destino ? finalDoc.paginas.indexOf(Number(destino[1])) - totalIndice : -1;
      });
    const esperadas = entradas.map((e) => e.pagina);
    if (JSON.stringify(destinos) !== JSON.stringify(esperadas)) {
      throw new Error(`Enlaces del índice no coinciden: ${destinos} vs ${esperadas}`);
    }

    const total = leerPdf(documento).paginas.length;
    console.log("PDF generado:", PDF);
    console.log(
      `páginas: ${total} (portada 1 + índice ${totalIndice} + cuerpo ${docCuerpo.paginas.length})`
    );
    console.log("secciones en el índice:", entradas.length, "| enlaces verificados:", destinos.length);

    cdp.cerrar();
  } finally {
    chrome.kill();
    for (const archivo of Object.values(archivos)) {
      try {
        fs.rmSync(archivo, { force: true });
      } catch (error) {
        /* si quedó abierto, se ignora */
      }
    }
    try {
      fs.rmSync(perfil, { recursive: true, force: true });
    } catch (error) {
      /* Windows puede retener archivos del perfil unos segundos */
    }
  }
}

main().catch((error) => {
  console.error("Error:", error.message);
  process.exit(1);
});
