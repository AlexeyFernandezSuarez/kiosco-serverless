"""Pruebas de los casos de uso de alertas y ofertas (spec 004)."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from app.application.alerts import (
    count_open,
    list_open,
    refresh_alerts,
    resolve_alert,
    save_offer,
    suggest_for_alert,
)
from app.application.catalog import create_product, create_supplier, receive_purchase
from app.domain.errors import ForbiddenError, NotFoundError

NOW = datetime(2026, 12, 14, 15, 0, tzinfo=timezone.utc)
TODAY = date(2026, 12, 14)


def _seed(catalog, owner, *, lots, name="Leche entera 1L", barcode="7791234567890", price=None):
    """Crea producto, proveedor y lotes como (cantidad, vencimiento)."""
    create_product(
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
    for quantity, expiry in lots:
        receive_purchase(
            catalog["products"],
            catalog["suppliers"],
            catalog["lots"],
            catalog["audit"],
            actor=owner,
            barcode=barcode,
            supplier_id=supplier.supplier_id,
            quantity=quantity,
            unit_cost_cents=900,
            expiry_date=expiry,
            received_on=TODAY,
            now=NOW,
        )


def test_refresh_crea_alertas_para_lotes_por_vencer(catalog, owner) -> None:
    _seed(catalog, owner, lots=[(5, date(2026, 12, 18)), (5, date(2027, 3, 1))])

    created = refresh_alerts(
        catalog["products"], catalog["lots"], catalog["alerts"], today=TODAY, now=NOW
    )

    assert created == 1
    assert count_open(catalog["alerts"]) == 1


def test_refresh_es_idempotente(catalog, owner) -> None:
    _seed(catalog, owner, lots=[(5, date(2026, 12, 18))])

    refresh_alerts(catalog["products"], catalog["lots"], catalog["alerts"], today=TODAY, now=NOW)
    second = refresh_alerts(
        catalog["products"], catalog["lots"], catalog["alerts"], today=TODAY, now=NOW
    )

    assert second == 0
    assert count_open(catalog["alerts"]) == 1


def test_listado_ordenado_por_vencimiento(catalog, owner) -> None:
    _seed(catalog, owner, lots=[(5, date(2026, 12, 20))], name="Leche", barcode="7791234567890")
    _seed(catalog, owner, lots=[(5, date(2026, 12, 16))], name="Yogur", barcode="7791234567891")

    refresh_alerts(catalog["products"], catalog["lots"], catalog["alerts"], today=TODAY, now=NOW)
    alerts = list_open(catalog["alerts"])

    assert [alert["product_name"] for alert in alerts] == ["Yogur", "Leche"]


def test_sugerencia_para_una_alerta(catalog, owner) -> None:
    _seed(
        catalog,
        owner,
        lots=[(5, date(2026, 12, 18)), (5, date(2026, 12, 19))],
        name="Leche",
        barcode="7791234567890",
    )
    _seed(catalog, owner, lots=[(5, date(2026, 12, 20))], name="Pan", barcode="7791234567892")
    refresh_alerts(catalog["products"], catalog["lots"], catalog["alerts"], today=TODAY, now=NOW)

    alert_id = list_open(catalog["alerts"])[0]["alert_id"]
    suggestion = suggest_for_alert(
        catalog["alerts"], catalog["products"], catalog["lots"], alert_id=alert_id, today=TODAY
    )

    assert suggestion is not None
    assert suggestion.margin_pct >= 10


def test_sugerencia_de_alerta_inexistente(catalog) -> None:
    with pytest.raises(NotFoundError):
        suggest_for_alert(
            catalog["alerts"],
            catalog["products"],
            catalog["lots"],
            alert_id="alrt_nada",
            today=TODAY,
        )


def test_guardar_oferta_persiste_los_items(catalog, owner) -> None:
    _seed(catalog, owner, lots=[(5, date(2026, 12, 18))])
    refresh_alerts(catalog["products"], catalog["lots"], catalog["alerts"], today=TODAY, now=NOW)
    alert_id = list_open(catalog["alerts"])[0]["alert_id"]
    suggestion = suggest_for_alert(
        catalog["alerts"], catalog["products"], catalog["lots"], alert_id=alert_id, today=TODAY
    )

    offer = save_offer(
        catalog["offers"],
        catalog["audit"],
        actor=owner,
        suggestion=suggestion,
        name="Combo vencimiento",
        now=NOW,
    )

    assert offer["name"] == "Combo vencimiento"
    assert len(catalog["offers"].list_all()) == 1
    assert offer["items"][0]["product_id"] == suggestion.items[0].product_id


def test_el_empleado_no_puede_guardar_ofertas(catalog, owner, employee) -> None:
    _seed(catalog, owner, lots=[(5, date(2026, 12, 18))])
    refresh_alerts(catalog["products"], catalog["lots"], catalog["alerts"], today=TODAY, now=NOW)
    alert_id = list_open(catalog["alerts"])[0]["alert_id"]
    suggestion = suggest_for_alert(
        catalog["alerts"], catalog["products"], catalog["lots"], alert_id=alert_id, today=TODAY
    )

    with pytest.raises(ForbiddenError):
        save_offer(
            catalog["offers"],
            catalog["audit"],
            actor=employee,
            suggestion=suggestion,
            name="Combo",
            now=NOW,
        )


def test_resolver_saca_la_alerta_de_la_cola(catalog, owner, audit) -> None:
    _seed(catalog, owner, lots=[(5, date(2026, 12, 18))])
    refresh_alerts(catalog["products"], catalog["lots"], catalog["alerts"], today=TODAY, now=NOW)
    alert_id = list_open(catalog["alerts"])[0]["alert_id"]

    resolve_alert(catalog["alerts"], catalog["audit"], actor=owner, alert_id=alert_id, now=NOW)

    assert count_open(catalog["alerts"]) == 0
    assert "ALERT_RESOLVED" in audit.actions
