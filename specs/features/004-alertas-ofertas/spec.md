# Spec 004 — Alertas de vencimiento y combos

Estado: approved
Prioridad: media
Depende de: 002, 003

## Contexto y objetivo
El producto que se vence en la góndola es pérdida pura. La app original lista lotes próximos a
vencer y ayuda a armar combos que liquidan stock manteniendo margen positivo. Esta feature lo
convierte en una cola de trabajo: qué está por vencer, qué combinar y qué ya se resolvió.

## Usuarios / actores
- Dueño (`JEFE`): decide ofertas y precios.
- Empleado (`EMPLEADO`): ve la lista de alertas para mover stock.

## Historias de usuario
- US-1. Como dueño, quiero ver qué lotes vencen en los próximos N días para actuar antes de perderlos.
- US-2. Como dueño, quiero combos sugeridos con un precio que cubra el costo para no regalar producto.
- US-3. Como dueño, quiero guardar una oferta y marcar una alerta como atendida para que la lista
  siga siendo útil.

## Requisitos funcionales (EARS)
- FR-1: CUANDO se abre la vista de alertas, EL SISTEMA DEBE listar los lotes que vencen dentro de la
  ventana configurada y que tengan cantidad mayor que cero, ordenados por vencimiento ascendente.
- FR-2: CUANDO un lote entra en la ventana, EL SISTEMA DEBE crear una `EXPIRY_ALERT` en estado `OPEN`
  una sola vez por lote.
- FR-3: CUANDO el dueño pide candidatos de combo para una alerta, EL SISTEMA DEBE proponer al menos
  una combinación cuyo costo total quede cubierto por el precio propuesto.
- FR-4: SI ninguna combinación cubre el costo, ENTONCES EL SISTEMA DEBE decirlo y NO DEBE proponer un
  combo con pérdida como si fuera rentable.
- FR-5: CUANDO se guarda una oferta, EL SISTEMA DEBE almacenar nombre, precio del combo, productos
  integrantes y el porcentaje de margen resultante.
- FR-6: CUANDO se marca una alerta como atendida, EL SISTEMA DEBE pasarla a `RESOLVED` y DEBE conservar
  el registro de auditoría.
- FR-7: MIENTRAS una alerta esté resuelta, EL SISTEMA NO DEBE mostrarla de nuevo en la lista abierta.
- FR-8: CUANDO se cuentan las alertas abiertas, EL SISTEMA DEBE exponer el número para el indicador
  del tablero.

## Requisitos no funcionales
- Lista de alertas p95 < 300 ms para 500 alertas abiertas.
- Sugerencias calculadas en la capa de aplicación a partir de costos de lote, sin servicios externos.
- Toda resolución queda auditada.

## Casos límite
- Ventana de cero días: lista solo las de hoy.
- Alerta de un lote ya vendido: se resuelve automáticamente.
- Oferta de un solo producto: permitida (descuento en un ítem).
- Margen negativo: bloqueado con 422 y explicación.

## Fuera de alcance
- Cambios de precio automáticos sin aprobación del dueño.
- Impresión de etiquetas o carteles de oferta.
- Catálogo visible al cliente final.

## Criterios de terminación
- Un lote que vence en 3 días aparece una vez, no dos.
- La sugerencia cubre el costo; el caso con pérdida se rechaza explícitamente.
- Resolver la alerta la saca de la lista abierta y deja auditoría.
