"""Empaqueta el paquete `pipelines/` para AWS Glue.

Glue recibe un `--script` único y el resto de los módulos como `--extra-py-files`
(un zip). Este script arma ese zip con la estructura de paquete correcta, para que
`from pipelines.job import run` funcione dentro de Glue.

Uso:
    python scripts/build_pipelines.py

Salida:
    build/pipelines.zip  (ignorado por git)
"""

from __future__ import annotations

import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "pipelines"
OUTPUT = ROOT / "build" / "pipelines.zip"

# Todo el paquete: si mañana se agrega un módulo, entra solo (el hardcode ya
# dejó afuera normalize.py y el job falló en Glue con ModuleNotFoundError).
INCLUDE = sorted(path.name for path in (ROOT / "pipelines").glob("*.py"))


def main() -> int:
    """Construye el zip y devuelve el código de salida."""
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    if OUTPUT.exists():
        OUTPUT.unlink()

    with zipfile.ZipFile(OUTPUT, "w", zipfile.ZIP_DEFLATED) as archive:
        for name in INCLUDE:
            path = SOURCE / name
            if not path.exists():
                raise FileNotFoundError(f"Falta {path}")
            archive.write(path, f"pipelines/{name}")

    size_kb = OUTPUT.stat().st_size / 1024
    print(f"Listo: {OUTPUT} ({size_kb:.1f} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
