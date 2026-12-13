"""Repositorio de auditoría sobre DynamoDB.

Partición mensual (`AUDIT#YYYY-MM`) para que la tabla no crezca sin control en una
sola partición y para poder archivar por mes. Solo se escribe: si alguien necesita
corregir un registro, se agrega otro que lo explique, nunca se edita el anterior.
"""

from __future__ import annotations

from uuid import uuid4

from app.domain.audit import AuditRecord


class DynamoAuditRepository:
    """Implementación del puerto `AuditRepository` sobre la tabla única."""

    def __init__(self, table) -> None:
        self._table = table

    def append(self, record: AuditRecord) -> None:
        """Agrega un registro de auditoría con clave ordenable por tiempo."""
        month = record.at.strftime("%Y-%m")
        timestamp = record.at.strftime("%Y-%m-%dT%H:%M:%S.%fZ")
        self._table.put_item(
            Item={
                "pk": f"AUDIT#{month}",
                "sk": f"{timestamp}#{uuid4().hex[:8]}",
                "entity": "AUDIT",
                "actor": record.actor,
                "action": record.action,
                "target": record.target,
                "at": timestamp,
                "source_ip": record.source_ip,
            }
        )
