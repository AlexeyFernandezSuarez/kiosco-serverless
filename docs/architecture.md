# Arquitectura — Kiosco Serverless

## Contexto y objetivos
La aplicación original corre en una VM de IBM LinuxONE con DB2 en Docker: la web atiende el escaneo
y las ventas, y un módulo COBOL procesa ficheros planos de noche. El objetivo de la migración es
conservar el comportamiento y las pantallas, y mover la operación a servicios gestionados: Lambda
para la web, DynamoDB para lo transaccional y un data lake en S3 para la analítica.

Los objetivos medibles están en `specs/constitution/mission.md`; los no-objetivos también.

## Diagrama de alto nivel
```mermaid
flowchart LR
  U[Empleado / Dueño<br/>celular] -->|HTTPS| CF[CloudFront]
  CF -->|estáticos| S3S[(S3 static)]
  CF -->|/api y páginas| API[API Gateway HTTP]
  API --> L[Lambda Flask + Mangum]
  L --> DDB[(DynamoDB<br/>tabla única)]
  L -->|lee/escribe| S3L[(S3 lake Parquet)]
  EB[EventBridge Scheduler<br/>03:00] --> SF[Step Functions]
  SF --> G[Glue PySpark]
  G -->|Parquet dt=| S3L
  G -->|avg_cost / alertas| DDB
  A[Athena] -->|SQL| S3L
  L -->|auditoría| DDB
```

Los diagramas detallados (contexto, contenedores, ER, DynamoDB, secuencia FEFO, pipeline, UML y mapa
de servicios) están en `docs/diagrams/` como archivos `.drawio` y su `.png`.

## Módulos y responsabilidades
| Módulo | Responsabilidad | No hace |
|---|---|---|
| `app/interfaces/` | Rutas HTTP, plantillas Jinja, validación de formularios | Reglas de negocio |
| `app/application/` | Casos de uso: vender, comprar, alertar, autenticar | Acceso directo a AWS |
| `app/domain/` | Reglas puras: FEFO, costo promedio, márgenes, roles | I/O |
| `app/infrastructure/` | DynamoDB, S3, parámetros, clientes AWS | Decidir reglas |
| `pipelines/` | Jobs PySpark del batch nocturno | Atender peticiones |
| `infra/` | Stacks CDK y permisos | Lógica de negocio |
| `legacy/` | Referencia histórica, solo lectura | Ejecutarse en producción |

## Límites y dependencias
- Las dependencias apuntan hacia dentro: `interfaces → application → domain`; `infrastructure`
  implementa puertos definidos por `application`.
- `domain/` no importa `boto3`, `flask` ni nada de AWS. Si lo necesita, la regla está mal ubicada.
- `legacy/` no se importa nunca: es texto de referencia, no un paquete.

## Flujo de datos
1. **Escaneo**: navegador → `GET /scanner/lookup?barcode=` → aplicación → repositorio → DynamoDB
   (GSI por código) → lote más próximo devuelto.
2. **Venta**: `POST /venta/confirmar` → caso de uso → actualización condicional del lote (FEFO) →
   venta + detalle + auditoría en una transacción.
3. **Compra**: `POST /registrar_compra` → creación de lote con costo y vencimiento → auditoría.
4. **Batch**: Scheduler → Step Functions → Glue lee DynamoDB vía export o lectura por partición,
   calcula y escribe Parquet `dt=` + actualiza DynamoDB + registra `batch_runs`.
5. **Reporte**: Athena consulta el lake; el resultado se muestra o se exporta.

## Patrones y por qué
- **Repositorio**: aísla claves de DynamoDB y permite dobles en pruebas.
- **Monolito modular**: un despliegue, límites claros; no se justifica microservicios con un kiosco.
- **Eventos económicos append-only**: venta, compra, ajuste y auditoría; el stock es proyección.
- **Idempotencia por fecha** en el batch: repetir una corrida no duplica datos.

## Errores y registro
- Errores de dominio (`AuthError`, `ForbiddenError`, `ConflictError`, `ValidationError`) se traducen
  a códigos HTTP en `interfaces/`; nunca se filtra un stack trace al usuario.
- Todo log es JSON con `level`, `route`, `user_id` (si aplica), `ms` y un `code` estable.
- CloudWatch Logs con retención de 30 días; alarmas por errores y por p95 de latencia.

## Configuración y entornos
| Variable | Uso | Entorno |
|---|---|---|
| `SECRET_KEY` | Firma de sesión y CSRF | Producción (SSM/Secrets) y local (`.env`) |
| `TABLE_NAME` | Tabla DynamoDB | Todas |
| `LAKE_BUCKET` | Data lake | Todas |
| `STATIC_BUCKET` | Frontend | Producción |
| `ALERT_EMAIL` | Avisos del batch | Producción |

No hay configuración por entorno en el código: se lee del entorno y `.env.example` documenta los
nombres.

## Seguridad y privacidad
- `pbkdf2:sha256`, sesión firmada, CSRF, RBAC en la capa de aplicación, auditoría append-only.
- DynamoDB con cifrado gestionado; S3 con bloqueo de acceso público y cifrado SSE-S3.
- Sin datos personales de clientes; solo nombre, teléfono y email de empleados.
- Detalle y checklist en `docs/quality/security.md`.

## Observabilidad
- Métricas EMF: `SaleCompleted`, `SaleLatencyMs`, `BatchRowsWritten`, `BatchDurationMs`,
  `AuthFailures`.
- Alarmas: errores de Lambda > 5 en 10 min; p95 de API > 2 s; fallo del batch.
- Presupuesto de 10 USD/mes con alerta al 80 %.

## Mapa de carpetas
```
app/
  domain/          reglas puras (FEFO, costos, roles)
  application/     casos de uso y puertos
  infrastructure/  adaptadores DynamoDB/S3
  interfaces/      rutas Flask y plantillas
  static/          CSS, JS (barcode.js, detector_extra.js, zxing_detector.js, camara_campo.js,
                   formularios.js, scanner.js) y vendor (quagga, zxing), imágenes
  templates/       Jinja2
infra/             stacks CDK
pipelines/         jobs PySpark + runner local
tests/             unitarios, aplicación, contrato, paridad
docs/              arquitectura, datos, pipeline, calidad, ADR, diagramas
specs/             constitución y features
legacy/            aplicación original (solo lectura)
```

## Inventario, etiquetas y Grupo de Recursos

Todo recurso del proyecto se etiqueta en la raíz de CDK (`project=kiosco-serverless`,
`environment=demo`, `owner=alexey`). Con esa etiqueta se construye el **Grupo de Recursos**
`kiosco-serverless`, que es la vista única de la aplicación en la consola.

```bash
python scripts/audit_resources.py   # falla si algo agrupable quedó suelto
```

Límites reales de AWS (verificados con la API, no supuestos):

| Recurso | ¿En el grupo? | Motivo |
|---|---|---|
| DynamoDB, S3, Lambda, CloudFront, API, Secrets Manager, Logs, stacks | Sí | soportan etiquetas y el filtro `AWS::AllSupported` |
| Log groups creados en runtime | Sí, etiquetados con la API de Logs | CloudFormation no los crea, así que CDK no puede etiquetarlos |
| Roles IAM | No | `AWS::IAM::Role` no es un tipo válido en grupos por etiqueta y la API de etiquetado no indexa IAM |
| Stage de API Gateway | No | `AWS::ApiGatewayV2::Stage` no es un tipo válido en grupos por etiqueta |

Para esos dos últimos la consola ofrece la vista por **stack** (`KioscoData`, `KioscoApi`,
`KioscoInventory`), que sí los incluye. El script de auditoría los informa aparte para que no haya
dudas de dónde están.

## Decisiones y alternativas
Ver `docs/adr/`:
- `0001` registro de decisiones.
- `0002` DynamoDB en vez de Aurora/DB2.
- `0003` autenticación propia en vez de Cognito.
- `0004` Glue + Parquet + Athena en vez de EMR o base analítica.
