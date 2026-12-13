# Misión — Kiosco Serverless

## Qué es
Una aplicación web para operar un kiosco de barrio: catálogo, proveedores, compras por lote, ventas
con escaneo de código de barras, rotación FEFO, alertas de vencimiento con combos sugeridos y un
pipeline nocturno que calcula costo promedio ponderado, riesgo de vencimiento e históricos.

## Para quién
- **Dueño del kiosco (`JEFE`)**: precios, proveedores, compras, ofertas, reportes y empleados.
- **Empleado (`EMPLEADO`)**: escaneo, ventas, consulta de stock y recepción de compras.
- **Evaluadores académicos y técnicos**: la historia de migración de IBM LinuxONE a AWS serverless.

## Problema y propuesta de valor
Un kiosco pierde plata de tres formas: el stock se vence en la góndola, el costo real de lo que vende
es desconocido porque los precios de compra cambian, y las ventas se anotan en un cuaderno. Este
sistema hace visibles vencimiento, costo y margen con las herramientas que el kiosco ya tiene: la
cámara del celular y un navegador.

## Qué no es (no-objetivos)
- No es un SaaS multiinquilino: un kiosco por despliegue, sin facturación ni suscripciones.
- No es un sistema fiscal: sin integración con organismos tributarios.
- No es offline-first: el escáner necesita conectividad.
- No es un ERP: sin nómina ni contabilidad general.

## Principios de producto
1. La cámara del celular es la entrada principal.
2. FEFO no es opcional: el sistema decide qué lote sale.
3. El dinero nunca se maneja en punto flotante: montos en enteros (centavos).
4. Todo cambio de stock o de precio deja rastro de auditoría.
5. Si una regla no está clara, `legacy/` es la referencia.

## Métricas de éxito
- Una venta se completa escaneando un código en menos de 15 segundos.
- El 100 % de las ventas descuenta el lote de vencimiento más próximo (verificado por pruebas).
- El batch nocturno termina en menos de 5 minutos para 100 000 lotes.
- Cero contraseñas en texto plano y cero secretos en el repositorio.
- Cada requisito de las specs tiene una prueba que pasa o una verificación manual documentada.

## Tono y voz
Textos de interfaz en español (es-AR), claros y directos. Documentación y comentarios de código en
español; identificadores en inglés.
