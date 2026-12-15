# Principios — Kiosco Serverless

No son negociables. Si un cambio viola uno, el cambio está mal hasta que este archivo se modifique
de forma deliberada.

## 1. La especificación manda
- **Implica**: el comportamiento se define en `specs/`; el código se deriva. Un cambio funcional
  empieza en la spec.
- **Se verifica**: cada PR referencia un `FR-n`; `validation.md` mapea requisitos a evidencia.

## 2. `legacy/` es la referencia, no el objetivo
- **Implica**: `legacy/` nunca se modifica; si una regla es ambigua, gana el comportamiento original
  hasta que una spec diga lo contrario.
- **Se verifica**: `git status legacy/` se mantiene limpio; las pruebas de paridad toman las
  expectativas de la implementación original.

## 3. FEFO es obligatorio
- **Implica**: el stock nunca sale en orden de inserción. Siempre sale primero el vencimiento más
  próximo.
- **Se verifica**: `tests/domain/test_fefo.py` y una prueba de integración sobre el índice de lotes.

## 4. El dinero es entero
- **Implica**: nada de flotantes en montos. Centavos en todo el camino; el formato se aplica en el
  borde (plantilla o API).
- **Se verifica**: revisión de tipos en los campos de dinero y pruebas con casos tipo `0.1 + 0.2`.

## 5. Todo lo que cambia stock o precio es auditable
- **Implica**: movimientos append-only con actor, fecha, valor anterior y valor nuevo.
- **Se verifica**: aserciones sobre la tabla de auditoría en las pruebas de venta y compra.

## 6. Seguridad por defecto
- **Implica**: hash `pbkdf2:sha256`, sesión firmada, CSRF en todo formulario, RBAC validado en la
  capa de aplicación (no solo ocultando botones) y ningún secreto en git.
- **Se verifica**: lista de `docs/quality/security.md` y pruebas de rutas 401/403.

## 7. Serverless salvo que haya una razón
- **Implica**: no hay servidores que parchear. DynamoDB para OLTP, S3 para el lake, Glue para batch.
- **Se verifica**: cada excepción queda en `docs/adr/` con costo y motivo operativo.

## 8. El batch es asíncrono y observable
- **Implica**: el pipeline nocturno nunca bloquea una petición; informa estado y deja un artefacto
  Parquet por corrida.
- **Se verifica**: historial de ejecuciones de Step Functions y la partición `dt=` de la fecha.

## 9. Documentación y comentarios en español
- **Implica**: specs, docs, README, AGENTS y comentarios de código en español; identificadores en
  inglés. Es un requisito del evento.
- **Se verifica**: revisión en el PR y la regla declarada en `AGENTS.md`.

## 10. La interfaz es de Florencia
- **Implica**: ninguna persona ni agente sobrescribe, revierte o reemplaza las plantillas, el CSS ni
  el JavaScript de interacción que ella diseñó. Las pantallas nuevas se subordinan a su sistema de
  diseño; si un requerimiento no encaja, se adapta el backend. La única excepción es ajustar la
  integración, coordinada con ella.
- **Se verifica**: revisión de cambios en `app/templates/`, `app/static/styles/` y el JS de UI;
  `docs/ui-design.md` como referencia. Productos y Depósito son la misma pantalla (`/productos`).
