# ADR 0002 — DynamoDB en vez de Aurora Serverless o DB2

## Estado
Aceptado

## Contexto
La aplicación original usa DB2 en un contenedor Docker sobre LinuxONE. El evento pide serverless y
costo bajo. Los datos son documentos pequeños con patrones de acceso conocidos: producto por código
de barras, lotes por producto ordenados por vencimiento, ventas por fecha.

## Decisión
DynamoDB con una tabla única y GSIs, capacidad on-demand. La FEFO se resuelve con el orden de la sort
key (`LOT#<expiry>#<id>`), no con filtros.

## Alternativas consideradas
| Alternativa | Por qué no |
|---|---|
| Aurora Serverless v2 (PostgreSQL) | Mínimo de capacidad facturable, arranque en frío de segundos y una VPC que administrar |
| DB2 en contenedor (original) | Requiere servidor, no es serverless |
| SQLite en Lambda | Sin concurrencia real ni persistencia |
| DynamoDB + DAX | DAX cuesta por hora y el kiosco no lo necesita |

## Consecuencias
- Consultas analíticas no son viables: se resuelven en el lake (`ADR 0004`).
- El equipo debe conocer el modelado por claves; se documenta en `docs/data-model.md`.
- Costo casi nulo con tráfico de kiosco y escalado automático.
