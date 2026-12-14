"""Script de entrada que ejecuta Glue.

Es un archivo aparte a propósito: Glue recibe un único `--script`, y el resto del
paquete (`job.py`, `transformations.py`) viaja como `--extra-py-files` en un zip.

No se usa `raise SystemExit(...)`: Glue interpreta esa excepción como una corrida
fallida aunque el trabajo haya terminado bien.
"""

from pipelines.glue_job import main

main()
