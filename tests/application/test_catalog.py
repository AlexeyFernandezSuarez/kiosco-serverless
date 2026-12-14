"""Pruebas de los casos de uso del catálogo (spec 002)."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from app.application.catalog import (
    change_price,
    create_product,
    create_supplier,
    list_products_with_stock,
    receive_purchase,
)
from app.domain.audit import AuditAction
from app.domain.errors import ConflictError, ForbiddenError, NotFoundError, ValidationError

NOW = datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc)


def _product(catalog, actor, **overrides):
    params = {
        "barcode": "7791234567890",
        "name": "Leche entera 1L",
        "category": "lácteos",
        "cost_cents": 1_000,
        "margin_pct": 30,
        "now": NOW,
    }
    params.update(overrides)
    return create_product(catalog["products"], catalog["audit"], actor=actor, **params)


def test_alta_de_producto_y_auditoria(catalog, owner, audit) -> None:
    product = _product(catalog, owner)

    assert product.sale_price_cents == 1_300
    assert catalog["products"].get_by_barcode("7791234567890") is not None
    assert AuditAction.PRODUCT_CREATED in audit.actions


def test_codigo_de_barras_duplicado_es_conflicto(catalog, owner) -> None:
    _product(catalog, owner)

    with pytest.raises(ConflictError):
        _product(catalog, owner, name="Otra leche")


def test_empleado_no_puede_crear_productos(catalog, employee) -> None:
    with pytest.raises(ForbiddenError):
        _product(catalog, employee)


def test_cambio_de_precio_guarda_historial(catalog, owner, audit) -> None:
    product = _product(catalog, owner)

    updated = change_price(
        catalog["products"],
        catalog["audit"],
        actor=owner,
        product_id=product.product_id,
        sale_price_cents=1_500,
        now=NOW,
    )

    assert updated.sale_price_cents == 1_500
    assert catalog["products"].price_history == [(product.product_id, 1_300, 1_500)]
    assert AuditAction.PRICE_CHANGED in audit.actions


def test_cambio_de_precio_de_producto_inexistente(catalog, owner) -> None:
    with pytest.raises(NotFoundError):
        change_price(
            catalog["products"],
            catalog["audit"],
            actor=owner,
            product_id="prd_fantasma",
            sale_price_cents=1_500,
            now=NOW,
        )


def test_precio_no_positivo_falla(catalog, owner) -> None:
    product = _product(catalog, owner)

    with pytest.raises(ValidationError):
        change_price(
            catalog["products"],
            catalog["audit"],
            actor=owner,
            product_id=product.product_id,
            sale_price_cents=0,
            now=NOW,
        )


def test_proveedor_y_recepcion_de_compra(catalog, owner, audit) -> None:
    _product(catalog, owner)
    supplier = create_supplier(
        catalog["suppliers"],
        catalog["audit"],
        actor=owner,
        business_name="Distribuidora Sur",
        tax_id="30-12345678-9",
        now=NOW,
    )

    lot = receive_purchase(
        catalog["products"],
        catalog["suppliers"],
        catalog["lots"],
        catalog["audit"],
        actor=owner,
        barcode="7791234567890",
        supplier_id=supplier.supplier_id,
        quantity=12,
        unit_cost_cents=1_050,
        expiry_date=date(2026, 12, 20),
        received_on=date(2026, 12, 14),
        now=NOW,
    )

    assert lot.quantity == 12
    assert catalog["lots"].list_by_product(lot.product_id) == [lot]
    assert AuditAction.LOT_RECEIVED in audit.actions


def test_compra_de_producto_inexistente(catalog, owner) -> None:
    supplier = create_supplier(
        catalog["suppliers"],
        catalog["audit"],
        actor=owner,
        business_name="Distribuidora Sur",
        tax_id="30-12345678-9",
        now=NOW,
    )

    with pytest.raises(NotFoundError):
        receive_purchase(
            catalog["products"],
            catalog["suppliers"],
            catalog["lots"],
            catalog["audit"],
            actor=owner,
            barcode="0000000000000",
            supplier_id=supplier.supplier_id,
            quantity=1,
            unit_cost_cents=100,
            expiry_date=date(2026, 12, 20),
            received_on=date(2026, 12, 14),
            now=NOW,
        )


def test_listado_con_stock_total(catalog, owner) -> None:
    _product(catalog, owner)
    supplier = create_supplier(
        catalog["suppliers"],
        catalog["audit"],
        actor=owner,
        business_name="Distribuidora Sur",
        tax_id="30-12345678-9",
        now=NOW,
    )
    for quantity, expiry in ((10, date(2026, 12, 20)), (5, date(2027, 1, 10))):
        receive_purchase(
            catalog["products"],
            catalog["suppliers"],
            catalog["lots"],
            catalog["audit"],
            actor=owner,
            barcode="7791234567890",
            supplier_id=supplier.supplier_id,
            quantity=quantity,
            unit_cost_cents=1_000,
            expiry_date=expiry,
            received_on=date(2026, 12, 14),
            now=NOW,
        )

    rows = list_products_with_stock(catalog["products"], catalog["lots"])

    assert len(rows) == 1
    assert rows[0]["stock"] == 15
