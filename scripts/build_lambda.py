"""Empaqueta la aplicación Flask para AWS Lambda.

Por qué existe: el entorno de desarrollo es Windows y Lambda corre Linux. Instalar
las dependencias con `pip install` normal traería ruedas de Windows (por ejemplo
`markupsafe` compilado) y la función fallaría al importar. Este script descarga
ruedas `manylinux2014_x86_64` explícitamente.

Uso:
    python scripts/build_lambda.py

Salida:
    lambda.zip  (raíz del repositorio, ignorado por git)
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / "build" / "lambda"
ZIP = ROOT / "lambda.zip"

# Debe coincidir con la arquitectura y la versión de Python del stack del API.
PLATFORM = "manylinux2014_x86_64"
PYTHON_VERSION = "3.12"


def main() -> int:
    """Construye el zip y devuelve el código de salida."""
    if BUILD.exists():
        shutil.rmtree(BUILD)
    BUILD.mkdir(parents=True)

    print(f"Instalando dependencias para {PLATFORM} / Python {PYTHON_VERSION}…")
    subprocess.run(
        [
            sys.executable,
            "-m",
            "pip",
            "install",
            "--quiet",
            "--upgrade",
            "--target",
            str(BUILD),
            "--platform",
            PLATFORM,
            "--implementation",
            "cp",
            "--python-version",
            PYTHON_VERSION,
            "--only-binary=:all:",
            "-r",
            str(ROOT / "requirements-lambda.txt"),
        ],
        check=True,
    )

    print("Copiando el paquete app/…")
    shutil.copytree(ROOT / "app", BUILD / "app", ignore=shutil.ignore_patterns("__pycache__"))

    print(f"Comprimiendo en {ZIP.name}…")
    if ZIP.exists():
        ZIP.unlink()
    with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in BUILD.rglob("*"):
            if path.is_file():
                archive.write(path, path.relative_to(BUILD))

    size_mb = ZIP.stat().st_size / (1024 * 1024)
    print(f"Listo: {ZIP} ({size_mb:.1f} MB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
