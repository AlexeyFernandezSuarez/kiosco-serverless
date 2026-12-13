# Modelo de datos — DynamoDB

## Principios
- **Una tabla** (`kiosco`), capacidad on-demand.
- Las claves se diseñan por **patrón de acceso**, no por entidad.
- El dinero se guarda como **entero en centavos** (`price_cents`, `cost_cents`).
- Los eventos económicos son **append-only**; el stock es una proyección.
- Las fechas se guardan en ISO-8601 UTC (`2026-12-14T03:00:00Z`) para ordenar por texto; la fecha
  comercial (día del kiosco) va aparte en `business_date` (`YYYY-MM-DD`).

## Claves

### Tabla principal
| Entidad | `pk` | `sk` | Notas |
|---|---|---|---|
| Usuario | `USER#<username>` | `PROFILE` | Login por username, rol y hash |
| Producto | `PRODUCT#<product_id>` | `PROFILE` | Incluye `avg_cost_cents` que actualiza el batch |
| Lote | `PRODUCT#<product_id>` | `LOT#<expiry_date>#<lot_id>` | **El orden de la sort key es la regla FEFO** |
| Historial de precio | `PRODUCT#<product_id>` | `HIST#<timestamp>#<id>` | Append-only |
| Venta | `SALE#<sale_id>` | `PROFILE` | Cabecera con totales |
| Línea de venta | `SALE#<sale_id>` | `LINE#<product_id>#<lot_id>` | Costo y precio congelados |
| Proveedor | `SUPPLIER#<supplier_id>` | `PROFILE` | |
| Alerta | `ALERT#<alert_id>` | `PROFILE` | Estado `OPEN`/`RESOLVED` |
| Oferta | `OFFER#<offer_id>` | `PROFILE` | Incluye margen calculado |
| Auditoría | `AUDIT#<yyyy-mm>` | `<timestamp>#<ulid>` | Partición mensual, append-only |
| Corrida de batch | `BATCH#<business_date>` | `RUN#<timestamp>` | Estado y conteos |
| Estadísticas | `STATS` | `<nombre>` | Contadores para el tablero |

### Índices secundarios globales (GSI)
| GSI | `pk` | `sk` | Para qué |
|---|---|---|---|
| `barcode-index` | `gsi1pk = BARCODE#<barcode>` | `gsi1sk = PRODUCT#<product_id>` | Escaneo: producto por código en una lectura |
| `expiry-index` | `gsi2pk = EXPIRY#<expiry_date>` | `gsi2sk = LOT#<lot_id>` | Alertas: lotes por fecha de vencimiento |
| `status-index` | `gsi3pk = STATUS#<status>` | `gsi3sk = ALERT#<created_at>#{id}` | Alertas abiertas ordenadas por antigüedad |
| `role-index` | `gsi4pk = ROLE#<role>` | `gsi4sk = USER#<username>` | Listar empleados o dueños |

> Los GSIs son proyecciones `INCLUDE` mínimas: solo los atributos que la lista necesita. Menos bytes,
> menos costo. Consecuencia: la búsqueda por código devuelve el `product_id` y el repositorio hace
> una segunda lectura del ítem completo (`get_item`). Es más barato que duplicar el producto en el índice.

## Patrones de acceso
| # | Necesidad | Consulta |
|---|---|---|
| 1 | Login por usuario | `GetItem(USER#<username>, PROFILE)` |
| 2 | Escanear código | `Query(barcode-index, BARCODE#<code>)` |
| 3 | Stock total de un producto | `Query(PRODUCT#<id>, begins_with(sk,"LOT#"))` + suma en aplicación |
| 4 | Próximo lote FEFO | la misma consulta con `ScanIndexForward=true`, `Limit=1`, filtrando `quantity>0` |
| 5 | Lotes por vencer | `Query(expiry-index, between EXPIRY#hoy y EXPIRY#hoy+N)` |
| 6 | Ventas del día | `Query(GSI? no)` → las ventas llevan `business_date`; se consulta por `STATS` o por el lake |
| 7 | Alertas abiertas | `Query(status-index, STATUS#OPEN)` |
| 8 | Historial de precios | `Query(PRODUCT#<id>, begins_with(sk,"HIST#"))` con `ScanIndexForward=false` |
| 9 | Auditoría del mes | `Query(AUDIT#<yyyy-mm>)` |

**Decisión clave:** la FEFO no se resuelve con `FilterExpression` (eso lee y descarta). Se resuelve
con el orden natural de la sort key `LOT#<expiry>` y `Limit=1`, y se valida `quantity > 0` en la
actualización condicional.

## Forma de los ítems (extracto)
```json
{
  "pk": "PRODUCT#01J8Z9",
  "sk": "LOT#2026-12-20#L-8842",
  "entity": "LOT",
  "product_id": "01J8Z9",
  "lot_id": "L-8842",
  "supplier_id": "SUP-3",
  "quantity": 24,
  "unit_cost_cents": 85000,
  "expiry_date": "2026-12-20",
  "location": "góndola A",
  "received_at": "2026-12-10T12:00:00Z",
  "status": "ACTIVE"
}
```

## Reglas de integridad
- Una venta escribe, en **una transacción**: la línea, la cabecera, el descuento del lote
  (`ConditionExpression: quantity > 0`) y la auditoría. Si algo falla, no hay venta ni descuento.
- El lote nunca se borra: `status=EXHAUSTED`.
- El producto guarda `avg_cost_cents`, calculado por el batch; el costo de una venta usa el costo del
  **lote**, no el promedio, para que el margen sea exacto.
- Los `product_id`, `lot_id` y `sale_id` son ULID: ordenables por tiempo y sin colisiones.

## Capacidad y límites
- Ítems < 4 KB: un lote o una venta caben de sobra.
- Transacciones: máximo 4 ítems por venta (línea, cabecera, lote, auditoría).
- Ítems calientes: la partición `PRODUCT#<id>` concentra sus lotes; con 100 lotes por producto sigue
  siendo una partición sana.

## Diagramas
- ER: `docs/diagrams/05-er-model.drawio`
- Tabla DynamoDB y GSIs: `docs/diagrams/06-dynamodb-table.drawio`
