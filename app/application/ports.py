"""Puertos de persistencia que implementa la infraestructura.

La capa de aplicación depende de estos protocolos, no de DynamoDB. En las pruebas se
usan dobles en memoria; en producción, `app/infrastructure/repositories/`.

Esto es lo que permite probar las reglas de autenticación sin AWS y sin `moto`.
"""

from __future__ import annotations

from typing import Protocol

from app.domain.audit import AuditRecord
from app.domain.catalog import Lot, Product, Supplier
from app.domain.sales import Sale, SaleLine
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


class ProductRepository(Protocol):
    """Acceso al catálogo de productos."""

    def get(self, product_id: str) -> Product | None:
        """Devuelve el producto o `None`."""

    def get_by_barcode(self, barcode: str) -> Product | None:
        """Busca por código de barras (índice `barcode-index`)."""

    def put(self, product: Product, previous_price_cents: int | None = None) -> None:
        """Crea o reemplaza el producto y, si cambió el precio, agrega historial."""

    def list_all(self) -> list[Product]:
        """Lista todos los productos del kiosco."""


class SupplierRepository(Protocol):
    """Acceso a proveedores."""

    def get(self, supplier_id: str) -> Supplier | None:
        """Devuelve el proveedor o `None`."""

    def put(self, supplier: Supplier) -> None:
        """Crea o reemplaza el proveedor."""

    def list_all(self) -> list[Supplier]:
        """Lista proveedores activos; get conserva acceso a los dados de baja."""


class LotRepository(Protocol):
    """Acceso a lotes (la base de FEFO y del costo real)."""

    def add(self, lot: Lot) -> None:
        """Registra un lote nuevo."""

    def list_by_product(self, product_id: str) -> list[Lot]:
        """Devuelve los lotes de un producto, ordenados por vencimiento."""


class SaleRepository(Protocol):
    """Registro de ventas con descuento atómico de stock."""

    def list_by_date(self, business_date) -> list[dict]:
        """Devuelve las ventas (cabeceras) de una fecha comercial."""

    def register(self, sale: Sale, line: SaleLine, lot: Lot) -> None:
        """Registra la venta y descuenta una unidad del lote.

        Debe hacerlo en una transacción: si el lote se quedó sin stock, no se
        registra ni la venta ni la línea.

        Raises:
            ConflictError: si la condición `quantity > 0` ya no se cumple.
        """


class AlertRepository(Protocol):
    """Acceso a alertas de vencimiento."""

    def get(self, alert_id: str) -> dict | None:
        """Devuelve la alerta o `None`."""

    def put(self, alert: dict) -> None:
        """Crea la alerta si no existe (clave determinista por lote)."""

    def list_open(self) -> list[dict]:
        """Lista las alertas en estado OPEN."""

    def resolve(self, alert_id: str) -> None:
        """Marca la alerta como RESOLVED."""


class OfferRepository(Protocol):
    """Acceso a ofertas (combos)."""

    def put(self, offer: dict) -> None:
        """Guarda la oferta."""

    def list_all(self) -> list[dict]:
        """Lista las ofertas guardadas."""
