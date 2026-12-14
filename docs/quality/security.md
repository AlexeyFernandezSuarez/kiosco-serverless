# Seguridad — Kiosco Serverless

## Modelo de amenazas (resumen)
| Activo | Amenaza | Control |
|---|---|---|
| Contraseñas | Cracking offline tras una filtración | `pbkdf2:sha256`, sal por usuario, ≥260k iteraciones |
| Cookie de sesión | Robo o repetición | Cookie firmada, `HttpOnly`, `SameSite=Lax`, `Secure` en producción, TTL 8 h |
| Precios y stock | Cambio no autorizado por un empleado | RBAC validado en servidor y auditoría append-only |
| Formularios | CSRF | Token de Flask-WTF en toda petición que cambia estado |
| Cuenta AWS | Filtración de credenciales de un desarrollador | Grupo IAM acotado al proyecto + MFA obligatoria |
| Data lake | Exposición de datos personales | Sin PII en el lake; solo el usuario necesario para auditoría |
| Repositorio | Filtración de secretos | `.env` ignorado, `.env.example` solo con nombres |

## Autenticación y autorización
- Hash: werkzeug `pbkdf2:sha256` (igual que `legacy/`).
- Sesión: cookie firmada de Flask; `session_version` por usuario invalida sesiones viejas al cerrar.
- Roles: `JEFE` (dueño) y `EMPLEADO` (empleado). Se imponen con `@require_role` en la capa de
  aplicación, nunca solo ocultando botones.
- Límite de intentos: 5 fallos / 15 minutos por usuario+IP, con contador y TTL.

## Acceso a AWS (desarrolladores)
El acceso se otorga a personas, no al código:

| Elemento | Valor |
|---|---|
| Grupo IAM | `kiosco-developers` |
| Política | `kiosco-developer-access` (servicios del proyecto + roles del proyecto) |
| Permitido | CloudFormation, S3, Lambda, API Gateway, DynamoDB, Glue, Athena, EventBridge, Scheduler, Step Functions, CloudWatch, CloudFront, SNS, SQS, lectura de KMS, SSM, Budgets |
| Límites de IAM | `CreateRole`/`PassRole` solo sobre roles `kiosco-*` y `Kiosco*`; `PassRole` al rol de ejecución de CloudFormation; no puede crear usuarios, grupos ni políticas |
| Bootstrap | `sts:AssumeRole` sobre `arn:aws:iam::123536463822:role/cdk-*` para que CDK despliegue |
| MFA | **Obligatoria**: una sentencia de denegación bloquea todo sin segundo factor |
| Claves de acceso | Cada desarrollador **puede crear la suya, solo con MFA activa y solo para su propio usuario**. Sirve únicamente para pedir credenciales temporales con `sts:get-session-token`; las llamadas a la API siguen exigiendo MFA |

### Uso de la clave de acceso (CLI)

La clave de acceso **no abre el proyecto por sí sola**: la política exige MFA, y una clave de largo
plazo no aporta ese contexto. El flujo es:

```bash
aws sts get-session-token   --serial-number arn:aws:iam::123536463822:mfa/<dispositivo>   --token-code <código>          # devuelve credenciales temporales
export AWS_ACCESS_KEY_ID=... AWS_SECRET_ACCESS_KEY=... AWS_SESSION_TOKEN=...
```

Rotación: borrar la clave vieja (`iam:DeleteAccessKey` está permitido para el propio usuario) antes de
crear la nueva. La clave secreta se muestra una sola vez y no se guarda en el repositorio.

### Excepción de arranque para el MFA
Una política que niega todo sin MFA tiene un problema de huevo y gallina: el usuario no puede
configurar su propio segundo factor si el flujo de alta está denegado. La sentencia de denegación
excluye, por eso, solo las acciones de alta y gestión del propio MFA:

`CreateVirtualMFADevice`, `DeleteVirtualMFADevice`, `ListVirtualMFADevices`, `EnableMFADevice`,
`ResyncMFADevice`, `DeactivateMFADevice`, `ListMFADevices`, `GetUser`, `ChangePassword`,
`GetAccountPasswordPolicy`, `GetSessionToken`.

Además, `iam:ListVirtualMFADevices` **no admite permisos por recurso**: IAM exige `Resource: "*"`.
Se concede solo esa acción a nivel de cuenta; crear y borrar dispositivos queda acotado a `mfa/*`, y
activar/desactivar MFA queda acotado al propio usuario. Ese equilibrio se verificó con
`iam:SimulatePrincipalPolicy` (sin MFA: alta de MFA permitida, `CreateUser`/`PutUserPolicy` y
acciones del proyecto denegadas).

Verificado con `aws iam simulate-principal-policy`: acciones del proyecto permitidas con MFA,
denegadas sin MFA y `iam:PassRole` sobre un rol ajeno denegado.

No guardar contraseñas, claves ni tokens en este repositorio ni en la documentación.

**Excepción deliberada:** la cuenta de demostración (`flor`) se publica en el README para que el
jurado pueda entrar sin fricción. No tiene datos reales, no puede administrar la plataforma y se
rota al terminar el evento. Cualquier otra credencial sigue la regla general.

## Validación de entrada y salida
- Todo formulario se valida en servidor; los montos se parsean como enteros en centavos.
- Códigos de barras: `^[0-9]{8,14}$`; se rechaza cualquier otra cosa antes de tocar la base.
- Ninguna entrada se interpola en expresiones de DynamoDB: se usan parámetros.
- Las plantillas escapan por defecto; `|safe` está prohibido salvo para HTML generado y revisado.

## Dependencias
- Versiones fijadas en `requirements*.txt`.
- Una dependencia nueva requiere entrada de ADR (motivo, tamaño, mantenimiento, alternativas).
- `pip-audit` corre en CI; un hallazgo de severidad alta bloquea el merge.

## Datos personales
- Se guardan: usuario, nombre, teléfono y email de empleados.
- No se guardan: documentos de identidad, datos de pago ni datos de clientes.
- Retención: auditoría 12 meses; ventas 5 años (contable), ambas también en el lake.

## Lista previa al despliegue
- [ ] `SECRET_KEY` desde el entorno, sin valor por defecto.
- [ ] `SESSION_COOKIE_SECURE=true` en producción.
- [ ] Ningún `.env` en el commit.
- [ ] Roles IAM por función y de mínimo privilegio.
- [ ] Alarmas de CloudWatch activas (errores y p95).
- [ ] Alerta de presupuesto configurada.
