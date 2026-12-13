# Plan — Spec 001

## Resumen técnico
Usuarios y auditoría viven en la tabla única de DynamoDB. El hash de contraseña sigue en werkzeug.
La sesión de Flask (cookie firmada) lleva `user_id` y `role`; un decorador impone los roles. La
auditoría se escribe por un repositorio dedicado, de modo que ninguna ruta escribe ítems crudos.

## Archivos creados o modificados
| Archivo | Responsabilidad | FR |
|---|---|---|
| `app/domain/user.py` | Enum `Role`, normalización, política de contraseña | FR-3, FR-8 |
| `app/domain/errors.py` | `AuthError`, `ForbiddenError`, `ConflictError` | FR-2, FR-4 |
| `app/application/auth.py` | `login`, `logout`, `create_employee`, `require_role` | FR-1, FR-2, FR-4, FR-7, FR-8 |
| `app/application/audit.py` | `record(actor, action, target)` | FR-6 |
| `app/infrastructure/repositories/users.py` | Acceso a DynamoDB para usuarios | FR-1, FR-3 |
| `app/infrastructure/repositories/audit.py` | Escritura append-only de auditoría | FR-6 |
| `app/interfaces/auth_routes.py` | `/`, `/index`, `/register`, `/logout` | FR-1, FR-5 |
| `app/interfaces/decorators.py` | `@login_required`, `@require_role` | FR-4, FR-7 |
| `app/templates/*` | Plantillas existentes, con campo CSRF agregado | FR-5 |
| `tests/domain/test_user.py` | Normalización de rol y política | FR-3, FR-8 |
| `tests/application/test_auth.py` | Matriz de login/logout/rol | FR-1, FR-2, FR-4, FR-8 |
| `tests/interfaces/test_auth_routes.py` | Contrato HTTP con el cliente de pruebas de Flask | FR-1, FR-5, FR-7 |

## Funciones puras / dominio
```python
def normalise_role(raw: str) -> Role            # "jefe" -> Role.JEFE, desconocido -> excepción
def hash_password(plain: str) -> str            # werkzeug pbkdf2:sha256
def verify_password(plain: str, hashed: str) -> bool
def session_expired(created_at: datetime, now: datetime, ttl_hours: int = 8) -> bool
```
`now` siempre es parámetro, nunca `datetime.now()` dentro del dominio, para que las pruebas sean
deterministas.

## Algoritmo / flujo
```
POST /index
  form = validar(username, password, csrf)
  user = users.get_by_username(form.username)
  si user es None o user.status != "ACTIVO": 401 genérico
  si not verify_password(form.password, user.password_hash): 401 genérico
  session.clear(); session["user_id"]=...; session["role"]=user.role
  audit.record(user.id, "LOGIN", "session")
  redirect(landing_url(user.role))
```

## Interfaz / API
| Ruta | Método | Auth | Comportamiento |
|---|---|---|---|
| `/index` | GET/POST | público | formulario de login / autenticar |
| `/` | GET | público | redirige a login o a la pantalla del rol |
| `/register` | GET/POST | JEFE | alta de empleado |
| `/logout` | POST | cualquiera | limpia la sesión y audita |

## Decisiones técnicas
- Sesión en cookie firmada en vez de almacén de sesiones en servidor → Lambda es sin estado →
  descartado: tabla de sesiones en DynamoDB (una lectura extra sin beneficio a esta escala).
- Decorador `@require_role` en vez de comprobaciones dentro de la ruta → un solo lugar para probar →
  descartado: ocultar botones en la plantilla (la seguridad no puede depender de la vista).
- Auditoría en tabla propia → append-only y sin partición caliente → descartado: mismo prefijo en la
  tabla principal.

## Estrategia de pruebas
- Unitarias: funciones puras de dominio con `now` determinista.
- Aplicación: repositorios falsos en memoria que implementan el mismo protocolo.
- Interfaz: cliente de pruebas de Flask y `moto` para DynamoDB donde se ejerza el repositorio.
- Seguridad: pruebas explícitas de 401/403 y de rechazo por CSRF.

## Riesgos y mitigaciones
- Ataques de tiempo en el login → ejecutar siempre `verify_password` contra un hash señuelo cuando el
  usuario no existe.
- Repetición de sesión después del logout → guardar `session_version` por usuario y compararla.
- CSRF en endpoints JSON → exigir el token en cabecera para llamadas de API.

## Orden de implementación
1. Dominio + pruebas. 2. Protocolo de repositorio + falso. 3. Login/logout. 4. Decorador RBAC.
5. CSRF. 6. Auditoría. 7. Pruebas de contrato HTTP.

## Cobertura de requisitos
| FR | Dónde se cubre | Prueba |
|---|---|---|
| FR-1 | `application/auth.py::login` | `test_auth.py::test_login_redirects_by_role` |
| FR-2 | `application/auth.py` | `test_auth.py::test_invalid_credentials_are_generic` |
| FR-3 | `domain/user.py` | `test_user.py::test_hash_is_pbkdf2` |
| FR-4 | `interfaces/decorators.py` | `test_auth_routes.py::test_employee_forbidden` |
| FR-5 | `app/main.py` (CSRFProtect) | `test_auth_routes.py::test_csrf_required` |
| FR-6 | `application/audit.py` | `test_auth.py::test_login_is_audited` |
| FR-7 | `domain/user.py` + decorador | `test_user.py::test_session_expiry` |
| FR-8 | `application/auth.py` | `test_auth.py::test_disabled_user_cannot_login` |
