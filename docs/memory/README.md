# Memoria — protocolo

## Qué guarda cada cosa
- `MEMORY.md` (raíz) es memoria caliente: estado, decisiones y próximos pasos. Máximo ~60 líneas.
- `docs/memory/sessions/YYYY-MM-DD.md` guarda el detalle de cada sesión.

## Al empezar una sesión
1. Leer `AGENTS.md`.
2. Leer `MEMORY.md`.
3. Leer la spec activa (`specs/features/NNN-*/spec.md`).
4. Revisar `docs/discovery/open-questions.md` si hay decisiones pendientes.

## Al terminar
1. Actualizar estado y próximos pasos en `MEMORY.md`.
2. Escribir la sesión en `docs/memory/sessions/`.
3. Si una decisión es permanente, moverla a `AGENTS.md` o a la constitución.

## Reglas
- Nunca guardar secretos ni datos personales.
- Un error que costó tiempo se anota en "Aprendizajes y errores a evitar".
- Si `MEMORY.md` supera 60 líneas, archivar detalle en la sesión y resumir.
