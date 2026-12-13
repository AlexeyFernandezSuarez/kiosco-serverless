# Preguntas abiertas

| ID | Pregunta | Impacto | ¿Bloquea? | Dueño | Estado |
|---|---|---|---|---|---|
| Q-1 | ¿Límite de intentos de login por usuario+IP (5/15 min)? | Seguridad y usabilidad en mostrador | no | usuario | abierta |
| Q-2 | ¿Ventana de alertas de vencimiento (7 días por defecto)? | Regla de negocio de feature 004 | no | usuario | abierta |
| Q-3 | ¿El histórico de ventas se muestra en la UI o solo en Athena? | Alcance de 005 y esfuerzo de UI | no | usuario | abierta |
| Q-4 | ¿Se permite vender más de una unidad por escaneo? | Alcance de 003 | no (MVP: una) | usuario | abierta |
| Q-5 | ¿Se migran los datos reales de DB2 o se arranca con catálogo vacío? | Esfuerzo de migración y demo | no | usuario | abierta |
| Q-6 | ¿Cognito en una segunda fase? | Deuda técnica de auth | no | usuario | abierta |

## Cómo se resuelven
- Cada respuesta se registra en `docs/discovery/answers.md` con fuente y fecha.
- Si una respuesta cambia una spec, se actualiza la spec antes que el código (regla de oro del SDD).
- Las preguntas que no bloquean se resuelven con el valor por defecto documentado en la spec.
