"""Entidades y reglas del catálogo: productos, proveedores y lotes.

Todo lo de este módulo es puro: no hay AWS, ni Flask, ni reloj. Las fechas entran
como parámetro para que las pruebas no dependan del día en que se ejecutan.

Referencia: `specs/features/002-catalogo-lotes/spec.md`.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date

from app.domain.errors import ValidationError
from app.domain.money import apply_margin

# Códigos de barras EAN/UPC: entre 8 y 14 dígitos, sin letras ni espacios.
BARCODE_PATTERN = re.compile(r"^[0-9]{8,14}$")


@dataclass(frozen=True)
class Product:
    """Producto del catálogo."""

    product_id: str
    barcode: str
    name: str
    category: str
    sale_price_cents: int
    margin_pct: int
    cost_cents: int = 0
    avg_cost_cents: int = 0
    product_type: str = ""
    brand: str = ""
    presentation: str = ""


@dataclass(frozen=True)
class Supplier:
    """Proveedor de mercadería."""

    supplier_id: str
    business_name: str
    tax_id: str
    phone: str = ""
    active: bool = True


@dataclass(frozen=True)
class Lot:
    """Lote recibido: cantidad con su costo y su vencimiento.

    La fecha de vencimiento es parte de la clave de orden en DynamoDB: es lo que hace
    que FEFO sea una consulta ordenada y no un filtro.
    """

    lot_id: str
    product_id: str
    supplier_id: str
    quantity: int
    unit_cost_cents: int
    expiry_date: date
    location: str = ""
    status: str = "ACTIVE"

    @property
    def is_exhausted(self) -> bool:
        """Indica si el lote ya no tiene stock disponible."""
        return self.quantity <= 0


def validate_barcode(barcode: str) -> str:
    """Valida y normaliza un código de barras.

    Args:
        barcode: código recibido.

    Returns:
        str: código sin espacios.

    Raises:
        ValidationError: si no son entre 8 y 14 dígitos.
    """
    value = (barcode or "").strip()
    if not BARCODE_PATTERN.match(value):
        raise ValidationError(
            "El código de barras debe tener entre 8 y 14 dígitos.", field="barcode"
        )
    return value


def build_product(
    *,
    product_id: str,
    barcode: str,
    name: str,
    category: str,
    cost_cents: int,
    margin_pct: int,
    sale_price_cents: int | None = None,
    product_type: str = "",
    brand: str = "",
    presentation: str = "",
) -> Product:
    """Construye un producto aplicando las reglas de precio.

    Si se informa el precio de venta, se respeta; si no, se deriva del costo y el
    margen (FR-2).

    Args:
        product_id: identificador generado.
        barcode: código de barras.
        name: nombre visible.
        category: categoría; vacía se guarda como `GENERAL`.
        cost_cents: costo unitario de referencia en centavos.
        margin_pct: margen en porcentaje.
        sale_price_cents: precio de venta explícito, opcional.

    Returns:
        Product: entidad lista para persistir.

    Raises:
        ValidationError: si falta el nombre o los montos son inválidos.
    """
    clean_name = (name or "").strip()
    if not clean_name:
        raise ValidationError("El nombre del producto es obligatorio.", field="name")

    price = (
        sale_price_cents if sale_price_cents is not None else apply_margin(cost_cents, margin_pct)
    )
    if price <= 0:
        raise ValidationError("El precio de venta debe ser mayor que cero.", field="price")

    return Product(
        product_id=product_id,
        barcode=validate_barcode(barcode),
        name=clean_name,
        category=(category or "GENERAL").strip().upper(),
        sale_price_cents=price,
        margin_pct=margin_pct,
        cost_cents=cost_cents,
        avg_cost_cents=cost_cents,
        product_type=product_type.strip(),
        brand=brand.strip(),
        presentation=presentation.strip(),
    )


def build_supplier(
    *, supplier_id: str, business_name: str, tax_id: str, phone: str = ""
) -> Supplier:
    """Construye un proveedor.

    Args:
        supplier_id: identificador generado.
        business_name: razón social.
        tax_id: identificación fiscal (obligatoria, FR-8).
        phone: teléfono de contacto.

    Returns:
        Supplier: entidad lista para persistir.

    Raises:
        ValidationError: si falta la razón social o la identificación fiscal.
    """
    if not (business_name or "").strip():
        raise ValidationError("La razón social es obligatoria.", field="business_name")
    if not (tax_id or "").strip():
        raise ValidationError("La identificación fiscal es obligatoria.", field="tax_id")
    return Supplier(
        supplier_id=supplier_id,
        business_name=business_name.strip(),
        tax_id=tax_id.strip(),
        phone=(phone or "").strip(),
    )


def build_lot(
    *,
    lot_id: str,
    product_id: str,
    supplier_id: str,
    quantity: int,
    unit_cost_cents: int,
    expiry_date: date,
    received_on: date,
    location: str = "",
) -> Lot:
    """Construye un lote validando cantidad, costo y vencimiento.

    Args:
        lot_id: identificador generado.
        product_id: producto al que pertenece.
        supplier_id: proveedor que lo entregó.
        quantity: unidades recibidas.
        unit_cost_cents: costo unitario en centavos.
        expiry_date: fecha de vencimiento.
        received_on: fecha de recepción (parámetro, no reloj).
        location: ubicación física.

    Returns:
        Lot: entidad lista para persistir.

    Raises:
        ValidationError: si la cantidad o el costo no son positivos o si el
            vencimiento es anterior a la recepción (FR-5).
    """
    if quantity <= 0:
        raise ValidationError("La cantidad debe ser mayor que cero.", field="quantity")
    if unit_cost_cents < 0:
        raise ValidationError("El costo no puede ser negativo.", field="unit_cost")
    if expiry_date < received_on:
        raise ValidationError(
            "El vencimiento no puede ser anterior a la fecha de recepción.", field="expiry"
        )

    return Lot(
        lot_id=lot_id,
        product_id=product_id,
        supplier_id=supplier_id,
        quantity=quantity,
        unit_cost_cents=unit_cost_cents,
        expiry_date=expiry_date,
        location=(location or "").strip(),
    )
