"""Reglas de usuario: roles, política de contraseñas y caducidad de sesión.

Este módulo es puro: no toca la base de datos, no importa AWS y no lee el reloj.
Todo lo que depende del tiempo entra como parámetro (`now`), porque una prueba que
depende de la hora real es una prueba que falla a las 23:59.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from enum import Enum

from werkzeug.security import check_password_hash, generate_password_hash

# Iteraciones del PBKDF2. Se fija explícitamente para que el costo de hashing no
# dependa del valor por defecto de la librería, que cambia entre versiones.
PBKDF2_ITERATIONS = 260_000
SESSION_TTL_HOURS = 8


class Role(str, Enum):
    """Roles del kiosco.

    Se herede de `str` para que el valor viaje tal cual en JSON y en la sesión,
    sin conversiones que se olvidan.
    """

    JEFE = "JEFE"
    EMPLEADO = "EMPLEADO"


def normalise_role(raw: str) -> Role:
    """Convierte un texto en `Role`, tolerando mayúsculas y espacios.

    Args:
        raw: rol tal como viene de la base o de un formulario (`"jefe"`, `" JEFE "`).

    Returns:
        Role: rol normalizado.

    Raises:
        ValueError: si el rol no existe. No se devuelve un rol por defecto: un rol
            desconocido es un dato corrupto, no un empleado.
    """
    # TODO(new-ai-project): implementar (FR-3, FR-8 de 001-auth-rbac).
    raise NotImplementedError("Pendiente: normalise_role (ver spec 001)")


def hash_password(plain: str) -> str:
    """Hashea una contraseña con `pbkdf2:sha256` y sal por usuario.

    Args:
        plain: contraseña en claro.

    Returns:
        str: hash con formato `pbkdf2:sha256:<iteraciones>$<sal>$<hash>`.

    Raises:
        ValueError: si la contraseña no cumple la política mínima.
    """
    # TODO(new-ai-project): implementar con generate_password_hash(..., method=...).
    raise NotImplementedError("Pendiente: hash_password (ver spec 001)")


def verify_password(plain: str, hashed: str) -> bool:
    """Verifica una contraseña contra su hash, en tiempo constante.

    Args:
        plain: contraseña recibida.
        hashed: hash almacenado.

    Returns:
        bool: `True` si coincide.
    """
    # TODO(new-ai-project): implementar con check_password_hash.
    raise NotImplementedError("Pendiente: verify_password (ver spec 001)")


def session_expired(
    created_at: datetime, now: datetime, ttl_hours: int = SESSION_TTL_HOURS
) -> bool:
    """Indica si una sesión superó su vida útil absoluta.

    Args:
        created_at: momento en que se creó la sesión.
        now: momento actual (inyectado, no leído del reloj).
        ttl_hours: horas de vida útil.

    Returns:
        bool: `True` si ya caducó.
    """
    # TODO(new-ai-project): implementar comparando created_at + timedelta(ttl_hours).
    raise NotImplementedError("Pendiente: session_expired (ver spec 001)")


# Referencias usadas por la firma de las funciones; se mantienen explícitas para
# que el día que se implementen no haya imports sorpresa.
_ = (timedelta, generate_password_hash, check_password_hash)
