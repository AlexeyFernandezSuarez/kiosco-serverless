"""Pruebas del tablero del dueño (spec 006, pantalla de entrada)."""

from __future__ import annotations

from datetime import date, datetime, timezone

from app.application.catalog import create_product, create_supplier, receive_purchase
from app.application.dashboard import summary
from app.domain.sales import Sale

NOW = datetime(2026, 12, 14, 15, 0, tzinfo=timezone.utc)
TODAY = date(2026, 12, 14)


def _seed(
    catalog, owner, *, quantity: int, expiry: date, name="Leche entera 1L", barcode="7791234567890"
):
    product = create_product(
        catalog["products"],
        catalog["audit"],
        actor=owner,
        barcode=barcode,
        name=name,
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
    receive_purchase(
        catalog["products"],
        catalog["suppliers"],
        catalog["lots"],
        catalog["audit"],
        actor=owner,
        barcode=barcode,
        supplier_id=supplier.supplier_id,
        quantity=quantity,
        unit_cost_cents=1_100,
        expiry_date=expiry,
        received_on=TODAY,
        now=NOW,
    )
    return product


def _sale(units: int = 2, revenue: int = 3_600) -> Sale:
    return Sale(
        sale_id=f"sale_{units}_{revenue}",
        user_id="usr_owner",
        product_id="prd_1",
        units=units,
        revenue_cents=revenue,
        cost_cents=2_200,
        business_date=TODAY,
        at=NOW,
    )


def test_resumen_con_stock_bajo_y_ventas(catalog, owner) -> None:
    _seed(catalog, owner, quantity=3, expiry=date(2027, 6, 1))
    catalog["sales"].sales.append(_sale())

    data = summary(
        catalog["products"],
        catalog["lots"],
        catalog["alerts"],
        catalog["sales"],
        today=TODAY,
        now=NOW,
    )

    assert data["products"] == 1
    assert data["low_stock_count"] == 1
    assert data["low_stock"][0]["qty"] == 3
    assert data["today"] == {"sales": 1, "units": 2, "revenue_cents": 3_600}


def test_resumen_incluye_alertas_por_vencer(catalog, owner) -> None:
    _seed(catalog, owner, quantity=10, expiry=date(2026, 12, 17))

    data = summary(
        catalog["products"],
        catalog["lots"],
        catalog["alerts"],
        catalog["sales"],
        today=TODAY,
        now=NOW,
    )

    assert data["alerts_count"] == 1
    assert data["alerts"][0]["days_left"] == 3


def test_sin_datos_el_resumen_va_a_cero(catalog) -> None:
    data = summary(
        catalog["products"],
        catalog["lots"],
        catalog["alerts"],
        catalog["sales"],
        today=TODAY,
        now=NOW,
    )

    assert data["products"] == 0
    assert data["today"] == {"sales": 0, "units": 0, "revenue_cents": 0}
