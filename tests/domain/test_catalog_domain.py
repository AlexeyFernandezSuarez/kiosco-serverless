"""Pruebas de las reglas puras del catálogo (spec 002)."""

from __future__ import annotations

from datetime import date

import pytest

from app.domain.catalog import build_lot, build_product, build_supplier, validate_barcode
from app.domain.errors import ValidationError


def test_codigo_de_barras_valido() -> None:
    assert validate_barcode(" 7791234567890 ") == "7791234567890"


@pytest.mark.parametrize("barcode", ["123", "77912A45678", "7791234567890123456", ""])
def test_codigo_de_barras_invalido(barcode: str) -> None:
    with pytest.raises(ValidationError):
        validate_barcode(barcode)


def test_precio_derivado_del_costo_y_margen() -> None:
    product = build_product(
        product_id="prd_1",
        barcode="7791234567890",
        name="Leche",
        category="",
        cost_cents=1_000,
        margin_pct=30,
    )
    assert product.sale_price_cents == 1_300
    assert product.category == "GENERAL"


def test_precio_explicito_tiene_prioridad() -> None:
    product = build_product(
        product_id="prd_1",
        barcode="7791234567890",
        name="Leche",
        category="lácteos",
        cost_cents=1_000,
        margin_pct=30,
        sale_price_cents=1_500,
    )
    assert product.sale_price_cents == 1_500
    assert product.category == "LÁCTEOS"


def test_nombre_obligatorio() -> None:
    with pytest.raises(ValidationError):
        build_product(
            product_id="prd_1",
            barcode="7791234567890",
            name="   ",
            category="",
            cost_cents=1_000,
            margin_pct=30,
        )


def test_proveedor_sin_identificacion_fiscal_falla() -> None:
    with pytest.raises(ValidationError):
        build_supplier(supplier_id="sup_1", business_name="Distribuidora Sur", tax_id="")


def test_lote_con_vencimiento_anterior_a_la_recepcion_falla() -> None:
    with pytest.raises(ValidationError):
        build_lot(
            lot_id="lot_1",
            product_id="prd_1",
            supplier_id="sup_1",
            quantity=10,
            unit_cost_cents=500,
            expiry_date=date(2026, 12, 1),
            received_on=date(2026, 12, 14),
        )


def test_lote_valido() -> None:
    lot = build_lot(
        lot_id="lot_1",
        product_id="prd_1",
        supplier_id="sup_1",
        quantity=10,
        unit_cost_cents=500,
        expiry_date=date(2026, 12, 20),
        received_on=date(2026, 12, 14),
        location="góndola A",
    )
    assert lot.quantity == 10
    assert not lot.is_exhausted


def test_lote_sin_cantidad_falla() -> None:
    with pytest.raises(ValidationError):
        build_lot(
            lot_id="lot_1",
            product_id="prd_1",
            supplier_id="sup_1",
            quantity=0,
            unit_cost_cents=500,
            expiry_date=date(2026, 12, 20),
            received_on=date(2026, 12, 14),
        )
