/**
 * Genera el PDF del informe con pie de página numerado, sin pie en la portada.
 *
 * Chrome no permite personalizar el pie desde la línea de comandos ni omitirlo en
 * una página concreta. La estrategia es imprimir dos veces el mismo HTML:
 *
 * 1. Todo el documento con pie (los números y el total quedan correctos).
 * 2. Solo la portada, sin pie.
 *
 * Después se unen la portada sin pie y las páginas 2..N del documento completo.
 * La unión se hace acá mismo, sin librerías: los PDF de Chrome usan objetos
 * simples y tabla xref clásica.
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

// A4 en pulgadas, con los mismos márgenes que el CSS (18/20/16/16 mm).
const PAGINA = {
  paperWidth: 8.27,
  paperHeight: 11.69,
  marginTop: 0.7087,
  marginBottom: 0.7874,
  marginLeft: 0.6299,
  marginRight: 0.6299,
};

const PIE = `
<div style="width:100%; font-family:'Segoe UI', Arial, sans-serif; font-size:8px; color:#8a8275;">
  <table style="width:100%; border:0; border-collapse:collapse;"><tr>
    <td style="text-align:left;">Kiosco Serverless — Informe técnico de migración</td>
    <td style="text-align:right;">Página <span class="pageNumber"></span> de <span class="totalPages"></span></td>
  </tr></table>
</div>`;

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

/* -------------------------- unión de PDFs ---------------------------- */

/** Lee objetos y páginas de un PDF generado por Chrome (xref clásica). */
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

  // El trailer está justo antes de startxref, no después.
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
  return { objetos, paginas };
}

/** Remapea las referencias indirectas, sin tocar el contenido de los streams. */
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

/** Une la portada (sin pie) con las páginas 2..N del documento completo. */
function unir(portada, completo) {
  const mapaPortada = new Map();
  let siguiente = 1;
  for (const id of portada.objetos.keys()) mapaPortada.set(id, siguiente++);
  const mapaCompleto = new Map();
  for (const id of completo.objetos.keys()) mapaCompleto.set(id, siguiente++);

  const paginasId = siguiente;
  const catalogoId = siguiente + 1;
  const infoId = siguiente + 2;
  const salida = new Map();

  for (const [id, cuerpo] of portada.objetos) {
    salida.set(mapaPortada.get(id), reescribir(cuerpo, mapaPortada));
  }
  for (const [id, cuerpo] of completo.objetos) {
    salida.set(mapaCompleto.get(id), reescribir(cuerpo, mapaCompleto));
  }

  const incluidas = [
    ...portada.paginas.map((id) => mapaPortada.get(id)),
    ...completo.paginas.slice(1).map((id) => mapaCompleto.get(id)),
  ];
  for (const id of incluidas) {
    salida.set(id, salida.get(id).replace(/\/Parent\s+\d+\s+0\s+R/, `/Parent ${paginasId} 0 R`));
  }

  salida.set(
    paginasId,
    `<< /Type /Pages /Kids [${incluidas.map((id) => `${id} 0 R`).join(" ")}] /Count ${incluidas.length} >>`
  );
  salida.set(catalogoId, `<< /Type /Catalog /Pages ${paginasId} 0 R >>`);

  // Metadatos en UTF-16BE (hex) para conservar los acentos en el visor.
  const utf16 = (texto) =>
    Buffer.from("\uFEFF" + texto, "utf16le").swap16().toString("hex").toUpperCase();
  salida.set(
    infoId,
    `<< /Title <${utf16("Informe técnico de migración - Kiosco Serverless")}> ` +
      `/Author <${utf16("Florencia Sombra, Alexey Fernández Suárez")}> ` +
      "/Creator (scripts/build_report.js) >>"
  );

  let pdf = "%PDF-1.7\n%\xE2\xE3\xCF\xD3\n";
  const offsets = [];
  for (let id = 1; id <= infoId; id += 1) {
    offsets[id] = Buffer.byteLength(pdf, "latin1");
    const contenido = salida.get(id);
    pdf += contenido === undefined ? `${id} 0 obj\nnull\nendobj\n` : `${id} 0 obj${contenido}endobj\n`;
  }
  const xref = Buffer.byteLength(pdf, "latin1");
  pdf += `xref\n0 ${catalogoId + 1}\n0000000000 65535 f \n`;
  for (let id = 1; id <= catalogoId; id += 1) {
    pdf += `${String(offsets[id]).padStart(10, "0")} 00000 n \n`;
  }
  pdf += `trailer\n<< /Size ${catalogoId + 1} /Root ${catalogoId} 0 R >>\nstartxref\n${xref}\n%%EOF\n`;
  return Buffer.from(pdf, "latin1");
}

/* ------------------------------- build -------------------------------- */

async function main() {
  if (!fs.existsSync(CHROME)) throw new Error("No se encontró Chrome en " + CHROME);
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
    await enviar("Page.navigate", { url: "file:///" + HTML.replace(/\\/g, "/") });
    await esperar(2500);

    const imprimir = (extra) =>
      enviar("Page.printToPDF", {
        printBackground: true,
        preferCSSPageSize: false,
        displayHeaderFooter: true,
        headerTemplate: "<span></span>",
        footerTemplate: PIE,
        ...PAGINA,
        ...extra,
      });

    const completo = Buffer.from((await imprimir({})).data, "base64");
    const portada = Buffer.from(
      (await imprimir({ pageRanges: "1", displayHeaderFooter: false })).data,
      "base64"
    );

    const documento = unir(leerPdf(portada), leerPdf(completo));
    fs.writeFileSync(PDF, documento);

    const verificacion = leerPdf(documento);
    console.log("PDF generado:", PDF);
    console.log("páginas:", verificacion.paginas.length, "|", Math.round(documento.length / 1024), "KB");

    cdp.cerrar();
  } finally {
    chrome.kill();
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
