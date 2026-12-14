# Descubrimiento — respuestas y decisiones

## Sesión 1 — 2026-12-14 (modo guiado, comprimido)
El usuario ya traía producto, alcance, stack y restricciones en el mensaje inicial, así que el
interrogatorio se redujo a confirmar y precisar. Fuente: `user` salvo donde diga `auto`.

| # | Tema | Decisión | Fuente |
|---|---|---|---|
| 1 | Origen del proyecto | Migrar la app de Florencia (`kiosco-management-system-mainframe`) | user |
| 2 | Repositorio | Repo **nuevo** del usuario, con el original en `legacy/` | user |
| 3 | Flujo de ramas | git flow (`main`, `develop`, `feature/*`, `release/*`, `hotfix/*`) | user |
| 4 | Backend | Flask conservado, adaptado a Lambda con Mangum | auto |
| 5 | Base transaccional | DynamoDB tabla única con GSIs | user (serverless) + auto (diseño) |
| 6 | Batch | PySpark en Glue sobre Parquet en S3 + Athena | user |
| 7 | Formato del lake | Parquet, particionado por `dt=` | user + auto |
| 8 | Seguridad | `pbkdf2:sha256`, sesiones, CSRF, RBAC, auditoría | user |
| 9 | Escaneo | Detector nativo (`BarcodeDetector`), ZXing donde no existe y Quagga de último respaldo, sin costo de servidor | user + auto |
| 10 | FEFO | Una unidad por escaneo, igual que el original | auto (fidelidad) |
| 11 | Roles | `JEFE` y `EMPLEADO` | legacy |
| 12 | Idioma de la documentación | Español (evento Código Facilito, México) | user |
| 13 | Comentarios de código | Español, profesionales (docstrings + porqué) | user |
| 14 | Diagramas | drawio: contexto, contenedores, casos de uso, clases, ER, DynamoDB, FEFO, batch, AWS | user |
| 15 | IaC | AWS CDK en Python | auto |
| 16 | Acceso de la compañera | Usuario IAM `florencia.dev`, grupo acotado, MFA obligatoria | user |
| 17 | Región | `us-east-1` | auto (cuenta existente) |
| 18 | IA generativa | No se usa; Bedrock está bloqueado a nivel de cuenta | auto |

## Supuestos confirmados
- El kiosco es de un solo local; no hay multiinquilino en el MVP.
- Se vende en efectivo; no hay integración de pagos.
- La fecha comercial es la de Argentina (America/Argentina/Buenos_Aires).
- La app original es la referencia de comportamiento, no un objetivo a mejorar en el MVP.

## Supuestos pendientes de confirmación
- Límite de intentos de login (5/15 min) — ver `open-questions.md`.
- Ventana de alertas de vencimiento (7 días por defecto).
- Si el jurado necesita ver el histórico de ventas en la UI o basta Athena.
