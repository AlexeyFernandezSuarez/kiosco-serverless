"""Registro de auditoría: modelo y valores.

Un registro de auditoría es un hecho ocurrido, no un estado: se escribe una vez y no
se modifica ni se borra. Por eso es un `dataclass` congelado y el repositorio solo
expone `append`.

Referencia: `specs/features/001-auth-rbac/spec.md` (FR-6).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


class AuditAction:
    """Acciones auditables. Son constantes, no un enum, para poder crecer sin migrar."""

    LOGIN = "LOGIN"
    LOGIN_FAILED = "LOGIN_FAILED"
    LOGOUT = "LOGOUT"
    USER_CREATED = "USER_CREATED"
    PRICE_CHANGED = "PRICE_CHANGED"
    PRODUCT_CREATED = "PRODUCT_CREATED"
    SUPPLIER_CREATED = "SUPPLIER_CREATED"
    SUPPLIER_DEACTIVATED = "SUPPLIER_DEACTIVATED"
    LOT_RECEIVED = "LOT_RECEIVED"
    SALE_COMPLETED = "SALE_COMPLETED"
    OFFER_CREATED = "OFFER_CREATED"
    ALERT_RESOLVED = "ALERT_RESOLVED"


@dataclass(frozen=True)
class AuditRecord:
    """Hecho auditable.

    Attributes:
        actor: identificador del usuario que actuó (`anon` si no estaba autenticado).
        action: una de las constantes de `AuditAction`.
        target: sobre qué actuó (usuario, producto, sesión).
        at: momento del hecho (inyectado, no leído del reloj dentro del dominio).
        source_ip: IP de origen, para poder rastrear un acceso indebido.
    """

    actor: str
    action: str
    target: str
    at: datetime
    source_ip: str = ""
