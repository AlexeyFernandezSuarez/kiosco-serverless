"""Acceso a DynamoDB: cliente y convenciones de claves.

Este módulo es el único que conoce cómo se llama la tabla y cómo se construye un
recurso de boto3. Las claves concretas (`USER#`, `LOT#`, …) las arman los
repositorios, no la aplicación.
"""

from __future__ import annotations

import boto3
from boto3.dynamodb.conditions import Key
from botocore.exceptions import ClientError

# Nombres de índice declarados en infra/stacks/data_stack.py.
BARCODE_INDEX = "barcode-index"
EXPIRY_INDEX = "expiry-index"
STATUS_INDEX = "status-index"
ROLE_INDEX = "role-index"


def build_table(table_name: str, region: str):
    """Devuelve el recurso `Table` de DynamoDB.

    Args:
        table_name: nombre de la tabla (por defecto `kiosco`).
        region: región de AWS.

    Returns:
        Table: recurso listo para operar.
    """
    resource = boto3.resource("dynamodb", region_name=region)
    return resource.Table(table_name)


def user_key(username: str) -> dict[str, str]:
    """Clave de un usuario en la tabla única."""
    return {"pk": f"USER#{username}", "sk": "PROFILE"}


__all__ = [
    "BARCODE_INDEX",
    "EXPIRY_INDEX",
    "STATUS_INDEX",
    "ROLE_INDEX",
    "Key",
    "ClientError",
    "build_table",
    "user_key",
]
