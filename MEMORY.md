# MEMORY.md — Kiosco Serverless

Memoria de trabajo entre sesiones. Máximo ~60 líneas. Sin secretos.

## Estado actual
- **Release 1.0.0**: todo integrado en `main` con tag `v1.0.0` y GitHub Release. `develop` es la
  rama de integración; repo público `https://github.com/AlexeyFernandezSuarez/kiosco-serverless`.
- **Seis features implementadas y desplegadas**. La UI es de Florencia; sus PR #1, #2 y #3 están
  fusionados (rediseño responsive, baja lógica de proveedores, navegación Depósito y Ajustes simple).
  No sobrescribir ni revertir la UI; ver `docs/ui-design.md`.
- **Productos = Depósito**: `/productos` es la pantalla única; `/deposito` solo redirige. El alta de
  producto vive en el modal de Precios, con escaneo por cámara.
- **Despliegue 15/12 04:00 UTC**: `KioscoApi` actualizado desde `develop` (`32d0bdb`, incluye PR #2 y
  #3); `cdk diff` solo cambió el código de la Lambda. Demo: https://d1auin308obwv.cloudfront.net
  (usuarios `flor` / `kiosco-flor-2026` y `alex` / `kiosco-alex-2026`).
- Stacks desplegados: `KioscoData`, `KioscoApi`, `KioscoBatch`, `KioscoInventory` (cuenta
  `123536463822`, `us-east-1`). Lambda `kiosco-api` Python 3.12 empaquetada con `scripts/build_lambda.py`.
- **Batch nocturno verificado**: EventBridge Scheduler 03:00 ART → Step Functions → Glue
  `kiosco-nightly` (PySpark). Corridas forzadas `SUCCEEDED` (98 s y 76 s), Parquet en
  `s3://kiosco-lake-123536463822/{costs,sales,expiry}/dt=2026-12-15/` y consultas reales en Athena
  (`kiosco_lake`, workgroup `kiosco`). El batch actualiza costo promedio y alertas en DynamoDB.
- **Pruebas**: 171 offline en verde (149 de app + 22 de pipelines) y 5 end-to-end con boto3 contra
  AWS real (`KIOSCO_AWS_E2E=1 pytest tests/e2e -q`). `scripts/e2e.py`: 14/14 contra CloudFront.
- Calidad UI: responsive 320–2560 px, Lighthouse a11y 100; escáner con BarcodeDetector, ZXing y
  Quagga; `?debug=1` para diagnóstico. Tablet Samsung con WebView viejo: video negro a los 1–2 s
  (**parked** por decisión del usuario).
- Google Fonts en `base.html`: dependencia externa; vendorizarla requiere acuerdo con Florencia.
- Video de demo: guion, voz IA (`es-AR-TomasNeural`) y placas en preparación; debe durar ≤ 5:00,
  ser uno solo y no llevar subtítulos. Usar la demo desplegada en AWS.
- Baja lógica de proveedores: `/proveedores/<id>/eliminar` (solo dueño, POST); conserva lotes e
  historial e impide nuevas compras con el proveedor inactivo.
- Leche demo: barcode `7791234567898`. Leer siempre el ítem completo por clave antes de modificarlo.
- Acceso AWS verificado (MFA, permisos); Florencia es colaboradora GitHub con permiso `write` y tiene
  usuario IAM `florencia.dev` con MFA obligatoria. Sin secretos en el repo.
- Informe técnico: `docs/report/Informe-Migracion.pdf` (13 páginas). Diagramas drawio + PNG en
  `docs/diagrams/`. Datos de demo limpiados tras cada E2E con `scripts/cleanup_demo.py`.

## Decisiones
- 2026-12-14 — Documentación y comentarios en español; identificadores en inglés (requisito del
  evento Código Facilito México).
- 2026-12-14 — `legacy/` intacto como referencia de comportamiento y paridad.
- 2026-12-14 — Flask + Mangum en Lambda; DynamoDB tabla única + 4 GSIs; Glue/PySpark + S3 Parquet +
  Athena para analítica; CDK en Python; autenticación propia con sesión, CSRF y RBAC.
- 2026-12-15 — Ante conflictos de fusión, prevalece la UI de Florencia; los tests se adaptan al
  backend y a la interfaz existente.
- 2026-12-15 — Publicar release `v1.0.0` en `main`; `develop` queda como integración.

## Aprendizajes y errores a evitar
- `legacy/` vende una unidad por escaneo; FEFO usa la sort key `LOT#<vencimiento>#<id>`.
- Glue tarda 1–3 min en arrancar: no presentar el batch como síncrono en una demo.
- Glue 4.0 corre Python 3.10: evitar `datetime.UTC`. En Windows usar huso fijo UTC-3 para ART.
- El zip de Glue debe incluir todo `pipelines/*.py`; no hardcodear la lista.
- El índice `barcode-index` es parcial: leer el ítem completo por clave.
- CloudFront + API Gateway + Lambda: `WTF_CSRF_SSL_STRICT=false` porque reescribe Host; estáticos con
  `?v=<mtime>` para invalidar caché.
- Escáner: sin spread de objetos en JS para WebViews viejos; usar `Object.assign`.
- Nunca subir credenciales ni claves temporales al repo.

## Próximos pasos
- [x] Seis features en `develop` y `main`; UI de Florencia fusionada (PR #1–#3).
- [x] Tests unitarios/E2E y batch real verificado en AWS.
- [x] Release `v1.0.0` en `main` (tag + GitHub Release).
- [ ] Terminar y entregar el video demo (≤ 5:00, sin subtítulos, voz IA).
- [ ] Validar escáner en iPhone real (Safari) si se retoma el pendiente.
- [ ] Rotar/retirar credenciales demo al cerrar el evento.

## Enlaces
- Demo: https://d1auin308obwv.cloudfront.net · Repo: https://github.com/AlexeyFernandezSuarez/kiosco-serverless
- Spec activa: `specs/features/001-auth-rbac/spec.md` · Roadmap: `specs/constitution/roadmap.md`
- Arquitectura: `docs/architecture.md` · Datos: `docs/data-model.md` · Calidad: `docs/quality/testing.md`
