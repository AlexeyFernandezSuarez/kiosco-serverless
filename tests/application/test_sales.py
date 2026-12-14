"""Pruebas de los casos de uso de venta (spec 003)."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from app.application.catalog import create_product, create_supplier, receive_purchase
from app.application.sales import lookup, sell
from app.domain.audit import AuditAction
from app.domain.errors import ConflictError, NotFoundError
from app.domain.sales import business_date

NOW = datetime(2026, 12, 14, 15, 0, tzinfo=timezone.utc)
TODAY = date(2026, 12, 14)


def _setup(catalog, owner, lots_spec):
    """Crea producto, proveedor y los lotes indicados como (cantidad, vencimiento)."""
    product = create_product(
        catalog["products"],
        catalog["audit"],
        actor=owner,
        barcode="7791234567890",
        name="Leche entera 1L",
        category="lácteos",
        cost_cents=1_000,
        margin_pct=50,
        now=NOW,
    )
    supplier = create_supplier(
        catalog["suppliers"],
        catalog["audit"],
        actor=owner,
        business_name="Distribuidora Sur",
        tax_id="30-12345678-9",
        now=NOW,
    )
    for quantity, expiry, *rest in lots_spec:
        receive_purchase(
            catalog["products"],
            catalog["suppliers"],
            catalog["lots"],
            catalog["audit"],
            actor=owner,
            barcode="7791234567890",
            supplier_id=supplier.supplier_id,
            quantity=quantity,
            unit_cost_cents=1_100,
            expiry_date=expiry,
            received_on=rest[0] if rest else TODAY,
            now=NOW,
        )
    return product


def test_lookup_devuelve_stock_y_lote_fefo(catalog, owner) -> None:
    _setup(catalog, owner, [(5, date(2027, 1, 10)), (3, date(2026, 12, 20))])

    data = lookup(catalog["products"], catalog["lots"], barcode="7791234567890", today=TODAY)

    assert data["stock"] == 8
    assert data["lot"] is not None
    assert data["lot"].expiry_date == date(2026, 12, 20)


def test_lookup_de_codigo_inexistente(catalog) -> None:
    with pytest.raises(NotFoundError):
        lookup(catalog["products"], catalog["lots"], barcode="0000000000000", today=TODAY)


def test_venta_descuenta_del_lote_mas_proximo(catalog, owner, audit) -> None:
    product = _setup(catalog, owner, [(5, date(2027, 1, 10)), (2, date(2026, 12, 20))])

    result = sell(
        catalog["products"],
        catalog["lots"],
        catalog["sales"],
        catalog["audit"],
        actor=owner,
        barcode="7791234567890",
        now=NOW,
        today=TODAY,
    )

    lots = catalog["lots"].list_by_product(product.product_id)
    # El lote que vence el 20 pierde una unidad; el de enero queda intacto.
    assert result["lot"].expiry_date == date(2026, 12, 20)
    assert {(lot.expiry_date, lot.quantity) for lot in lots} == {
        (date(2026, 12, 20), 1),
        (date(2027, 1, 10), 5),
    }
    assert len(catalog["sales"].sales) == 1
    assert AuditAction.SALE_COMPLETED in audit.actions


def test_sin_stock_no_hay_venta(catalog, owner) -> None:
    _setup(catalog, owner, [(1, date(2026, 12, 20))])
    catalog["lots"]._items = [
        lot if lot.lot_id != catalog["lots"]._items[0].lot_id else _empty(lot)
        for lot in catalog["lots"]._items
    ]

    with pytest.raises(ConflictError):
        sell(
            catalog["products"],
            catalog["lots"],
            catalog["sales"],
            catalog["audit"],
            actor=owner,
            barcode="7791234567890",
            now=NOW,
            today=TODAY,
        )


def test_carrera_entre_dos_cajas_da_conflicto(catalog, owner) -> None:
    _setup(catalog, owner, [(5, date(2026, 12, 20))])
    catalog["sales"].fail_with_conflict = True

    with pytest.raises(ConflictError):
        sell(
            catalog["products"],
            catalog["lots"],
            catalog["sales"],
            catalog["audit"],
            actor=owner,
            barcode="7791234567890",
            now=NOW,
            today=TODAY,
        )


def test_el_lote_vencido_se_saltea_en_la_venta(catalog, owner) -> None:
    # Un lote vencido tiene que haberse recibido antes de vencer: la regla de la
    # feature 002 prohíbe recibir mercadería ya vencida.
    _setup(catalog, owner, [(5, date(2026, 12, 1), date(2026, 11, 1)), (5, date(2027, 1, 10))])

    result = sell(
        catalog["products"],
        catalog["lots"],
        catalog["sales"],
        catalog["audit"],
        actor=owner,
        barcode="7791234567890",
        now=NOW,
        today=TODAY,
    )

    assert result["lot"].expiry_date == date(2027, 1, 10)
    assert len(result["expired_lots"]) == 1


def test_fecha_comercial_en_la_venta(catalog, owner) -> None:
    _setup(catalog, owner, [(5, date(2027, 1, 10))])

    result = sell(
        catalog["products"],
        catalog["lots"],
        catalog["sales"],
        catalog["audit"],
        actor=owner,
        barcode="7791234567890",
        now=NOW,
        today=TODAY,
    )

    assert result["sale"].business_date == business_date(NOW)


def _empty(lot):
    from dataclasses import replace

    return replace(lot, quantity=0)
