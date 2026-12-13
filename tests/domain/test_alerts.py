"""Pruebas de las reglas de alertas y combos (spec 004)."""

from __future__ import annotations

from datetime import date

from app.domain.alerts import (
    ComboItem,
    build_alert_id,
    should_alert,
    suggest_combo,
    within_window,
)
from app.domain.catalog import Lot

TODAY = date(2026, 12, 14)


def _item(name: str, price: int, cost: int, expiry: date) -> ComboItem:
    return ComboItem(
        product_id=f"prd_{name}",
        lot_id=f"lot_{name}",
        name=name,
        price_cents=price,
        cost_cents=cost,
        expiry_date=expiry,
    )


def test_ventana_inclusiva() -> None:
    assert within_window(TODAY, TODAY, 7)
    assert within_window(date(2026, 12, 21), TODAY, 7)
    assert not within_window(date(2026, 12, 22), TODAY, 7)
    assert not within_window(date(2026, 12, 13), TODAY, 7)


def test_lote_sin_stock_no_alerta() -> None:
    lot = Lot("lot_1", "prd_1", "sup_1", 0, 1_000, date(2026, 12, 20))
    assert not should_alert(lot, TODAY)


def test_lote_fuera_de_ventana_no_alerta() -> None:
    lot = Lot("lot_1", "prd_1", "sup_1", 5, 1_000, date(2027, 3, 1))
    assert not should_alert(lot, TODAY)


def test_combo_cubre_costo_y_margen() -> None:
    alert = _item("leche", 1_000, 500, date(2026, 12, 18))
    extras = [_item("pan", 800, 400, date(2026, 12, 19))]

    combo = suggest_combo(alert, extras)

    assert combo is not None
    assert combo.combo_price_cents < sum(item.price_cents for item in combo.items)
    assert combo.combo_price_cents >= combo.cost_cents
    assert combo.margin_pct >= 10
    assert len(combo.items) == 2


def test_sin_margen_posible_no_se_propone_combo() -> None:
    """Producto con margen casi nulo: ningún descuento cubre el costo (FR-4)."""
    alert = _item("agua", 500, 495, date(2026, 12, 18))

    assert suggest_combo(alert, []) is None


def test_el_combo_prioriza_el_producto_por_vencer() -> None:
    alert = _item("leche", 1_000, 500, date(2026, 12, 16))
    extras = [
        _item("pan", 800, 400, date(2026, 12, 17)),
        _item("queso", 2_000, 1_200, date(2026, 12, 20)),
        _item("vino", 5_000, 3_000, date(2026, 12, 28)),
    ]

    combo = suggest_combo(alert, extras)

    assert combo is not None
    assert combo.items[0].name == "leche"
    assert len(combo.items) <= 3


def test_identificador_de_alerta_es_estable() -> None:
    assert build_alert_id("lot_123") == build_alert_id("lot_123")
    assert build_alert_id("lot_123").startswith("alrt_")
