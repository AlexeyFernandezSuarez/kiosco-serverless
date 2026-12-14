# Spec 006 — Interfaz responsive y encuadre del código

Estado: approved
Prioridad: alta
Depende de: 001, 002, 003, 004

## Contexto y objetivo
La aplicación se usa desde un teléfono, parado frente a una góndola. La interfaz actual nació como
una migración de escritorio: el encabezado ocupa tres líneas en móvil, las tablas de cinco columnas se
comprimen y el escáner muestra un rectángulo negro antes de encender la cámara. Además, cuando el
escáner detecta un código no hay ninguna señal visual sobre la imagen, así que el empleado no sabe si
acertó hasta que aparece el resultado.

## Usuarios / actores
- Empleado (`EMPLEADO`): usa el teléfono en el mostrador.
- Dueño (`JEFE`): administra desde el mismo teléfono o desde una computadora.

## Historias de usuario
- US-1. Como empleado, quiero que la navegación quepa en el pulgar para moverme entre vender, stock y
  alertas sin buscar enlaces en tres renglones.
- US-2. Como empleado, quiero ver un recuadro sobre el código cuando la cámara lo detecta, para saber
  que apunté bien.
- US-3. Como dueño, quiero leer las tablas en el teléfono sin que los precios se corten en dos líneas.
- US-4. Como cualquiera, quiero un mensaje claro cuando la cámara no puede abrirse, en lugar de una
  pantalla que no reacciona.

## Requisitos funcionales (EARS)
- FR-1: CUANDO la cámara detecta un código, EL SISTEMA DEBE dibujar un recuadro sobre la imagen en la
  posición del código y DEBE mantenerlo visible mientras la lectura sea válida.
- FR-2: CUANDO la cámara encuentra un código pero aún no lo decodifica, EL SISTEMA DEBE marcar la zona
  con un trazo tenue, distinto del recuadro de confirmación.
- FR-3: SI el navegador no puede abrir la cámara, ENTONCES EL SISTEMA DEBE mostrar la causa en texto
  claro (permiso denegado, sin cámara, cámara ocupada, restricciones incompatibles) y DEBE ofrecer el
  ingreso manual del código.
- FR-4: MIENTRAS el ancho de pantalla sea menor que 640 px, EL SISTEMA DEBE mostrar las tablas como
  tarjetas apiladas con la etiqueta de cada dato y DEBE apilar el formulario de precio.
- FR-5: MIENTRAS el ancho de pantalla sea menor que 640 px, EL SISTEMA DEBE mostrar la navegación en
  una barra inferior fija con destinos de al menos 44 px de alto.
- FR-6: CUANDO una acción falla, EL SISTEMA DEBE mostrar el mensaje junto al campo o sección
  correspondiente además del aviso general.
- FR-7: EL SISTEMA DEBE respetar `prefers-reduced-motion` y mantener un contraste mínimo AA en textos
  y controles.
- FR-10: CUANDO una pantalla no tiene datos, EL SISTEMA DEBE explicar qué falta y qué hacer, en lugar
  de mostrar una tabla vacía.
- FR-11: CUANDO se envía un formulario, EL SISTEMA DEBE indicar que está procesando y DEBE impedir el
  doble envío (dos toques no pueden crear dos productos ni dos ventas).
- FR-9: CUANDO el dueño inicia sesión, EL SISTEMA DEBE mostrarle un resumen con las ventas del
  día, los productos por reponer y los que están por vencer, con acceso directo a cada pantalla.
- FR-8: CUANDO un formulario pide un código de barras (alta de producto o registro de compra), EL
  SISTEMA DEBE permitir leerlo con la cámara y completar el campo sin escribirlo a mano, con el mismo
  recuadro de confirmación que la pantalla de venta.

## Requisitos no funcionales
- Compatibilidad: la interfaz debe funcionar sin desbordes entre 320 px y 2560 px de ancho y en
  Chrome, Edge, Firefox y Safari (iOS 15+), con respaldo para iOS 14 en el área de la cámara.
- Sin dependencias nuevas: CSS propio e íconos SVG inline (la CSP no permite CDN).
- La detección y el dibujo no deben bloquear el hilo principal: el recuadro se actualiza en el evento
  de procesamiento de cada cuadro.
- La página del escáner no debe cambiar de altura al alternar estados (reserva el espacio del video).

## Casos límite
- El código se detecta en el borde de la imagen: el recuadro se recorta al área visible.
- El video tiene distinta relación de aspecto que el contenedor: el recuadro se escala a la imagen
  mostrada, no al contenedor.
- Lecturas repetidas del mismo código en menos de dos segundos: se dibuja una sola vez.
- Pantalla girada a horizontal: el recuadro se recalcula al cambiar el tamaño.

## Fuera de alcance
- Reemplazar Quagga en los navegadores sin detector nativo: Safari no expone `BarcodeDetector`,
  así que Quagga se mantiene como respaldo.
- Modo oscuro.
- Internacionalización de la interfaz (sigue en español).

## Criterios de terminación
- Capturas a 390 px y 1280 px de las seis pantallas sin desbordes ni solapamientos.
- Recuadro visible en la prueba con un código real.
- Prueba end-to-end sigue en verde.
- Sin cambios de comportamiento en las reglas de negocio.

## Preguntas abiertas
- [NEEDS CLARIFICATION] ¿Conviene un sonido al confirmar la lectura además de la vibración actual?
