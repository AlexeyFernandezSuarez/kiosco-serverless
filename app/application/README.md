# Capa de aplicación

Casos de uso y puertos. Orquesta el dominio y llama a la infraestructura a través de
interfaces (protocolos) que ella no conoce.

Previsto:
- `auth.py`: login, logout, alta de empleado, decorador de roles.
- `sales.py`: escaneo y confirmación de venta FEFO.
- `catalog.py`: alta de producto, proveedor y recepción de compra.
- `alerts.py`: alertas de vencimiento y sugerencia de combos.
- `audit.py`: registro append-only de acciones.
- `ports.py`: protocolos de repositorio que implementa `infrastructure/`.

Regla: acá se decide **qué** hacer; el **cómo** (DynamoDB) vive en `infrastructure/`.
