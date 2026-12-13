# `legacy/` — aplicación original (referencia)

Este directorio conserva la aplicación original de la tesis: Flask + DB2 + COBOL sobre IBM
LinuxONE. **No se modifica y no se ejecuta en producción**: existe para comparar comportamiento
(pruebas de paridad) y para contar la historia de la migración.

## Qué se conserva
- `app.py`, `templates/`, `static/javascript/`, `static/styles/`: comportamiento y pantallas.
- `cobol/`: el batch original (`batchcosto.cob`, `calc_costos.cob`) y sus ficheros de ejemplo.
- `data/`, `run_batch.py`, `export_db2_ventas.py`: el intercambio de ficheros planos.
- `README.md`, `thesis_document/`: contexto académico.

## Qué se excluyó (y por qué)
Los GIF y PNG de demostración de más de 2 MB (`oferta1.gif` de 69 MB, `alerta1.gif`, `register.gif`,
etc.) **no** se copiaron: pesaban más de 100 MB y no aportan comportamiento, solo material de demo.
Están disponibles en el repositorio original:

- https://github.com/florenciasombra/kiosco-management-system-mainframe

## Regla
- Ningún archivo de este directorio se edita, formatea ni lintea (ver `pyproject.toml`: `exclude`).
- Las pruebas de paridad leen datos de `legacy/data/` y `legacy/cobol/*.dat`.
