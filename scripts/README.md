# `scripts/` — utilidades

## Previsto
- `smoke.py`: prueba de humo contra el entorno desplegado (login, escaneo, venta, stock).
- `seed.py`: carga un kiosco de ejemplo con productos, proveedores y lotes para demos.
- `check_diagrams.py`: verifica que cada `.drawio` de `docs/diagrams/` tenga su `.png`.

## Reglas
- Ningún script escribe secretos ni credenciales.
- Todo script acepta `--dry-run` cuando modifica datos.
- Los scripts se documentan en el README de la carpeta y en `AGENTS.md` si son de uso frecuente.
