# Capa de dominio

Reglas puras del negocio, sin dependencias de AWS ni de Flask:

- `user.py`: roles, normalización, política y hash de contraseñas, caducidad de sesión.
- `fefo.py` (TODO): elegir el lote con vencimiento más próximo.
- `costs.py` (TODO): costo promedio ponderado y márgenes.
- `money.py` (TODO): aritmética en centavos, sin flotantes.
- `errors.py` (TODO): errores de dominio que la interfaz traduce a HTTP.

Regla: si una función necesita `boto3`, `flask` o `datetime.now()`, no pertenece acá.
`now` siempre entra como parámetro para que las pruebas sean deterministas.
