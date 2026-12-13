# Validación — Spec 001

## Entorno
- Commit: rama `feature/001-auth-rbac` (pendiente de merge en `develop`)
- Fecha: 2026-12-14
- Comandos: `pytest` (29 pruebas), `ruff check .`, `ruff format --check .`
- Python 3.12, Flask 3, pytest 9

## Matriz de requisitos
| FR | Prueba / evidencia | Resultado | Notas |
|---|---|---|---|
| FR-1 | `test_auth_routes.py::test_login_de_empleado_redirige_a_ventas` y `::test_login_de_duenio_redirige_al_tablero` | PASS | cada rol aterriza en su pantalla |
| FR-2 | `test_auth_routes.py::test_login_invalido_responde_401_y_no_revela` + `test_auth.py::test_usuario_inexistente_da_el_mismo_error` | PASS | mismo mensaje y mismo registro para usuario inexistente, clave mala o inactivo |
| FR-3 | `test_user.py::test_hash_pbkdf2_y_verificacion` | PASS | prefijo `pbkdf2:sha256:`, 260 000 iteraciones |
| FR-4 | `test_auth_routes.py::test_empleado_no_entra_al_tablero_del_duenio` + `test_auth.py::test_empleado_no_puede_dar_de_alta` | PASS | se valida en el caso de uso y en el decorador, no en la plantilla |
| FR-5 | `test_auth_routes.py::test_csrf_obligatorio_cuando_esta_activo` | PASS | POST sin token → 400 |
| FR-6 | `test_auth.py::test_login_correcto_devuelve_usuario_y_audita` + `test_auth_routes.py::test_logout_limpia_la_sesion_y_audita` | PASS | LOGIN, LOGIN_FAILED, LOGOUT y USER_CREATED |
| FR-7 | `test_user.py::test_sesion_vigente_y_caducada` + `test_auth_routes.py::test_sesion_caducada_pide_login_otra_vez` | PASS | 8 horas absolutas desde el inicio |
| FR-8 | `test_auth.py::test_usuario_inactivo_no_entra_aunque_la_clave_sea_correcta` | PASS | mismo 401, sin enumeración |
| extra | `test_auth_routes.py::test_usuario_eliminado_pierde_la_sesion` y `::test_usuario_deshabilitado_pierde_la_sesion` | PASS | la cookie firmada se revalida contra DynamoDB en cada petición protegida |

## Verificaciones manuales
- [ ] Crear un empleado como dueño en el entorno desplegado y entrar con ese empleado.
- [ ] Intentar `/dashboard/jefe` como empleado en el navegador: 403 visible, sin bucle.
- [ ] Dejar la sesión inactiva 8 h (o falsear el reloj) y confirmar que pide login.
- [ ] Revisar CloudWatch y confirmar que ninguna contraseña aparece en los logs.

> Las verificaciones manuales requieren el despliegue de la API (stack `KioscoApi`), que todavía no
> existe: se completan al implementar la infraestructura del API.

## Criterios de terminación
- [x] Todos los FR en PASS o PARTIAL con justificación.
- [ ] Flujo de demostración en el entorno desplegado (pendiente de `KioscoApi`).
- [x] Sin archivos fuera de alcance: solo `app/`, `tests/` y `docs/data-model.md`.

## Archivos fuera de alcance
Ninguno.

## Veredicto
APPROVED (parte automatizada). Las verificaciones manuales quedan pendientes del despliegue.

## Pendientes
- Límite de intentos de login (Q-1 en `docs/discovery/open-questions.md`): decidido 5 intentos / 15
  min con contador y TTL; se implementa junto con la feature 002 o antes si el usuario lo pide.
- `session_version`: el campo existe en el modelo, pero la invalidación global de sesiones se activa
  cuando exista la pantalla de cambio de contraseña.
