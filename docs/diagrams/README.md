# Diagramas

Cada diagrama vive como `.drawio` (editable) y se exporta a `.png` para el README y la presentación.
Los archivos se generaron con el MCP de drawio y tienen una sola página.

| Archivo | Qué muestra |
|---|---|
| `01-context.drawio` | Contexto (C4 nivel 1): actores y sistemas externos |
| `02-containers.drawio` | Contenedores: navegador, CloudFront, API, Lambda, DynamoDB, batch, lake |
| `03-use-cases.drawio` | Casos de uso UML por rol (`JEFE`, `EMPLEADO`) |
| `04-class-model.drawio` | Modelo de clases UML con atributos y cardinalidades |
| `05-er-model.drawio` | Modelo entidad-relación con PK y FK |
| `06-dynamodb-table.drawio` | Tabla única, claves y los cuatro GSIs |
| `07-fefo-sequence.drawio` | Secuencia de una venta FEFO, incluida la condición de concurrencia |
| `08-batch-pipeline.drawio` | Pipeline nocturno: Scheduler → Step Functions → Glue → lake → Athena |
| `09-aws-services.drawio` | Mapa de servicios de AWS y su función |

## Exportar a PNG
Abrir el `.drawio` en [draw.io](https://app.diagrams.net) o en VS Code con la extensión Draw.io
Integration, y usar *File → Export as → PNG* (fondo transparente, 2×). Guardar junto al `.drawio`
con el mismo nombre.

## Convenciones
- Nombres descriptivos, no numéricos por orden de creación.
- Texto en español; identificadores de claves en inglés (`pk`, `sk`, `LOT#…`).
- Un diagrama, una idea: si necesita dos leyendas, son dos diagramas.
