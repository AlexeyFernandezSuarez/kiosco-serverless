"""Reglas de usuario: roles, política de contraseñas y caducidad de sesión.

Este módulo es puro: no toca la base de datos, no importa AWS y no lee el reloj.
Todo lo que depende del tiempo entra como parámetro (`now`), porque una prueba que
depende de la hora real es una prueba que falla a las 23:59.

Referencia: `specs/features/001-auth-rbac/spec.md` (FR-3, FR-7, FR-8).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import Enum

from werkzeug.security import check_password_hash, generate_password_hash

from app.domain.errors import ValidationError

# Iteraciones del PBKDF2. Se fijan explícitamente para que el costo de hashing no
# dependa del valor por defecto de la librería, que cambia entre versiones.
PBKDF2_ITERATIONS = 260_000
SESSION_TTL_HOURS = 8

# Política mínima: 10 caracteres, al menos una letra y un número. No se exige
# símbolo para no empujar al empleado a anotar la contraseña en un papel pegado
# al mostrador, que es el riesgo real en un kiosco.
MIN_PASSWORD_LENGTH = 10

ROLE_LABELS = {"JEFE": "Dueño", "EMPLEADO": "Empleado"}

STATUS_ACTIVE = "ACTIVO"
STATUS_INACTIVE = "INACTIVO"


class Role(str, Enum):
    """Roles del kiosco.

    Hereda de `str` para que el valor viaje tal cual en JSON y en la sesión, sin
    conversiones que se olvidan.
    """

    JEFE = "JEFE"
    EMPLEADO = "EMPLEADO"

    @property
    def label(self) -> str:
        """Nombre legible del rol para la interfaz."""
        return ROLE_LABELS[self.value]


@dataclass(frozen=True)
class User:
    """Usuario del kiosco.

    Es inmutable: para cambiar un rol o una contraseña se crea otro usuario y se
    persiste. Eso evita que una referencia compartida mute por accidente.
    """

    user_id: str
    username: str
    password_hash: str
    role: Role
    person_name: str
    phone: str = ""
    status: str = STATUS_ACTIVE
    session_version: int = 1

    @property
    def is_active(self) -> bool:
        """Indica si el usuario puede iniciar sesión."""
        return self.status == STATUS_ACTIVE


def normalise_role(raw: str) -> Role:
    """Convierte un texto en `Role`, tolerando mayúsculas y espacios.

    Args:
        raw: rol tal como viene de la base o de un formulario (`"jefe"`, `" JEFE "`).

    Returns:
        Role: rol normalizado.

    Raises:
        ValidationError: si el rol no existe. No se devuelve un rol por defecto:
            un rol desconocido es un dato corrupto, no un empleado.
    """
    candidate = (raw or "").strip().upper()
    try:
        return Role(candidate)
    except ValueError as exc:
        raise ValidationError(f"Rol desconocido: {raw!r}", field="role") from exc


def validate_password_policy(plain: str) -> None:
    """Verifica que una contraseña cumpla la política mínima.

    Args:
        plain: contraseña en claro.

    Raises:
        ValidationError: si es corta o no mezcla letras y números.
    """
    if len(plain or "") < MIN_PASSWORD_LENGTH:
        raise ValidationError(
            f"La contraseña debe tener al menos {MIN_PASSWORD_LENGTH} caracteres.", field="password"
        )
    if not re.search(r"[A-Za-z]", plain) or not re.search(r"\d", plain):
        raise ValidationError("La contraseña debe combinar letras y números.", field="password")


def hash_password(plain: str) -> str:
    """Hashea una contraseña con `pbkdf2:sha256` y sal por usuario.

    Args:
        plain: contraseña en claro.

    Returns:
        str: hash con formato `pbkdf2:sha256:<iteraciones>$<sal>$<hash>`.

    Raises:
        ValidationError: si la contraseña no cumple la política mínima.
    """
    validate_password_policy(plain)
    return generate_password_hash(plain, method=f"pbkdf2:sha256:{PBKDF2_ITERATIONS}")


def verify_password(plain: str, hashed: str) -> bool:
    """Verifica una contraseña contra su hash, en tiempo constante.

    Args:
        plain: contraseña recibida.
        hashed: hash almacenado.

    Returns:
        bool: `True` si coincide. Nunca lanza por un hash corrupto: devuelve `False`.
    """
    if not hashed:
        return False
    try:
        return check_password_hash(hashed, plain)
    except (ValueError, TypeError):
        return False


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
    return now - created_at >= timedelta(hours=ttl_hours)
