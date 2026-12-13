"""Puertos de persistencia que implementa la infraestructura.

La capa de aplicación depende de estos protocolos, no de DynamoDB. En las pruebas se
usan dobles en memoria; en producción, `app/infrastructure/repositories/`.

Esto es lo que permite probar las reglas de autenticación sin AWS y sin `moto`.
"""

from __future__ import annotations

from typing import Protocol

from app.domain.audit import AuditRecord
from app.domain.user import Role, User


class UserRepository(Protocol):
    """Acceso a usuarios."""

    def get_by_username(self, username: str) -> User | None:
        """Devuelve el usuario o `None` si no existe."""

    def put(self, user: User) -> None:
        """Crea o reemplaza un usuario."""

    def list_by_role(self, role: Role) -> list[User]:
        """Lista usuarios activos de un rol."""


class AuditRepository(Protocol):
    """Acceso al registro de auditoría (solo escritura)."""

    def append(self, record: AuditRecord) -> None:
        """Agrega un registro. No existe actualización ni borrado, a propósito."""
