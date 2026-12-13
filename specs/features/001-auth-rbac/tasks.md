# Tareas — Spec 001

- [ ] **T1. Dominio: roles, hash y caducidad de sesión.** FR-3, FR-7, FR-8
  - Terminado cuando: `pytest tests/domain/test_user.py` pasa con casos para `"jefe"`, rol
    desconocido, prefijo `pbkdf2:sha256` y caducidad a las 7 h y a las 9 h.
  - Estimación: 25 min. Depende de: —

- [ ] **T2. Protocolo de repositorio y repositorio DynamoDB de usuarios.** FR-1, FR-3
  - Terminado cuando: el repositorio falso y el real pasan la misma prueba de contrato; la forma del
    ítem queda documentada en `docs/data-model.md`.
  - Estimación: 30 min. Depende de: T1

- [ ] **T3. Casos de uso de login y logout.** FR-1, FR-2, FR-7, FR-8
  - Terminado cuando: redirección por rol, 401 genérico, rotación de sesión al entrar y usuario
    deshabilitado bloqueado.
  - Estimación: 30 min. Depende de: T2

- [ ] **T4. Decorador RBAC aplicado a las rutas protegidas.** FR-4
  - Terminado cuando: el empleado recibe 403 en `/dashboard/jefe`, `/precios`, `/proveedores` y
    `/registrar_empleados`; el dueño recibe 200.
  - Estimación: 20 min. Depende de: T3

- [ ] **T5. Protección CSRF en formularios y JSON.** FR-5
  - Terminado cuando: POST sin token devuelve 400; con token funciona; la plantilla incluye el campo
    oculto.
  - Estimación: 20 min. Depende de: T3

- [ ] **T6. Rastro de auditoría.** FR-6
  - Terminado cuando: login, logout y cambio de precio agregan un ítem con actor, acción, objetivo,
    fecha e IP; no existe código de actualización ni borrado.
  - Estimación: 25 min. Depende de: T3

- [ ] **T7. Pruebas de contrato HTTP y flujo de demostración.** FR-1..FR-8
  - Terminado cuando: `pytest tests/interfaces` pasa y la demo manual queda registrada en
    `validation.md`.
  - Estimación: 30 min. Depende de: T4, T5, T6
