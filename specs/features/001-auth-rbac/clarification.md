# Clarificación — Spec 001

## Ambigüedades
1. **Modelo de usuario.** `legacy/` usa email en `PERSONA` y una tabla `USUARIO` separada con
   `USUARIO`/`CONTRASENA`. Decisión: un solo ítem por usuario en DynamoDB con `username`,
   `password_hash`, `role`, `person_name`, `phone`, `status`.
2. **Dónde se valida el rol.** El original lo comprueba dentro del cuerpo de la ruta. Decisión: un
   decorador `@require_role("JEFE")` en la capa de aplicación, aplicado a toda ruta protegida, para
   poder probarse sin renderizar plantillas.
3. **Duración de sesión.** El original no tiene caducidad. Decisión: 8 horas absolutas desde el
   ingreso, sin renovación por actividad; pasado ese plazo se pide autenticarse de nuevo.

## Contradicciones
- Ninguna encontrada entre `legacy/` y esta spec.

## Casos límite no cubiertos
- Dos empleados con el mismo nombre y distinto usuario: permitido.
- Usuario eliminado mientras tiene sesión abierta: la siguiente petición falla con 401.

## Conflictos con la constitución
- Ninguno. La auditoría cumple el principio 5 y el hash cumple el principio 6.

## Decisiones tomadas
- `username` en lugar de email → login más simple en un dispositivo compartido → fuente: usuario.
- Rol en un atributo de DynamoDB y duplicado en la sesión → evita una lectura por petición → fuente: auto.
- Tabla de auditoría separada de la principal → append-only y sin partición caliente con ventas →
  fuente: auto.
- CSRF con Flask-WTF en todo formulario → encaja con las plantillas originales → fuente: auto.

## Preguntas bloqueantes
- Límite de intentos fallidos: implementar un contador con TTL (5 intentos / 15 minutos) salvo que
  el usuario diga otra cosa. No bloquea: el valor por defecto es seguro.

## Veredicto
READY
