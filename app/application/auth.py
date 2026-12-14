"""Casos de uso de autenticación, alta de personal y auditoría.

Reglas que se respetan acá (spec 001):

- El login falla con el mismo mensaje exista o no el usuario, y siempre ejecuta una
  verificación de hash para no filtrar información por tiempo de respuesta.
- Un usuario inactivo no entra, aunque la contraseña sea correcta.
- Toda acción sensible deja un registro de auditoría antes de responder.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from functools import lru_cache
from uuid import uuid4

from app.application.ports import AuditRepository, UserRepository
from app.domain.audit import AuditAction, AuditRecord
from app.domain.errors import AuthError, ConflictError, ForbiddenError, ValidationError
from app.domain.user import (
    STATUS_ACTIVE,
    Role,
    User,
    hash_password,
    normalise_role,
    verify_password,
)


@dataclass(frozen=True)
class SessionUser:
    """Datos mínimos que se guardan en la sesión firmada.

    No se guarda el hash ni la contraseña: la cookie viaja al navegador y solo debe
    llevar lo imprescindible para autorizar.
    """

    user_id: str
    username: str
    role: Role
    person_name: str
    session_version: int

    @classmethod
    def from_user(cls, user: User) -> SessionUser:
        return cls(
            user_id=user.user_id,
            username=user.username,
            role=user.role,
            person_name=user.person_name,
            session_version=user.session_version,
        )


def new_id(prefix: str) -> str:
    """Genera un identificador corto y único con prefijo legible."""
    return f"{prefix}_{uuid4().hex[:12]}"


@lru_cache(maxsize=1)
def _dummy_hash() -> str:
    """Hash señuelo para gastar el mismo tiempo cuando el usuario no existe.

    Se calcula una sola vez (cuesta ~100 ms) y se cachea: no queremos pagar ese
    costo en cada login fallido.
    """
    return hash_password("dummy-password-1234")


def authenticate(
    users: UserRepository,
    audit: AuditRepository,
    *,
    username: str,
    password: str,
    now: datetime,
    source_ip: str = "",
) -> User:
    """Autentica un usuario.

    Args:
        users: repositorio de usuarios.
        audit: repositorio de auditoría.
        username: nombre de usuario recibido.
        password: contraseña en claro recibida.
        now: momento del intento.
        source_ip: IP de origen.

    Returns:
        User: usuario autenticado.

    Raises:
        AuthError: si las credenciales son inválidas o el usuario está inactivo.
    """
    normalised_username = (username or "").strip().lower()
    user = users.get_by_username(normalised_username) if normalised_username else None

    # Se verifica siempre: si el usuario no existe, contra el hash señuelo.
    if user is None:
        verify_password(password, _dummy_hash())
        audit.append(
            AuditRecord("anon", AuditAction.LOGIN_FAILED, normalised_username, now, source_ip)
        )
        raise AuthError("Usuario o contraseña incorrectos.")

    if not verify_password(password, user.password_hash):
        audit.append(
            AuditRecord(user.user_id, AuditAction.LOGIN_FAILED, user.username, now, source_ip)
        )
        raise AuthError("Usuario o contraseña incorrectos.")

    if not user.is_active:
        # Mismo error que credenciales inválidas: no se confirma que el usuario exista.
        audit.append(
            AuditRecord(
                user.user_id, AuditAction.LOGIN_FAILED, f"{user.username}:inactivo", now, source_ip
            )
        )
        raise AuthError("Usuario o contraseña incorrectos.")

    audit.append(AuditRecord(user.user_id, AuditAction.LOGIN, user.username, now, source_ip))
    return user


def register_employee(
    users: UserRepository,
    audit: AuditRepository,
    *,
    actor: User,
    username: str,
    password: str,
    person_name: str,
    role: str | Role = Role.EMPLEADO,
    phone: str = "",
    now: datetime,
    source_ip: str = "",
) -> User:
    """Da de alta un usuario del kiosco.

    Args:
        users: repositorio de usuarios.
        audit: repositorio de auditoría.
        actor: usuario que ejecuta el alta (debe ser `JEFE`).
        username: nombre de usuario nuevo.
        password: contraseña en claro (se hashea antes de guardar).
        person_name: nombre de la persona.
        role: rol asignado; por defecto `EMPLEADO`.
        phone: teléfono de contacto, opcional.
        now: momento del alta.
        source_ip: IP de origen.

    Returns:
        User: usuario creado.

    Raises:
        ForbiddenError: si el actor no es dueño.
        ConflictError: si el usuario ya existe.
        ValidationError: si falta un dato o la contraseña no cumple la política.
    """
    if actor.role is not Role.JEFE:
        raise ForbiddenError("Solo el dueño puede dar de alta personal.")

    normalised_username = (username or "").strip().lower()
    if not normalised_username:
        raise ValidationError("El nombre de usuario es obligatorio.", field="username")
    if not (person_name or "").strip():
        raise ValidationError("El nombre de la persona es obligatorio.", field="person_name")
    if users.get_by_username(normalised_username) is not None:
        raise ConflictError("Ese nombre de usuario ya existe.", field="username")

    user = User(
        user_id=new_id("usr"),
        username=normalised_username,
        password_hash=hash_password(password),
        role=normalise_role(role.value if isinstance(role, Role) else role),
        person_name=person_name.strip(),
        phone=(phone or "").strip(),
        status=STATUS_ACTIVE,
    )
    users.put(user)
    audit.append(
        AuditRecord(actor.user_id, AuditAction.USER_CREATED, user.username, now, source_ip)
    )
    return user


def logout(
    audit: AuditRepository, *, user: SessionUser, now: datetime, source_ip: str = ""
) -> None:
    """Registra el cierre de sesión.

    La sesión la limpia la capa de interfaz; acá solo se deja el rastro.
    """
    audit.append(AuditRecord(user.user_id, AuditAction.LOGOUT, user.username, now, source_ip))


def require_role(user: SessionUser, *roles: Role) -> None:
    """Exige que el usuario tenga uno de los roles indicados.

    Raises:
        ForbiddenError: si no lo tiene.
    """
    if user.role not in roles:
        raise ForbiddenError("No tenés permiso para esta acción.")
