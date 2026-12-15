# MEMORY.md — Kiosco Serverless

Memoria de trabajo entre sesiones. Máximo ~60 líneas. Sin secretos.

## Estado actual
- Bootstrap completado y publicado: repo `https://github.com/AlexeyFernandezSuarez/kiosco-serverless`
  (público, rama por defecto `develop`, `main` reservada para releases de git flow).
- **Seis features implementadas y desplegadas**: 145 pruebas de app + 12 de pipelines (157).
- **UI propiedad de Florencia**: no se sobrescribe ni se revierte; ver `docs/ui-design.md`.
- **Despliegue 14/12 (noche)**: `KioscoApi` actualizado con el merge `a96d3b9` de Florencia + la
  redirección `/deposito` → `/productos`; E2E 14/14 y UI nueva verificada a 390/800 px.
- **Productos = Depósito**: `/productos` es la pantalla única; `/deposito` solo redirige. El alta
  de producto vive en el modal de Precios, con cámara.
- UI responsive (006): barra inferior, tablas como tarjetas, escáner con recuadro y errores visibles.
- Autoría: Florencia es autora del sistema original y coautora de la migración (aportó negocio,
  revisión y decisiones); el repo se transferirá a su cuenta al cerrar la entrega.
- Dos usuarios demo: `alex` (para pruebas del equipo) y `flor` (para Florencia).
- Escaneo con cámara en el alta desde Precios (`barcode.js` y `camara_campo.js` compartidos).
- Tablero real del dueño: ventas del día, stock bajo, vencimientos y atajos.
- Cámara en formularios: `camara_campo.js` conecta cualquier campo por atributos `data-camara`
  (alta desde Precios y compra). Un solo componente, sin JavaScript por pantalla.
- Escáner con tres motores: `BarcodeDetector` nativo (Android/macOS), ZXing en WebKit/Firefox y Quagga
  de último respaldo; recuadro por presencia y guía. Diagnóstico `?debug=1`.
- `base.html` carga Google Fonts (`fonts.googleapis.com`): funciona hoy, pero es una dependencia
  externa. Vendorizarla requiere acuerdo con Florencia; no cambiar sin su visto bueno.
- Leche de la demo usa `7791234567898` (EAN-13 válido). Para cambiar datos: leer el ítem **completo** por
  clave (get_item), nunca desde `barcode-index`: la proyección es parcial y un `put` borra atributos.
- **Tablet Samsung (WebView viejo)**: ZXing y la cámara trasera funcionan, pero el video se pone
  negro a los 1–2 s aunque el stream sigue vivo. **Parked** por decisión del usuario (15/12).
- Escáner: la página Vender no cargaba `barcode.js` (cámara muerta); corregido. Área visible antes
  de inicializar, límite de 12 s y panel con `?debug=1` para probar en teléfono.
- Estados vacíos explícitos y botón de envío con “Guardando…” (evita el doble envío).
- Errores de formulario junto al campo (con `aria-invalid`), sin perder lo escrito.
- Compatibilidad verificada de 320 a 2560 px (docs/quality/responsive.md); Lighthouse a11y 100.
- Corte: desde 640 px de ancho y 460 px de alto, barra superior (tablet en dos filas hasta 1024;
  después una sola). Teléfonos apaisados (alto <460) conservan la barra inferior.
- La barra inferior usa flex, no grid (WebViews viejos apilaban los destinos).
- Compatibilidad con WebViews viejos: sin `gap` de flex, sin `inset` y **sin spread de objetos**
  (`{...x}`): rompía el archivo entero de `barcode.js` y el botón decía “el lector no cargó”. Usar
  `Object.assign`. Los márgenes/posiciones van explícitos.
- Cámara: se abre con `exact environment`; si no se confirma trasera, se prueban hasta 4 `deviceId`
  **sin exigir resolución**. El id elegido se guarda aparte (getSettings puede no traerlo) y Quagga lo
  recibe. Adaptador ZXing en **ES5** + polyfills ES2015 (globalThis, Array.from, find/includes, Object.*, TextDecoder):
  en la tablet ZXing inicializaba a medias y `BarcodeFormat` quedaba undefined. `?debug=1` muestra
  `dispositivos`, `ZXing` y el error real de la librería/adaptador.
- Video del escáner promovido a capa GPU (`translateZ(0)`): en WebViews Android el video se ponía
  negro al dibujar el canvas del recuadro encima, aunque siguiera entregando frames.
- Estáticos con `?v=<mtime>` (Jinja `asset_v`) y el cargador de ZXing hereda la versión: sin esto
  el navegador seguía ejecutando JS viejo después de cada corrección.
- Atenuación del recuadro solo en el detector nativo de Android: en ZXing una caja mal mapeada
  oscurecía todo el visor y parecía que la cámara se apagaba a los 1-2 s.
- Mensajes de cámara arriba del visor (en tablet quedaban bajo el pliegue) y espera máxima de 3 s
  al detector; si no llega, Quagga. El botón siempre reacciona.
- Batch en AWS verificado: Glue `kiosco-nightly` SUCCEEDED, Parquet en
  `s3://kiosco-lake-123536463822/{costs,sales,expiry}/dt=2026-12-13/` y Athena responde.
- Estado: `KioscoData`, `KioscoApi`, `KioscoBatch` e `KioscoInventory` desplegados.
- Pruebas: 157 automatizadas + `scripts/e2e.py` (14/14 contra CloudFront).
- Informe técnico en `docs/report/Informe-Migracion.pdf` (13 páginas: portada sin número, índice clickeable con
  romanos y cuerpo desde 1; autoría compartida con Florencia como principal).
- Diagramas exportados a PNG con el CLI de draw.io (`--export --format png --scale 2`).
- Acceso: AWS verificado (usuario en grupo, MFA activa, simulación de permisos OK).
  GitHub: Florencia es colaboradora con permiso `write` (invitación aceptada).
- Nueve diagramas drawio en `docs/diagrams/`, con PNG exportados.
- Siguiente: validar el escáner en iPhone real, grabar el vídeo y publicar la release v1.0.
- Desplegado en AWS: stacks `KioscoData` y `KioscoApi`.
  Demo: https://d1auin308obwv.cloudfront.net (usuarios `alex` y `flor`).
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
- 2026-12-14 — Flask + Mangum en Lambda en vez de reescribir la interfaz — conserva las 18 rutas y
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
- Glue 4.0 corre Python 3.10: nada de `datetime.UTC` (ruff lo reescribe si el target es 3.12).
- El índice KEYS_ONLY devuelve solo claves: hay que leer el ítem completo (pasó 2 veces).
- El zip de Glue debe incluir todo `pipelines/*.py`; una lista hardcodeada dejó afuera un módulo.
- `zoneinfo` no tiene base de zonas en Windows: la fecha comercial usa un huso fijo UTC-3
  (Argentina sin horario de verano desde 2009).
- El GSI `barcode-index` proyecta solo claves + 3 atributos: la búsqueda devuelve el
  `product_id` y el repositorio hace una segunda lectura. Leer el ítem del índice
  directamente revienta con `KeyError: 'barcode'` (pasó y está corregido).
- La contraseña temporal de un usuario IAM nunca va al repositorio ni a la documentación.

## Próximos pasos
- [x] Las seis features implementadas y fusionadas en `develop` (la 006 entró con 12 commits).
- [x] Diagramas drawio generados y PNG exportados.
- [x] Repositorio público creado con `main` + `develop`.
- [ ] Validar el escáner en iPhone real (Safari) y grabar el vídeo (≤ 5:00).
- [ ] Release: `git flow release start 1.0` → `main` + tag `v1.0`.
- Ramas locales de respaldo del reescrito de autores: `backup/pre-fix-*` (se pueden borrar).

## Enlaces
- Spec activa: `specs/features/001-auth-rbac/spec.md`
- Roadmap: `specs/constitution/roadmap.md`
- Arquitectura: `docs/architecture.md` · Modelo de datos: `docs/data-model.md`
