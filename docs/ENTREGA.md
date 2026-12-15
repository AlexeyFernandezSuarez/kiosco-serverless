# Entrega — Hackathon AWS 2026 (Código Facilito)

> Estado del formulario al **14/12/2026 02:45 CDMX**: **todavía no publicado**. La página del evento
> solo muestra el enlace del registro (ya cerrado) y el canal de YouTube no tiene anuncio nuevo. Un
> vigilante horario revisa las fuentes oficiales y avisa cuando aparezca.
>
> Cierre: **14/12/2026 23:59 CDMX = 15/12 05:59 UTC = 15/12 02:59 ART**. Sin prórroga.

## Campos listos para pegar

| Campo | Valor |
|---|---|
| **Título** | Kiosco Serverless — inventario y ventas FEFO en AWS |
| **Reto** | Productividad laboral |
| **Repositorio** | https://github.com/AlexeyFernandezSuarez/kiosco-serverless |
| **Demo** | https://d1auin308obwv.cloudfront.net |
| **Usuario demo** | `flor` |
| **Contraseña demo** | `kiosco-flor-2026` |
| **Vídeo** | _pendiente de grabar y subir (≤ 5:00, uno solo)_ |
| **Integrantes** | Alexey Fernández Suárez · Florencia Sombra |

### Descripción breve (versión larga, ~600 caracteres)

Kiosco Serverless es un sistema de inventario y punto de venta para kioscos de barrio, migrado de un
mainframe IBM LinuxONE (Flask + DB2 + COBOL) a AWS serverless. El dueño escanea con la cámara del
celular, el sistema descuenta siempre el lote que vence primero (FEFO) y avisa antes de que el
producto se pierda, sugiriendo combos que cubren el costo. El estado transaccional vive en DynamoDB;
cada noche AWS Glue procesa los datos con PySpark y escribe Parquet en S3, consultable con Athena.
Incluye 157 pruebas automatizadas y una prueba end-to-end de 14 comprobaciones contra el entorno real.

### Descripción corta (si el campo limita a ~200 caracteres)

Inventario y ventas FEFO para kioscos: escaneo con el celular, alertas antes del vencimiento y un
data lake en AWS (DynamoDB + Glue + Athena) que reemplaza un mainframe COBOL.

### Servicios de AWS usados (si piden detalle)

Lambda, API Gateway (HTTP), CloudFront, DynamoDB (tabla única + 4 GSIs), S3, Glue (PySpark),
Step Functions, EventBridge Scheduler, Athena, CloudWatch, Secrets Manager, IAM y Resource Groups.

## Antes de enviar

- [ ] El repositorio sigue público y `main` tiene la versión entregada con tag `v1.0`
- [ ] La demo abre en ventana de incógnito y el login demo funciona
- [ ] El vídeo dura **≤ 5:00** (cronómetro, no confiar en el editor) y es **uno solo**
- [ ] El vídeo muestra: problema en dos frases, demo funcional, arquitectura AWS y resultados
- [ ] No hay claves ni datos personales en el vídeo ni en el repositorio
- [ ] El formulario incluye a **todas** las personas que participaron
- [ ] Envío hecho con al menos 2 horas de margen

## Guion sugerido para el vídeo (5:00)

| Tramo | Qué mostrar |
|---|---|
| 0:00–0:20 | Portada y problema: el cuaderno del kiosco y lo que se vence sin avisar |
| 0:20–1:00 | Login, catálogo y alta de producto con margen |
| 1:00–2:00 | Compra de un lote, **escaneo desde el teléfono** y venta FEFO (se ve el lote elegido) |
| 2:00–2:40 | Alertas: producto por vencer y combo con margen calculado en el servidor |
| 2:40–4:00 | Arquitectura: CloudFront → API → Lambda → DynamoDB; Scheduler → Step Functions → Glue → Parquet → Athena (con la consulta real) |
| 4:00–4:40 | Calidad y migración: 157 pruebas, 14/14 E2E, qué se reemplazó del mainframe |
| 4:40–5:00 | Cierre: URL y repo en pantalla |

## Después del envío

- Guardar el comprobante del formulario.
- Tag `v1.0` y release en GitHub.
- Rotar la contraseña demo y, si se publicó, retirarla del README al terminar el evento.
