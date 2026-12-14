"""Pruebas de contrato HTTP de alertas y ofertas (spec 004)."""

from __future__ import annotations

from datetime import date, datetime, timezone

from app.application.alerts import list_open, refresh_alerts
from app.application.catalog import create_product, create_supplier, receive_purchase

NOW = datetime(2026, 12, 14, 15, 0, tzinfo=timezone.utc)
TODAY = date(2026, 12, 14)


def login(client, username: str = "rosa", password: str = "duenio-1234"):
    return client.post("/index", data={"username": username, "password": password})


def _seed_expiring(catalog, owner):
    create_product(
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
    receive_purchase(
        catalog["products"],
        catalog["suppliers"],
        catalog["lots"],
        catalog["audit"],
        actor=owner,
        barcode="7791234567890",
        supplier_id=supplier.supplier_id,
        quantity=5,
        unit_cost_cents=900,
        expiry_date=date(2026, 12, 18),
        received_on=TODAY,
        now=NOW,
    )
    refresh_alerts(catalog["products"], catalog["lots"], catalog["alerts"], today=TODAY, now=NOW)
    return list_open(catalog["alerts"])[0]["alert_id"]


def test_el_duenio_ve_la_lista(client, catalog, owner) -> None:
    login(client)
    _seed_expiring(catalog, owner)

    response = client.get("/alerta_vencimiento")

    assert response.status_code == 200
    assert "Leche entera 1L" in response.get_data(as_text=True)


def test_el_empleado_no_puede_pedir_combos(client, catalog, owner) -> None:
    login(client, "juan", "empleado-123")
    alert_id = _seed_expiring(catalog, owner)

    response = client.post(f"/api/oferta_candidatos/{alert_id}")

    assert response.status_code == 403


def test_el_duenio_obtiene_un_combo_posible(client, catalog, owner) -> None:
    login(client)
    alert_id = _seed_expiring(catalog, owner)

    response = client.post(f"/api/oferta_candidatos/{alert_id}")

    assert response.status_code == 200
    data = response.get_json()
    assert data["possible"] is True
    assert data["margin_pct"] >= 10


def test_combo_de_alerta_inexistente_responde_404(client) -> None:
    login(client)

    response = client.post("/api/oferta_candidatos/alrt_nada")

    assert response.status_code == 404


def test_guardar_oferta_desde_el_formulario(client, catalog, owner) -> None:
    login(client)
    alert_id = _seed_expiring(catalog, owner)

    response = client.post(
        "/ofertas/guardar", data={"alert_id": alert_id, "name": "Combo vencimiento"}
    )

    assert response.status_code == 302
    assert len(catalog["offers"].list_all()) == 1


def test_resolver_alerta(client, catalog, owner) -> None:
    login(client)
    alert_id = _seed_expiring(catalog, owner)

    response = client.post(f"/alertas/{alert_id}/resolver")

    assert response.status_code == 302
    assert catalog["alerts"].get(alert_id)["status"] == "RESOLVED"
