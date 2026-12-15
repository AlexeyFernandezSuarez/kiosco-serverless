# Entrega — Hackathon AWS 2026 (Código Facilito)

> Estado al **15/12/2026**: release **v1.0.0** integrada en `main`, demo actualizada en AWS con la
> UI de Florencia (PR #1–#3) y pruebas verificadas contra el entorno real. Queda terminar y subir el
> video de presentación (≤ 5:00, uno solo, sin subtítulos, voz IA).

## Campos listos para pegar

| Campo | Valor |
|---|---|
| **Título** | Kiosco Serverless — inventario y ventas FEFO en AWS |
| **Reto** | Productividad laboral |
| **Repositorio** | https://github.com/AlexeyFernandezSuarez/kiosco-serverless |
| **Demo** | https://d1auin308obwv.cloudfront.net |
| **Usuario demo** | `flor` |
| **Contraseña demo** | `kiosco-flor-2026` |
| **Vídeo** | _en producción (≤ 5:00, uno solo, sin subtítulos)_ |
| **Integrantes** | Alexey Fernández Suárez · Florencia Sombra |

### Descripción breve (versión larga, ~600 caracteres)

Kiosco Serverless es un sistema de inventario y punto de venta para kioscos de barrio, migrado de un
mainframe IBM LinuxONE (Flask + DB2 + COBOL) a AWS serverless. El dueño escanea con la cámara del
celular, el sistema descuenta siempre el lote que vence primero (FEFO) y avisa antes de que el
producto se pierda, sugiriendo combos que cubren el costo. El estado transaccional vive en DynamoDB;
cada noche AWS Glue procesa los datos con PySpark y escribe Parquet en S3, consultable con Athena.
Incluye 171 pruebas automatizadas offline, 5 pruebas end-to-end contra AWS real y una prueba HTTP de
14 comprobaciones contra la demo desplegada.

### Descripción corta (si el campo limita a ~200 caracteres)

Inventario y ventas FEFO para kioscos: escaneo con el celular, alertas antes del vencimiento y un
data lake en AWS (DynamoDB + Glue + Athena) que reemplaza un mainframe COBOL.

### Servicios de AWS usados (si piden detalle)

Lambda, API Gateway (HTTP), CloudFront, DynamoDB (tabla única + 4 GSIs), S3, Glue (PySpark),
Step Functions, EventBridge Scheduler, Athena, CloudWatch, Secrets Manager, IAM y Resource Groups.

## Antes de enviar

- [x] El repositorio sigue público y `main` tiene la versión entregada con tag `v1.0.0`
- [x] La demo abre en ventana de incógnito y el login demo funciona
- [x] E2E HTTP 14/14 y 5 pruebas E2E con boto3 contra AWS real en verde
- [ ] El vídeo dura **≤ 5:00** (cronómetro, no confiar en el editor) y es **uno solo**
- [ ] El vídeo muestra: problema en dos frases, demo funcional, arquitectura AWS y resultados
- [ ] No hay claves ni datos personales en el vídeo ni en el repositorio
- [ ] El formulario incluye a **todas** las personas que participaron

## Guion del vídeo (≤ 5:00, sin subtítulos)

| Tramo | Qué mostrar |
|---|---|
| 0:00–0:20 | Portada y problema: el cuaderno del kiosco y lo que se vence sin avisar |
| 0:20–0:50 | Problema y propuesta: vencimientos, márgenes y mainframe → AWS serverless |
| 0:50–1:10 | Login y tablero del dueño en la demo real de CloudFront |
| 1:10–1:35 | Depósito/Productos y alta de producto en el modal de Precios |
| 1:35–1:55 | Proveedores, compra de un lote y vencimiento próximo |
| 1:55–2:15 | Escáner y venta FEFO con descuento de stock |
| 2:15–2:40 | Vencimientos: alerta, combo sugerido con margen y oferta guardada |
| 2:40–3:15 | Arquitectura AWS: tiempo real y batch nocturno Glue → Parquet → Athena |
| 3:15–3:40 | Calidad y migración: 171 pruebas, 5 E2E AWS, 14/14 HTTP |
| 3:40–4:00 | Cierre: URL de la demo, repo y equipo |

## Después del envío

- Guardar el comprobante del formulario.
- Confirmar release `v1.0.0` en GitHub con el video enlazado si corresponde.
- Rotar la contraseña demo y, si se publicó, retirarla del README al terminar el evento.
