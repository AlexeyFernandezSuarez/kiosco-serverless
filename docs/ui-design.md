# Interfaz de usuario — propiedad y reglas

## Regla principal

La interfaz (plantillas, CSS y JavaScript de interacción) es **responsabilidad de Florencia**.
Ningún cambio de backend, mantenimiento o agente puede sobrescribir, revertir ni reemplazar su
diseño. Toda pantalla nueva o variación se subordina al sistema de diseño ya implementado. Si una
funcionalidad no encaja, **se adapta el backend**, no la interfaz. La única excepción permitida es
ajustar la integración con el backend, siempre coordinada con ella.

Esta regla es permanente y también está en `AGENTS.md` y en `specs/constitution/principles.md`.

## Productos = Depósito

- `/productos` es **la única pantalla** de productos y depósito: muestra el inventario por lote y
  los formularios de corrección cuando hace falta.
- `/deposito` se conserva solo como **redirección** a `/productos` para enlaces viejos. No existe
  `deposito.html` y no debe crearse una pantalla duplicada.
- El alta de producto vive en el **modal de Precios** (`/precios`) e incluye el escaneo con cámara.

## Pantallas y cambios recientes (PR #1–#3 de Florencia)
- Rediseño visual de login, tablero, Productos/Depósito, Precios, Proveedores, Vencimientos, escáner,
  registro y Ajustes, con estilos y assets propios.
- Navegación inferior con **Depósito** en lugar de Ventas, ícono `package.svg` y Ajustes simplificado.
- **Proveedores**: baja lógica con diálogo de confirmación; el endpoint es
  `POST /proveedores/<supplier_id>/eliminar` (solo dueño) y conserva lotes e historial.
- En Precios, el modal **+ Agregar producto** incluye escaneo de código con cámara.

## Archivos de interfaz

| Ruta | Responsabilidad |
|---|---|
| `app/templates/base.html` | Estructura, navegación superior e inferior, íconos SVG |
| `app/templates/productos.html` | Pantalla Productos/Depósito y corrección de datos |
| `app/templates/precios.html` | Precios, agrupación y alta de producto con cámara |
| `app/templates/dashboard_jefe.html` | Tablero del dueño |
| `app/static/styles/main.css` | Base, variables y navegación |
| `app/static/styles/dashboard.css` | Tablero |
| `app/static/styles/productos.css` | Productos/Depósito |
| `app/static/styles/precios.css` | Precios |
| `app/static/javascript/productos.js` | Búsqueda, filtros y orden del depósito |
| `app/static/javascript/precios.js` | Edición, modales y alta desde Precios |
| `app/static/images/` | Íconos e imágenes del diseño |

Los archivos del **motor del escáner** (`barcode.js`, `camara_campo.js`, `detector_extra.js`,
`zxing_detector.js`, `polyfills_lector.js`) son técnicos: se pueden corregir por dentro, pero sin
cambiar la disposición, los tamaños ni la estética que define la UI.

## Cómo trabajar

1. Antes de tocar una plantilla, CSS o JS de interfaz: coordinar con Florencia.
2. Si un requerimiento necesita datos o rutas nuevas, resolverlo en `app/` (backend) y entregar a la
   UI lo que ya existe.
3. Los arreglos visibles se hacen **dentro** del sistema de diseño existente: mismas clases,
   variables y componentes; nada de reemplazar pantallas completas.
4. Los tests de interfaz verifican comportamiento y campos, no estilos; no se ajustan para imponer
   un diseño distinto.

## Verificación

- La UI nueva se comprueba en 390 px y 800 px, y en escritorio.
- El E2E existente debe seguir pasando; si un cambio de UI rompe una ruta, se adapta el backend.

## Pendiente de coordinación

- `base.html` usa Google Fonts (`fonts.googleapis.com`). Hoy funciona y no hay CSP que lo bloquee,
  pero es una dependencia externa. Vendorizarla (o cambiarla) requiere acuerdo con Florencia; no se
  toca sin su visto bueno.
