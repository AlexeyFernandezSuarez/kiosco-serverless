# Compatibilidad responsive y de navegadores

Fecha: 2026-12-14 · Rama: `develop` (fusionada desde `feature/ui-responsive`) · Entorno: https://d1auin308obwv.cloudfront.net

## Método

- Emulación de dispositivos con Chrome DevTools (ancho, alto, DPR, táctil, orientación y
  user-agent) sobre el sitio desplegado, sesión iniciada como `alex`.
- Medición en la página con JavaScript: desborde horizontal, altura de cada control, solapamiento
  con la barra fija, tamaño de fuente de los campos visibles y modo de tablas.
- Auditoría Lighthouse móvil (accesibilidad, buenas prácticas, contraste).

## Matriz de dispositivos

| Dispositivo | Resolución CSS | Navegador emulado | Navegación | Resultado |
|---|---|---|---|---|
| PC Full HD | 1920×1080 | Edge (Chromium) | superior | OK |
| PC común | 1366×768 | Firefox/Edge (UA) | superior | OK |
| Monitor grande | 2560×1440 | Edge | superior | OK |
| MacBook Air | 1440×900 @2x | Safari (UA) | superior | OK |
| MacBook 13" | 1280×800 @2x | Safari (UA) | superior | OK |
| Portátil chico | 1024×600 | Edge | superior | OK |
| iPad 10.2" vertical | 768×1024 @2x | Safari iPad (UA) | superior (dos filas) | OK |
| iPad 10.2" apaisado | 1024×768 @2x | Safari iPad (UA) | superior | OK |
| Tablet Android | 800×1280 @2x | Chrome Android (UA) | superior (dos filas) | OK |
| iPhone 13/14 | 390×844 @3x | Safari iOS (UA) | inferior | OK |
| iPhone SE 2ª | 375×667 @2x | Safari iOS (UA) | inferior | OK |
| iPhone SE 1ª | 320×568 @2x | Safari iOS (UA) | inferior | OK |
| Pixel 7 | 412×915 @3x | Chrome Android (UA) | inferior | OK |
| Galaxy S8 | 360×740 @3x | Chrome Android (UA) | inferior | OK |
| iPhone 13 apaisado | 844×390 @3x | Safari iOS (UA) | inferior | OK |
| iPhone SE apaisado | 667×375 @2x | Safari iOS (UA) | inferior | OK |
| Android apaisado | 736×414 @2.6x | Chrome Android (UA) | inferior | OK |

Pantallas revisadas: tablero, productos, compra, escáner, vencimientos, precios, proveedores,
administración y alta de personal.

## Matriz de navegadores

| Navegador | Situación | Evidencia |
|---|---|---|
| Chrome (escritorio y Android) | Verificado con su motor real | Emulación completa + Lighthouse |
| Edge | Verificado con su motor real | Emulación completa |
| Firefox | Mismo código estándar, UA simulado | CSS sin prefijos propietarios; pendiente prueba real |
| Safari macOS / iOS | Auditado por propiedad y con UA simulado | Se corrigieron los riesgos (ver abajo); **falta prueba en dispositivo real** |
| Opera / Samsung Internet | Motor Chromium | Heredan el resultado de Chrome |

**Límite honesto:** este equipo trabaja en Windows, donde Safari no se puede ejecutar. Para Safari se
hizo revisión de compatibilidad propiedad por propiedad y emulación de user-agent, no una prueba de
motor. La verificación final necesita un iPhone/Mac real (ver *Pendientes*).

## Propiedades sensibles a Safari y decisión

| Propiedad | Soporte | Decisión |
|---|---|---|
| `backdrop-filter` en encabezado fijo | Safari la pinta mal con `position: sticky` | **Eliminada**: fondo sólido, mismo aspecto |
| `aspect-ratio` (área de cámara) | Safari 15+; iOS 14 no la entiende | Respaldo con `padding-bottom` en `@supports not` |
| `env(safe-area-inset-*)` | Safari iOS, requiere `viewport-fit=cover` | Ya presente en el `<meta viewport>` y en la barra inferior |
| `100vh` | Problemática en iOS | No se usa: alto automático |
| `gap` en flex, `inset`, `:focus-visible` | Safari 14.1+ / 15.4+ | Aceptable; hay foco nativo como respaldo |
| Fuente de inputs < 16 px | iOS hace zoom al enfocar | Verificado: todos los campos visibles a 16 px |

## Escáner por navegador

| Navegador | Motor | Encuadre |
|---|---|---|
| Chrome/Edge/Samsung en Android | `BarcodeDetector` nativo | Caja del detector, suavizada |
| Chrome/Edge en macOS | `BarcodeDetector` nativo | Caja del detector |
| Chrome/Edge en Windows/Linux | ZXing | Caja del resultado, banda sobre la línea leída |
| Firefox (todas las plataformas) | ZXing | Igual |
| Safari en macOS e iOS (WebKit) | ZXing | Igual; Quagga solo si ZXing no carga |

Si `BarcodeDetector` existe pero falla repetidamente, el lector cambia a Quagga sin recargar. Donde no
existe (WebKit/iOS, Firefox), se carga ZXing; Quagga queda como último respaldo si ZXing no carga.
Si la cámara no abre, el mensaje dice la causa y se ofrece el ingreso manual. Diagnóstico con
`?debug=1`.

## Hallazgos y correcciones

1. **`/register` se dibujaba sin sesión**: no recibía `user`, así que perdía barra inferior, “Salir”
   y el enlace a Administración. En el teléfono era un callejón sin salida. Corregido y con prueba.
2. **Objetivos táctiles chicos**: enlaces de la barra superior a 22 px de alto en tablet y teléfono
   apaisado; “Salir”, “Sugerir combo” y “Escanear con la cámara” entre 28 y 31 px. Ahora 44 px como
   mínimo en punteros gruesos y en acciones de tabla.
3. **Teléfono apaisado apiñado**: con siete elementos el encabezado quedaba con 12 px de aire y sin
   margen para nombres largos. El corte escritorio/tablet ahora exige altura ≥ 460 px, así que el
   teléfono apaisado conserva la barra inferior.
4. **`backdrop-filter`**: eliminado para evitar repintados erráticos del encabezado fijo en iOS.
5. **`aspect-ratio`**: respaldo para iOS 14 y anteriores.

## Verificación automática

- Sin desborde horizontal en ninguno de los 17 tamaños (se midió `scrollWidth` contra `clientWidth`).
- Todos los controles táctiles ≥ 44 px de alto.
- Los espacios de la barra superior usan márgenes, no `gap` de flex: hay motores que lo ignoran y
  dejaban “VenderProductos…” y “AlexeySalir” pegados.
- Tablets verticales (768/800 px) muestran el menú **arriba en dos filas**: marca y usuario en la
  primera, enlaces distribuidos a todo el ancho en la segunda. Desde 1024 px vuelve a una sola fila.
- La barra inferior usa **flex** y no grid: hay WebViews que no respetan `grid-auto-flow: column` y
  apilaban los destinos en vertical.
- Cámara: se pide `facingMode: exact environment`; si no se identifica como trasera, se prueban hasta
  cuatro `deviceId` **sin restricciones de tamaño** hasta encontrar `environment`. El id elegido se
  conserva aparte (getSettings puede no traerlo) y Quagga lo recibe. `?debug=1` lista `dispositivos`,
  el estado de `ZXing` y el error real de librería/adaptador.
- El adaptador de ZXing es ES5 y se cargan polyfills (globalThis, Array.from, find/includes, Object.*, TextDecoder)
  para WebViews antiguos: sin ellos la librería cargaba pero `BarcodeFormat` quedaba undefined.
- El video del escáner se promueve a capa GPU (`translateZ(0)`): en algunos WebViews Android el
  video se ponía negro al dibujar el canvas del recuadro encima, pese a seguir entregando frames.
- Los estáticos se sirven con `?v=<mtime>` para invalidar la caché tras cada despliegue; el cargador
  de ZXing hereda esa versión para polyfills, librería y adaptador.
- La atenuación de fuera del recuadro se aplica solo con el detector nativo (Android). En ZXing se
  dibuja solo el marco: una caja mal mapeada oscurecía todo el visor y parecía que la cámara se apagaba.
- Los mensajes de la cámara van **arriba** del visor: en tablet el área de video es grande y el aviso
  quedaba debajo del pliegue, por lo que parecía que el botón no hacía nada.
- El arranque espera al detector como máximo 3 s; si no llegó, sigue con Quagga en vez de quedarse
  en “Encendiendo…” indefinidamente.
- Tampoco se usa *spread* de objetos (`{...x}`) en el JavaScript del lector: hay WebViews que lo
  rechazan y el archivo completo deja de ejecutarse. Se usa `Object.assign`.
- No se usan atajos modernos en posicionamiento: `inset` se reemplazó por `top/right/bottom/left`
  porque WebViews antiguos lo ignoran y la barra fija quedaba como un botón en una esquina.
- Ningún campo visible por debajo de 16 px (sin zoom automático en iOS).
- Tablas como tarjetas por debajo de 640 px y como tabla desde 640 px.
- Lighthouse móvil: accesibilidad 100, buenas prácticas 100.
- `pytest`: 171 pruebas offline (149 de app + 22 de pipelines) + 5 E2E AWS opcionales · `scripts/e2e.py`: 14/14.

## Pendientes

- Probar en iPhone y iPad reales (Safari) y en un Android real: navegación, teclado sobre la barra
  fija, recuadro del código y escaneo en el alta de producto.
- Firefox real (el CSS es estándar, pero no se ejecutó su motor).
