# MEMORY.md — Kiosco Serverless

Memoria de trabajo entre sesiones. Máximo ~60 líneas. Sin secretos.

## Estado actual
- Bootstrap completado y publicado: repo `https://github.com/AlexeyFernandezSuarez/kiosco-serverless`
  (público, rama por defecto `develop`, `main` reservada para releases de git flow).
- Features 001 a 004 implementadas (auth, catálogo, venta FEFO y alertas/combos): 111 pruebas.
- Nueve diagramas drawio en `docs/diagrams/` (falta exportar los PNG desde draw.io).
- Siguiente: feature 005 (batch PySpark + data lake: costos promedio, históricos y Athena).
- Desplegado en AWS: stacks `KioscoData` y `KioscoApi`.
  API y demo: https://6h4c7eiyd9.execute-api.us-east-1.amazonaws.com (usuario demo `flor`).
- Lambda `kiosco-api` (Python 3.12, x86_64) empaquetada con `scripts/build_lambda.py`.
- CloudFront delante del API (WTF_CSRF_SSL_STRICT=false porque reescribe el Host).
- La sesión se valida contra DynamoDB en cada petición protegida: usuario borrado o
  deshabilitado pierde el acceso de inmediato.
- Cuenta AWS `123536463822`, región `us-east-1`. Bedrock bloqueado a nivel de cuenta (no se usa).
- Acceso de la compañera: usuario IAM `florencia.dev` con MFA obligatoria (ver "Acceso").

## Decisiones (y por qué)
- 2026-12-14 — Documentación y comentarios en **español**; identificadores en inglés — requisito del
  evento Código Facilito (México). Alternativa descartada: inglés canónico.
- 2026-12-14 — Mantener `legacy/` intacto dentro del repo — referencia de comportamiento para las
  pruebas de paridad y para la historia de la migración.
- 2026-12-14 — Flask + Mangum en Lambda en vez de reescribir la interfaz — conserva las 20 rutas y
  las plantillas Jinja; el riesgo de la migración queda en la capa de datos.
- 2026-12-14 — DynamoDB tabla única con `LOT#<vencimiento>#<id>` — FEFO pasa a ser una consulta
  ordenada en vez de un `ORDER BY` con scan. Alternativa: Aurora Serverless v2 (más caro, más frío).
- 2026-12-14 — Analítica fuera de DynamoDB, en S3 + Parquet + Glue + Athena — reemplaza el
  intercambio de ficheros planos del mainframe; DynamoDB no sirve para escanear en BI.
- 2026-12-14 — Se mantiene `pbkdf2:sha256`, sesión firmada, CSRF y RBAC — es lo que la app ya hace;
  Cognito queda documentado como alternativa en `docs/adr/0003-auth.md`.
- 2026-12-14 — CDK en Python — un solo lenguaje para app, pipelines e infraestructura.
- 2026-12-14 — Acceso para la compañera: grupo IAM `kiosco-developers`, usuario `florencia.dev`,
  MFA obligatoria y sin claves permanentes. Política validada con `iam:SimulatePrincipalPolicy`.

## Aprendizajes y errores a evitar
- `legacy/app.py` vende **una unidad por escaneo**; conservarlo en FEFO para que sea comparable.
- La consulta FEFO original usa `ORDER BY FECHAVENCIMIENTO ASC`; en DynamoDB eso va en la sort key.
- Glue tarda 1–3 min en arrancar: nunca presentar el batch como síncrono en una demo.
- CloudFront + API Gateway + Lambda: los estáticos salen de S3, no atraviesan Flask.
- `zoneinfo` no tiene base de zonas en Windows: la fecha comercial usa un huso fijo UTC-3
  (Argentina sin horario de verano desde 2009).
- El GSI `barcode-index` proyecta solo claves + 3 atributos: la búsqueda devuelve el
  `product_id` y el repositorio hace una segunda lectura. Leer el ítem del índice
  directamente revienta con `KeyError: 'barcode'` (pasó y está corregido).
- La contraseña temporal de un usuario IAM nunca va al repositorio ni a la documentación.

## Próximos pasos
- [x] Features 001 a 004 implementadas con 111 pruebas (ver `validation.md`).
- [x] Diagramas drawio generados (falta exportar PNG).
- [x] Repositorio público creado con `main` + `develop`.

## Enlaces
- Spec activa: `specs/features/001-auth-rbac/spec.md`
- Roadmap: `specs/constitution/roadmap.md`
- Arquitectura: `docs/architecture.md` · Modelo de datos: `docs/data-model.md`
