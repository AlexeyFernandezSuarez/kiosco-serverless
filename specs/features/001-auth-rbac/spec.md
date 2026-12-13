# Spec 001 — Autenticación, roles y auditoría

Estado: approved
Prioridad: alta
Depende de: —

## Contexto y objetivo
En el kiosco hay dos tipos de persona: el dueño, que administra precios, proveedores y empleados, y
el empleado, que vende y recibe mercadería. La aplicación original ya tiene esa separación
(`PERSONA`/`USUARIO`, roles `JEFE`/`EMPLEADO`, `pbkdf2:sha256`). Esta feature la reproduce sobre
DynamoDB y agrega rastro de auditoría, porque en un kiosco cualquiera puede cambiar un precio y
nadie se entera.

## Usuarios / actores
- Visitante (sin autenticar)
- Empleado (`EMPLEADO`)
- Dueño (`JEFE`)

## Historias de usuario
- US-1. Como dueño, quiero dar de alta empleados con contraseña para que puedan vender sin ver mis
  márgenes.
- US-2. Como empleado, quiero iniciar sesión y caer directo en mi pantalla de ventas para empezar a
  vender en un paso.
- US-3. Como dueño, quiero un registro de quién entró y quién cambió precios para resolver
  discusiones.
- US-4. Como cualquier usuario, quiero que mi sesión caduque para que un celular olvidado no se use.

## Definiciones
- **Credencial**: usuario más contraseña. En la app original el usuario era el email; acá es un
  nombre corto, único por kiosco.
- **Rol**: `JEFE` o `EMPLEADO`. En mayúsculas en el almacenamiento, igual que en `legacy/`.
- **Registro de auditoría**: ítem append-only con actor, acción, objetivo, fecha y IP de origen.

## Requisitos funcionales (EARS)
- FR-1: CUANDO un visitante envía credenciales válidas, EL SISTEMA DEBE crear una sesión firmada y
  redirigir a la pantalla principal de su rol.
- FR-2: SI las credenciales son inválidas, ENTONCES EL SISTEMA DEBE responder 401 con un mensaje
  genérico que no revele si el usuario existe.
- FR-3: CUANDO se almacena una contraseña, EL SISTEMA DEBE hashearla con `pbkdf2:sha256` y sal por
  usuario, y NUNCA DEBE persistir ni registrar la contraseña en claro.
- FR-4: MIENTRAS la sesión tenga rol `EMPLEADO`, EL SISTEMA DEBE denegar `/dashboard/jefe`,
  `/proveedores`, `/registrar_empleados` y `/precios` con 403.
- FR-5: CUANDO llega una petición que cambia estado sin token CSRF válido, EL SISTEMA DEBE rechazarla
  con 400 y NO DEBE aplicar el cambio.
- FR-6: CUANDO un usuario inicia sesión, la cierra o cambia un precio, EL SISTEMA DEBE agregar un
  registro de auditoría con actor, acción, objetivo, fecha e IP de origen.
- FR-7: MIENTRAS una sesión tenga más de 8 horas, EL SISTEMA DEBE exigir autenticación de nuevo
  antes de servir una ruta protegida.
- FR-8: SI un usuario está deshabilitado (`ESTADO = INACTIVO`), ENTONCES EL SISTEMA DEBE denegar el
  ingreso incluso con credenciales correctas.

## Requisitos no funcionales
- Respuesta de login por debajo de 800 ms p95 (Lambda + una lectura a DynamoDB).
- Parámetros de hash: al menos 260 000 iteraciones para `pbkdf2:sha256`.
- Cookie de sesión: `HttpOnly`, `SameSite=Lax`, `Secure` en producción.
- Sin secretos en el repositorio; `SECRET_KEY` viene del entorno.
- Los registros de auditoría son inmutables: no existe camino de actualización ni de borrado.

## Casos límite
- Usuario duplicado: rechazar con 409, sin revelar el rol del usuario existente.
- Rol guardado en minúsculas por error: normalizar a mayúsculas al leer.
- Intento de login de un usuario deshabilitado: mismo 401 que credenciales inválidas (sin enumerar).
- Fijación de sesión: rotar el identificador de sesión al iniciar sesión.
- Falta de token CSRF en una petición JSON: 400, igual que en formularios.

## Fuera de alcance
- Recuperación de contraseña por correo.
- Segundo factor para usuarios del kiosco.
- Login federado (Cognito) — queda como alternativa en `docs/adr/0003-auth.md`.
- Permisos por ruta más finos que los dos roles.

## Criterios de terminación
- Todos los FR cubiertos por pruebas automáticas o por una verificación manual registrada en
  `validation.md`.
- Demostración: crear empleado → entrar como empleado → bloqueo en `/precios` → entrar como dueño →
  permitido.
- La tabla de auditoría muestra los dos ingresos y el intento bloqueado.

## Preguntas abiertas
- [NEEDS CLARIFICATION] ¿Se limita la tasa de intentos fallidos por IP? Decisión provisional: sí,
  con un contador con TTL; confirmar antes de implementar.
