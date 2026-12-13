"""Casos de uso de la venta FEFO.

Dos operaciones: consultar qué se va a vender (sin tocar stock) y confirmar la venta.
La confirmación delega el descuento atómico al repositorio: si el lote se quedó sin
stock entre la consulta y la confirmación, la transacción falla y se responde 409.

Referencia: `specs/features/003-venta-fefo/spec.md`.
"""

from __future__ import annotations

from datetime import date, datetime

from app.application.ports import AuditRepository, LotRepository, ProductRepository, SaleRepository
from app.domain.audit import AuditAction, AuditRecord
from app.domain.catalog import Lot, Product
from app.domain.errors import ConflictError, NotFoundError
from app.domain.sales import build_sale, choose_lot
from app.domain.user import User


def lookup(
    products: ProductRepository,
    lots: LotRepository,
    *,
    barcode: str,
    today: date,
) -> dict[str, object]:
    """Consulta un producto por código y anticipa qué lote va a salir.

    Args:
        products: repositorio de productos.
        lots: repositorio de lotes.
        barcode: código escaneado.
        today: fecha comercial.

    Returns:
        dict: producto, stock total, lote elegido y lotes vencidos salteados.

    Raises:
        NotFoundError: si no hay producto con ese código.
    """
    product = products.get_by_barcode((barcode or "").strip())
    if product is None:
        raise NotFoundError("No hay un producto con ese código de barras.")

    product_lots = lots.list_by_product(product.product_id)
    stock = sum(lot.quantity for lot in product_lots if lot.quantity > 0)

    # Si quedan lotes vencidos con stock, FEFO los saltea y hay que avisarlo.
    expired_with_stock = [
        lot for lot in product_lots if lot.expiry_date < today and lot.quantity > 0
    ]
    selection = choose_lot(product_lots, today)

    return {
        "product": product,
        "stock": stock,
        "lot": selection.lot,
        "expired_lots": sorted(expired_with_stock, key=lambda lot: lot.expiry_date),
    }


def sell(
    products: ProductRepository,
    lots: LotRepository,
    sales: SaleRepository,
    audit: AuditRepository,
    *,
    actor: User,
    barcode: str,
    now: datetime,
    today: date,
    source_ip: str = "",
) -> dict[str, object]:
    """Confirma la venta de una unidad del lote FEFO.

    Args:
        products: repositorio de productos.
        lots: repositorio de lotes.
        sales: repositorio de ventas (hace el descuento atómico).
        audit: repositorio de auditoría.
        actor: usuario que vende.
        barcode: código escaneado.
        now: momento de la venta.
        today: fecha comercial.
        source_ip: IP de origen.

    Returns:
        dict: venta, lote consumido y lotes vencidos salteados.

    Raises:
        NotFoundError: si el producto no existe.
        ConflictError: si no hay stock o si otra venta se adelantó (FR-2, FR-4).
    """
    data = lookup(products, lots, barcode=barcode, today=today)
    product: Product = data["product"]  # type: ignore[assignment]
    lot: Lot | None = data["lot"]  # type: ignore[assignment]

    if lot is None:
        raise ConflictError("No hay stock disponible para vender.")

    from app.application.auth import new_id

    sale, line = build_sale(
        sale_id=new_id("sale"), product=product, lot=lot, user_id=actor.user_id, now=now
    )

    # El repositorio descuenta con condición `quantity > 0`: si otra caja se adelantó,
    # levanta ConflictError y no se registra nada.
    sales.register(sale, line, lot)

    audit.append(
        AuditRecord(actor.user_id, AuditAction.SALE_COMPLETED, sale.sale_id, now, source_ip)
    )

    return {"sale": sale, "lot": lot, "expired_lots": data["expired_lots"]}
