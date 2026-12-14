/**
 * Genera el PDF del informe con un pie de página numerado.
 *
 * Chrome no permite personalizar el pie desde la línea de comandos: `--print-to-pdf`
 * solo ofrece el encabezado genérico (fecha, título y URL). Por eso se usa el
 * protocolo de DevTools (CDP) directamente y se le pasa una plantilla de pie con
 * `pageNumber` y `totalPages`. Sin librerías externas: Node ya trae `fetch` y
 * `WebSocket`.
 *
 * Uso:
 *   node scripts/build_report.js
 *
 * Requisitos: Chrome instalado en la ruta de abajo (o variable CHROME_PATH).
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

    // Generar el PDF con el pie numerado.
    const urlHtml = "file:///" + HTML.replace(/\\/g, "/");
    await enviar("Page.navigate", { url: urlHtml });
    await esperar(2500);
    const { data } = await enviar("Page.printToPDF", {
      printBackground: true,
      preferCSSPageSize: false,
      displayHeaderFooter: true,
      headerTemplate: "<span></span>",
      footerTemplate: PIE,
      ...PAGINA,
    });
    fs.writeFileSync(PDF, Buffer.from(data, "base64"));
    console.log("PDF generado:", PDF, Math.round(fs.statSync(PDF).size / 1024) + " KB");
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
