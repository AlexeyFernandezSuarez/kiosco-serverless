# Spec 002 — Catálogo, proveedores y lotes

Estado: approved
Prioridad: alta
Depende de: 001

## Contexto y objetivo
Un kiosco compra el mismo producto a precios distintos con el tiempo; cada compra es un **lote** con
su costo, cantidad y vencimiento. La app original modela esto con `PRODUCTO`, `PROVEEDOR`, `LOTE` y
`PRECIO_HISTORICO`. Sin lotes no hay costo real ni FEFO, así que esta feature es la base de 003, 004
y 005.

## Usuarios / actores
- Dueño (`JEFE`): productos, proveedores, compras y precios.
- Empleado (`EMPLEADO`): recibe compras y consulta stock.

## Historias de usuario
- US-1. Como dueño, quiero dar de alta un producto con código de barras, categoría, precio de venta y
  margen para que los empleados lo vendan escaneando.
- US-2. Como dueño, quiero registrar proveedores para que las compras tengan origen.
- US-3. Como empleado, quiero recibir una compra con costo, cantidad y vencimiento para que el lote
  entre al stock con los datos correctos.
- US-4. Como dueño, quiero el historial de precios para saber cuándo y por qué cambió un precio.

## Requisitos funcionales (EARS)
- FR-1: CUANDO se crea un producto con un código de barras ya existente, EL SISTEMA DEBE rechazarlo
  con 409 y NO DEBE crear duplicados.
- FR-2: CUANDO se crea un producto, EL SISTEMA DEBE guardar precio de venta y costo como enteros en
  centavos y DEBE derivar el precio de venta desde costo y margen cuando solo se informe el margen.
- FR-3: CUANDO cambia un precio, EL SISTEMA DEBE agregar un registro en `PRICE_HISTORY` con valor
  anterior, valor nuevo, actor, origen y fecha.
- FR-4: CUANDO se registra una compra, EL SISTEMA DEBE crear un lote con producto, proveedor,
  cantidad, costo unitario, fecha de vencimiento y ubicación.
- FR-5: SI la fecha de vencimiento es anterior a la fecha de recepción, ENTONCES EL SISTEMA DEBE
  rechazar el lote con 422 y explicar el motivo.
- FR-6: CUANDO se consulta un producto, EL SISTEMA DEBE devolver el stock total como la suma de sus
  lotes con cantidad mayor que cero.
- FR-7: MIENTRAS un lote tenga cantidad cero, EL SISTEMA DEBE conservarlo para auditoría pero NO DEBE
  ofrecerlo para la venta.
- FR-8: CUANDO se crea un proveedor sin identificación fiscal, EL SISTEMA DEBE rechazarlo con 422.

## Requisitos no funcionales
- La búsqueda por código de barras debe ser una sola consulta a DynamoDB (GSI por código), p95 < 100 ms.
- Dinero en centavos; redondeo half-up solo al mostrar.
- Toda escritura queda auditada (feature 001).

## Casos límite
- Mismo código con dígito verificador distinto: se consideran distintos, sin normalizar.
- Compra con cantidad cero: rechazada.
- Producto sin categoría: permitido, la categoría por defecto es `GENERAL`.
- Nombre de proveedor repetido: permitido (distinta identificación fiscal).

## Fuera de alcance
- Importación masiva de productos desde CSV (post-MVP).
- Generación de imágenes de código de barras.
- Unidades de medida más allá de "unidad" (kilos y litros son post-MVP).

## Criterios de terminación
- Crear producto → recibir compra → el stock refleja el lote.
- Código duplicado y vencimiento pasado rechazados con los códigos documentados.
- El cambio de precio aparece en el historial con actor.
