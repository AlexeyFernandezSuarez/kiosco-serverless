# Validación — Spec 001

## Entorno
- Commit: _(se completa al implementar)_
- Fecha: _(pendiente)_
- Comandos: `pytest`, `flask --app app.main run`

## Matriz de requisitos
| FR | Prueba / evidencia | Resultado | Notas |
|---|---|---|---|
| FR-1 | `test_auth.py::test_login_redirects_by_role` | PENDIENTE | |
| FR-2 | `test_auth.py::test_invalid_credentials_are_generic` | PENDIENTE | |
| FR-3 | `test_user.py::test_hash_is_pbkdf2` | PENDIENTE | |
| FR-4 | `test_auth_routes.py::test_employee_forbidden` | PENDIENTE | |
| FR-5 | `test_auth_routes.py::test_csrf_required` | PENDIENTE | |
| FR-6 | `test_auth.py::test_login_is_audited` | PENDIENTE | |
| FR-7 | `test_user.py::test_session_expiry` | PENDIENTE | |
| FR-8 | `test_auth.py::test_disabled_user_cannot_login` | PENDIENTE | |

## Verificaciones manuales
- [ ] Crear un empleado como dueño, entrar con ese empleado y confirmar la pantalla de ventas.
- [ ] Intentar `/precios` como empleado: 403, no un bucle de redirección.
- [ ] Dejar la sesión inactiva 8 h (o falsear el reloj) y confirmar que pide autenticación.
- [ ] Confirmar que no aparece ninguna contraseña en claro en los logs de CloudWatch.

## Criterios de terminación
- [ ] Todos los FR en PASS o PARTIAL con justificación.
- [ ] Flujo de demostración funcionando de punta a punta en el entorno desplegado.
- [ ] Sin archivos fuera de alcance.

## Archivos fuera de alcance
No se esperan fuera de `app/`, `tests/` y `docs/data-model.md`.

## Veredicto
PENDIENTE (sin implementar)

## Pendientes
Decisión de límite de intentos (ver `clarification.md`).
