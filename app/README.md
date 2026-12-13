# Capa `app/` — aplicación Flask

## Responsabilidad
Contiene la aplicación web que corre en Lambda (o localmente) y se divide en cuatro capas con
dependencias en una sola dirección:

```
interfaces  →  application  →  domain
                    ↑
              infrastructure
```

- `domain/`: reglas puras (FEFO, costos, márgenes, roles). Sin AWS, sin Flask, sin I/O.
- `application/`: casos de uso y puertos (interfaces) que implementa la infraestructura.
- `infrastructure/`: adaptadores a DynamoDB y S3, clientes AWS.
- `interfaces/`: rutas HTTP, plantillas Jinja, validación de formularios.

## Estado
Esqueleto. Ninguna feature implementada. Ver `specs/features/`.
