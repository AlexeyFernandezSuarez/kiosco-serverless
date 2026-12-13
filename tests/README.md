# `tests/` — pruebas

## Organización
```
tests/
  domain/         reglas puras (FEFO, costos, dinero, roles)
  application/    casos de uso con repositorios falsos
  interfaces/     contrato HTTP (401/403/409/422, CSRF)
  infrastructure/ repositorios contra DynamoDB local (moto)
  parity/         comparación contra legacy/
  fixtures/       datos de ejemplo en JSON
```

## Comandos
```bash
pytest                     # todo
pytest tests/domain -q     # solo reglas puras, sin AWS
pytest -k fefo             # por nombre
```

## Reglas
- Una prueba por comportamiento, con nombre en forma de frase.
- Sin reloj real: `now` entra como parámetro.
- Sin `sleep`; la concurrencia se prueba con transacciones condicionales simuladas.
- Cada `FR-n` de las specs tiene al menos una prueba que lo nombra.
