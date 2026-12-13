"""Repositorio de usuarios sobre DynamoDB.

Forma del ítem (ver `docs/data-model.md`):

    pk = USER#<username>        sk = PROFILE
    entity = USER, user_id, password_hash, role, person_name, phone, status
    gsi4pk = ROLE#<rol>         gsi4sk = USER#<username>

El `gsi4` permite listar el personal por rol sin escanear la tabla.
"""

from __future__ import annotations

from app.domain.user import Role, User, normalise_role
from app.infrastructure.dynamodb import ROLE_INDEX, user_key


class DynamoUserRepository:
    """Implementación del puerto `UserRepository` sobre la tabla única."""

    def __init__(self, table) -> None:
        self._table = table

    def get_by_username(self, username: str) -> User | None:
        """Devuelve el usuario o `None` si no existe."""
        response = self._table.get_item(Key=user_key(username))
        item = response.get("Item")
        return _to_user(item) if item else None

    def put(self, user: User) -> None:
        """Crea o reemplaza el ítem del usuario."""
        self._table.put_item(
            Item={
                **user_key(user.username),
                "entity": "USER",
                "user_id": user.user_id,
                "username": user.username,
                "password_hash": user.password_hash,
                "role": user.role.value,
                "person_name": user.person_name,
                "phone": user.phone,
                "status": user.status,
                "session_version": user.session_version,
                "gsi4pk": f"ROLE#{user.role.value}",
                "gsi4sk": f"USER#{user.username}",
            }
        )

    def list_by_role(self, role: Role) -> list[User]:
        """Lista usuarios del rol indicado usando el índice `role-index`."""
        response = self._table.query(
            IndexName=ROLE_INDEX,
            KeyConditionExpression="gsi4pk = :pk",
            ExpressionAttributeValues={":pk": f"ROLE#{role.value}"},
        )
        return [_to_user(item) for item in response.get("Items", [])]


def _to_user(item: dict) -> User:
    """Traduce un ítem de DynamoDB a la entidad de dominio."""
    return User(
        user_id=item["user_id"],
        username=item["username"],
        password_hash=item["password_hash"],
        role=normalise_role(item["role"]),
        person_name=item.get("person_name", ""),
        phone=item.get("phone", ""),
        status=item.get("status", "ACTIVO"),
        session_version=int(item.get("session_version", 1)),
    )
