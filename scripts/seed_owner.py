"""Crea el primer usuario dueño en DynamoDB.

Un kiosco recién desplegado no tiene usuarios y no hay registro público (a propósito:
el alta de personal la hace el dueño desde la aplicación). Este script rompe el
huevo y la gallina.

Uso:
    python scripts/seed_owner.py --username rosa --name "Rosa" --password "kiosco-2026-demo"

La contraseña se hashea con la misma función que usa la aplicación, así que el login
funciona sin ningún paso extra.
"""

# ruff: noqa: E402, I001 — los imports de `app` van después de sys.path.insert a propósito.

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

# Permite importar el paquete app/ al ejecutar el script desde cualquier carpeta.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.application.auth import new_id
from app.domain.user import Role, User, hash_password
from app.infrastructure.dynamodb import build_table
from app.infrastructure.repositories.users import DynamoUserRepository


def main() -> int:
    """Crea (o actualiza) el usuario dueño."""
    parser = argparse.ArgumentParser(description="Crea el usuario dueño del kiosco.")
    parser.add_argument("--username", required=True, help="Nombre de usuario, en minúsculas.")
    parser.add_argument("--name", required=True, help="Nombre y apellido de la persona.")
    parser.add_argument(
        "--password", required=True, help="Contraseña (mínimo 10, letras y números)."
    )
    parser.add_argument("--phone", default="", help="Teléfono de contacto (opcional).")
    parser.add_argument("--table", default=os.environ.get("TABLE_NAME", "kiosco"))
    parser.add_argument("--region", default=os.environ.get("AWS_REGION", "us-east-1"))
    parser.add_argument("--force", action="store_true", help="Sobrescribe si el usuario ya existe.")
    args = parser.parse_args()

    repository = DynamoUserRepository(build_table(args.table, args.region))
    username = args.username.strip().lower()

    existing = repository.get_by_username(username)
    if existing is not None and not args.force:
        print(f"El usuario {username!r} ya existe. Usá --force para reemplazarlo.")
        return 1

    user = User(
        user_id=existing.user_id if existing else new_id("usr"),
        username=username,
        password_hash=hash_password(args.password),
        role=Role.JEFE,
        person_name=args.name.strip(),
        phone=args.phone.strip(),
    )
    repository.put(user)
    print(f"Usuario dueño listo: {username} ({user.person_name}) en la tabla {args.table}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
