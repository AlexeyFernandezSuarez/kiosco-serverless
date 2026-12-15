"""Casos de uso del catálogo: productos, proveedores, compras y precios.

Reglas que se aplican acá (spec 002):

- Solo el dueño administra catálogo, precios y proveedores.
- Un código de barras identifica un producto: no se puede repetir (FR-1).
- Un cambio de precio deja historial y auditoría (FR-3).
- Una compra crea un lote; si el vencimiento es anterior a la recepción, se rechaza (FR-4, FR-5).
"""

from __future__ import annotations

from datetime import date, datetime

from app.application.auth import new_id
from app.application.ports import (
    AuditRepository,
    LotRepository,
    ProductRepository,
    SupplierRepository,
)
from app.domain.audit import AuditAction, AuditRecord
from app.domain.catalog import Lot, Product, Supplier, build_lot, build_product, build_supplier
from app.domain.errors import ConflictError, ForbiddenError, NotFoundError, ValidationError
from app.domain.user import Role, User


def _require_owner(actor: User) -> None:
    """Solo el dueño administra el catálogo y los precios."""
    if actor.role is not Role.JEFE:
        raise ForbiddenError("Solo el dueño puede administrar el catálogo.")


def create_product(
    products: ProductRepository,
    audit: AuditRepository,
    *,
    actor: User,
    barcode: str,
    name: str,
    category: str,
    cost_cents: int,
    margin_pct: int,
    sale_price_cents: int | None = None,
    product_type: str = "",
    brand: str = "",
    presentation: str = "",
    now: datetime,
    source_ip: str = "",
) -> Product:
    """Crea un producto con código de barras único.

    Args:
        products: repositorio de productos.
        audit: repositorio de auditoría.
        actor: usuario que ejecuta la acción (debe ser dueño).
        barcode: código de barras.
        name: nombre del producto.
        category: categoría.
        cost_cents: costo de referencia en centavos.
        margin_pct: margen en porcentaje.
        sale_price_cents: precio explícito, opcional.
        now: momento de la acción.
        source_ip: IP de origen.

    Returns:
        Product: producto creado.

    Raises:
        ForbiddenError: si el actor no es dueño.
        ConflictError: si el código ya existe (FR-1).
        ValidationError: si los datos no cumplen las reglas.
    """
    _require_owner(actor)

    product = build_product(
        product_id=new_id("prd"),
        barcode=barcode,
        name=name,
        category=category,
        cost_cents=cost_cents,
        margin_pct=margin_pct,
        sale_price_cents=sale_price_cents,
        product_type=product_type,
        brand=brand,
        presentation=presentation,
    )

    if products.get_by_barcode(product.barcode) is not None:
        raise ConflictError("Ya existe un producto con ese código de barras.", field="barcode")

    products.put(product)
    audit.append(
        AuditRecord(actor.user_id, AuditAction.PRODUCT_CREATED, product.product_id, now, source_ip)
    )
    return product


def change_price(
    products: ProductRepository,
    audit: AuditRepository,
    *,
    actor: User,
    product_id: str,
    sale_price_cents: int,
    now: datetime,
    source_ip: str = "",
) -> Product:
    """Cambia el precio de venta de un producto y deja historial.

    Args:
        products: repositorio de productos.
        audit: repositorio de auditoría.
        actor: usuario que ejecuta la acción (dueño).
        product_id: producto a modificar.
        sale_price_cents: precio nuevo en centavos.
        now: momento del cambio.
        source_ip: IP de origen.

    Returns:
        Product: producto actualizado.

    Raises:
        ForbiddenError: si el actor no es dueño.
        NotFoundError: si el producto no existe.
        ValidationError: si el precio no es positivo.
    """
    _require_owner(actor)

    current = products.get(product_id)
    if current is None:
        raise NotFoundError("Ese producto no existe.")
    if sale_price_cents <= 0:
        raise ValidationError("El precio debe ser mayor que cero.", field="price")

    updated = Product(
        product_id=current.product_id,
        barcode=current.barcode,
        name=current.name,
        category=current.category,
        sale_price_cents=sale_price_cents,
        margin_pct=current.margin_pct,
        cost_cents=current.cost_cents,
        avg_cost_cents=current.avg_cost_cents,
        product_type=current.product_type,
        brand=current.brand,
        presentation=current.presentation,
    )
    products.put(updated, previous_price_cents=current.sale_price_cents)
    audit.append(AuditRecord(actor.user_id, AuditAction.PRICE_CHANGED, product_id, now, source_ip))
    return updated


def create_supplier(
    suppliers: SupplierRepository,
    audit: AuditRepository,
    *,
    actor: User,
    business_name: str,
    tax_id: str,
    phone: str = "",
    now: datetime,
    source_ip: str = "",
) -> Supplier:
    """Crea un proveedor.

    Args:
        suppliers: repositorio de proveedores.
        audit: repositorio de auditoría.
        actor: usuario que ejecuta la acción (dueño).
        business_name: razón social.
        tax_id: identificación fiscal.
        phone: teléfono de contacto.
        now: momento de la acción.
        source_ip: IP de origen.

    Returns:
        Supplier: proveedor creado.

    Raises:
        ForbiddenError: si el actor no es dueño.
        ValidationError: si falta un dato obligatorio (FR-8).
    """
    _require_owner(actor)

    supplier = build_supplier(
        supplier_id=new_id("sup"),
        business_name=business_name,
        tax_id=tax_id,
        phone=phone,
    )
    suppliers.put(supplier)
    audit.append(
        AuditRecord(
            actor.user_id, AuditAction.SUPPLIER_CREATED, supplier.supplier_id, now, source_ip
        )
    )
    return supplier


def deactivate_supplier(
    suppliers: SupplierRepository,
    audit: AuditRepository,
    *,
    actor: User,
    supplier_id: str,
    now: datetime,
    source_ip: str = "",
) -> Supplier:
    """Da de baja al proveedor sin eliminar sus datos ni los lotes históricos."""
    from dataclasses import replace

    _require_owner(actor)
    supplier = suppliers.get(supplier_id)
    if supplier is None or not supplier.active:
        raise NotFoundError("Ese proveedor no existe o ya fue dado de baja.")
    updated = replace(supplier, active=False)
    suppliers.put(updated)
    audit.append(
        AuditRecord(actor.user_id, AuditAction.SUPPLIER_DEACTIVATED, supplier_id, now, source_ip)
    )
    return updated


def receive_purchase(
    products: ProductRepository,
    suppliers: SupplierRepository,
    lots: LotRepository,
    audit: AuditRepository,
    *,
    actor: User,
    barcode: str,
    supplier_id: str,
    quantity: int,
    unit_cost_cents: int,
    expiry_date: date,
    received_on: date,
    location: str = "",
    now: datetime,
    source_ip: str = "",
) -> Lot:
    """Registra la recepción de una compra como un lote nuevo.

    Args:
        products: repositorio de productos (se busca por código).
        suppliers: repositorio de proveedores.
        lots: repositorio de lotes.
        audit: repositorio de auditoría.
        actor: usuario que recibe (dueño o empleado).
        barcode: código escaneado.
        supplier_id: proveedor que entrega.
        quantity: unidades recibidas.
        unit_cost_cents: costo unitario en centavos.
        expiry_date: vencimiento del lote.
        received_on: fecha de recepción.
        location: ubicación física.
        now: momento del registro.
        source_ip: IP de origen.

    Returns:
        Lot: lote creado.

    Raises:
        NotFoundError: si el producto o el proveedor no existen.
        ValidationError: si el vencimiento es anterior a la recepción (FR-5).
    """
    product = products.get_by_barcode((barcode or "").strip())
    if product is None:
        raise NotFoundError("No hay un producto con ese código de barras.", field="barcode")
    supplier = suppliers.get(supplier_id)
    if supplier is None or not supplier.active:
        raise NotFoundError("Ese proveedor no existe o está dado de baja.", field="supplier_id")

    lot = build_lot(
        lot_id=new_id("lot"),
        product_id=product.product_id,
        supplier_id=supplier_id,
        quantity=quantity,
        unit_cost_cents=unit_cost_cents,
        expiry_date=expiry_date,
        received_on=received_on,
        location=location,
    )
    lots.add(lot)
    audit.append(AuditRecord(actor.user_id, AuditAction.LOT_RECEIVED, lot.lot_id, now, source_ip))
    return lot


def list_products_with_stock(
    products: ProductRepository,
    lots: LotRepository,
) -> list[dict[str, object]]:
    """Lista el catálogo con el stock total por producto (FR-6).

    Returns:
        list[dict]: producto y `stock` (suma de lotes con cantidad mayor que cero).
    """
    result: list[dict[str, object]] = []
    for product in products.list_all():
        stock = sum(
            lot.quantity for lot in lots.list_by_product(product.product_id) if lot.quantity > 0
        )
        result.append({"product": product, "stock": stock})
    return result


def list_inventory_by_lot(products, lots, *, today):
    """Lista el inventario por lote y genera sus indicadores."""

    from app.application.dashboard import LOW_STOCK_THRESHOLD
    from app.domain.alerts import within_window

    catalog = products.list_all()
    rows = []
    low_stock = 0
    low_without_lots = 0

    for product in catalog:
        active = [lot for lot in lots.list_by_product(product.product_id) if lot.quantity > 0]

        total = sum(lot.quantity for lot in active)
        low = total <= LOW_STOCK_THRESHOLD

        low_stock += int(low)
        low_without_lots += int(low and not active)

        for lot in active:
            if lot.expiry_date < today:
                status = "expired"
            elif within_window(lot.expiry_date, today):
                status = "warning"
            else:
                status = "healthy"

            rows.append(
                {
                    "product": product,
                    "lot": lot,
                    "status": status,
                    "low": low,
                    "total_stock": total,
                    "received_on": getattr(lot, "received_on", None),
                }
            )

    # Ordenamiento por vencimiento (FEFO).
    rows.sort(
        key=lambda row: (
            row["lot"].expiry_date,
            row["product"].name.casefold(),
            row["lot"].lot_id,
        )
    )

    return {
        "products": len(catalog),
        "expiring": sum(row["status"] == "warning" for row in rows),
        "low_stock": low_stock,
        "low_without_lots": low_without_lots,
        "rows": rows,
    }
