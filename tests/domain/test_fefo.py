"""Pruebas de FEFO y de la construcción de la venta (spec 003)."""

from __future__ import annotations

from datetime import date, datetime, timezone

from app.domain.catalog import Lot, Product
from app.domain.sales import build_sale, business_date, choose_lot

TODAY = date(2026, 12, 14)


def _lot(lot_id: str, expiry: date, quantity: int = 5, cost: int = 1_000) -> Lot:
    return Lot(
        lot_id=lot_id,
        product_id="prd_1",
        supplier_id="sup_1",
        quantity=quantity,
        unit_cost_cents=cost,
        expiry_date=expiry,
    )


def _product(price: int = 1_500) -> Product:
    return Product(
        product_id="prd_1",
        barcode="7791234567890",
        name="Leche",
        category="LÁCTEOS",
        sale_price_cents=price,
        margin_pct=30,
    )


def test_el_primero_en_vencer_es_el_que_sale() -> None:
    lots = [_lot("b", date(2027, 3, 1)), _lot("a", date(2026, 12, 20))]

    selection = choose_lot(lots, TODAY)

    assert selection.lot is not None
    assert selection.lot.lot_id == "a"
    assert selection.skipped_expired == []


def test_los_lotes_sin_stock_se_ignoran() -> None:
    lots = [_lot("vacio", date(2026, 12, 15), quantity=0), _lot("lleno", date(2027, 1, 10))]

    selection = choose_lot(lots, TODAY)

    assert selection.lot is not None
    assert selection.lot.lot_id == "lleno"


def test_un_lote_vencido_se_saltea_y_se_reporta() -> None:
    lots = [_lot("viejo", date(2026, 12, 1)), _lot("nuevo", date(2026, 12, 20))]

    selection = choose_lot(lots, TODAY)

    assert selection.lot is not None
    assert selection.lot.lot_id == "nuevo"
    assert [lot.lot_id for lot in selection.skipped_expired] == ["viejo"]


def test_si_todo_esta_vencido_no_hay_lote() -> None:
    lots = [_lot("viejo1", date(2026, 12, 1)), _lot("viejo2", date(2026, 12, 10))]

    selection = choose_lot(lots, TODAY)

    assert selection.lot is None
    assert len(selection.skipped_expired) == 2


def test_la_venta_congela_precio_del_producto_y_costo_del_lote() -> None:
    product = _product(price=1_500)
    lot = _lot("a", date(2026, 12, 20), cost=1_100)
    now = datetime(2026, 12, 14, 15, 0, tzinfo=timezone.utc)

    sale, line = build_sale(sale_id="sale_1", product=product, lot=lot, user_id="usr_1", now=now)

    assert sale.revenue_cents == 1_500
    assert sale.cost_cents == 1_100
    assert line.price_cents == 1_500
    assert line.cost_cents == 1_100
    assert sale.business_date == date(2026, 12, 14)


def test_la_fecha_comercial_es_la_del_kiosco_no_utc() -> None:
    """A las 02:00 UTC del día 15 en Buenos Aires todavía es el día 14."""
    now = datetime(2026, 12, 15, 2, 0, tzinfo=timezone.utc)

    assert business_date(now) == date(2026, 12, 14)
