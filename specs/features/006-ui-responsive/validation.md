# Validación — Spec 006

## Entorno
- Rama: `feature/ui-responsive`
- Fecha: 2026-12-14
- Verificación: capturas a 500 px (mínimo de ventana que impone Chrome) y 1280 px con Chrome DevTools;
  prueba end-to-end `14/14` con el usuario `alex`.

## Matriz de requisitos
| FR | Evidencia | Resultado | Notas |
|---|---|---|---|
| FR-1 | `scanner.js` → `onDetected` dibuja el recuadro verde y oscurece el resto | PARTIAL | implementado; falta confirmarlo con una cámara real en teléfono |
| FR-2 | `scanner.js` → `onProcessed` dibuja las cajas candidatas en trazo tenue | PARTIAL | igual que FR-1 |
| FR-3 | `cameraErrorText()` traduce `NotAllowed`, `NotFound`, `NotReadable`, `Overconstrained` y muestra el ingreso manual | PASS | antes el fallo era silencioso |
| FR-4 | Capturas de Productos y Precios a 500 px: cada fila es una tarjeta con etiqueta; el precio se apila | PASS | `data-label` en las cuatro tablas |
| FR-5 | Capturas: barra inferior de 5 destinos, 44 px de alto, con íconos SVG | PASS | en escritorio se reemplaza por la barra superior |
| FR-6 | Mensajes de error en la zona del escáner y `flash` general | PARTIAL | el error no se muestra todavía junto a cada campo de formulario |
| FR-7 | `@media (prefers-reduced-motion)` y contraste calculado a mano | PARTIAL | falta medición con herramienta de accesibilidad |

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

## Pendientes
- Confirmar el recuadro y el escaneo de alta de producto en un teléfono con cámara.
- Llevar los errores de formulario junto al campo (hoy van arriba, como aviso general).
- Medir contraste AA con herramienta (hoy estimado a ojo).
