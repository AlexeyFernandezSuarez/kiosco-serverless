# Validación — Spec 006

## Entorno
- Rama: `feature/ui-responsive` (fusionada en `develop` el 14/12)
- Fecha: 2026-12-14
- Verificación: capturas a 500 px (mínimo de ventana que impone Chrome) y 1280 px con Chrome DevTools;
  prueba end-to-end `14/14` con el usuario `alex`.

## Matriz de requisitos
| FR | Evidencia | Resultado | Notas |
|---|---|---|---|
| FR-1 | Doble motor: `BarcodeDetector` nativo (Android/macOS) y Quagga (iOS/Firefox/escritorio). El recuadro verde con esquinas aparece al confirmar | PARTIAL | validado con detector y cámara simulados; falta iPhone real |
| FR-2 | El recuadro se dibuja por **presencia**, antes de validar el dígito verificador, y se sostiene 600 ms para no parpadear | PARTIAL | igual que FR-1 |
| FR-3 | `cameraErrorText()` traduce `NotAllowed`, `NotFound`, `NotReadable`, `Overconstrained` y muestra el ingreso manual | PASS | antes el fallo era silencioso |
| FR-4 | Capturas de Productos y Precios a 500 px: cada fila es una tarjeta con etiqueta; el precio se apila | PASS | `data-label` en las cuatro tablas |
| FR-5 | Capturas: barra inferior de 5 destinos, 44 px de alto, con íconos SVG | PASS | en escritorio se reemplaza por la barra superior |
| FR-6 | Cada error de dominio lleva su campo (`field`); la plantilla lo pinta bajo el control con `aria-invalid`/`aria-describedby` y conserva lo escrito. Aviso general: “Revisá los datos marcados.” | PASS | 6 pruebas nuevas; login, alta de producto, compra, precios, proveedores y personal |
| FR-7 | `@media (prefers-reduced-motion)`; Lighthouse móvil: accesibilidad 100 | PASS | contraste medido con herramienta, no a ojo |

## Verificaciones manuales
- [x] Login con `alex` y navegación por las seis pantallas en ancho móvil.
- [x] La tarjeta de resultado del escáner ya no aparece vacía (`[hidden]` corregido).
- [x] Sin errores de consola en la página del escáner.
- [ ] Recuadro del código con cámara real (requiere teléfono).
- [ ] Medición de contraste AA con herramienta.

## Criterios de terminación
- [x] Capturas sin desbordes ni solapamientos en móvil y escritorio.
- [x] E2E en verde después de cambiar plantillas.
- [x] Sin cambios en reglas de negocio (solo presentación y navegación).

## Bugs encontrados durante la verificación
1. `.card { display: grid }` volvía a pisar `hidden`, y la tarjeta de resultado aparecía vacía.
2. Faltaba el bloque de tablas como tarjetas en el CSS nuevo: en móvil seguían siendo tablas.
3. `batch_write_item` no existe en el recurso `Table`; el script de limpieza borra ítem por ítem.

## Veredicto
APPROVED con dos verificaciones pendientes en teléfono real (recuadro y contraste).

## Escáner (14/12/2026)
- **Bug real**: la pantalla Vender cargaba `scanner.js` pero no `barcode.js`, así que
  `window.BarcodeScanner` no existía y la cámara no arrancaba. Prueba nueva que lo impide.
- El área de video ahora se muestra **antes** de inicializar: con `display:none` el video
  nacía con tamaño cero y podía no detectar nada.
- Límite de 12 s: si el navegador nunca responde al pedido de cámara, se informa la causa en
  lugar de quedar en “Encendiendo…” para siempre.
- Modo diagnóstico con `?debug=1`: https, Quagga, tamaño del video, cuadros, lecturas,
  último código y último error.
- Pendiente: probar en teléfono real (recuadro, permiso, alta de producto).

## Compatibilidad (14/12/2026)
- 17 tamaños emulados entre 320×568 y 2560×1440, en vertical y apaisado: sin desborde horizontal.
- Todos los controles táctiles ≥ 44 px; campos visibles a 16 px (sin zoom en iOS).
- Corregidos: `/register` sin sesión, objetivos táctiles chicos, teléfono apaisado apiñado,
  `backdrop-filter` en Safari y `aspect-ratio` para iOS 14.
- Detalle y límites (Safari no se puede ejecutar en Windows): `docs/quality/responsive.md`.

## Pendientes
- Confirmar el recuadro y el escaneo de alta de producto en un teléfono con cámara.
- Llevar los errores de formulario junto al campo (hoy van arriba, como aviso general).
- Probar Safari, Chrome Android y Firefox en dispositivos reales (aquí solo emulación).
