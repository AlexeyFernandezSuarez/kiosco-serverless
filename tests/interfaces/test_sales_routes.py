"""Pruebas de contrato HTTP del escáner y la venta (spec 003)."""

from __future__ import annotations

from datetime import date, datetime, timezone

from app.application.catalog import create_product, create_supplier, receive_purchase

NOW = datetime(2026, 12, 14, 15, 0, tzinfo=timezone.utc)


def login(client, username: str = "juan", password: str = "empleado-123"):
    return client.post("/index", data={"username": username, "password": password})


def _seed(catalog, owner):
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
        quantity=2,
        unit_cost_cents=1_100,
        expiry_date=date(2026, 12, 20),
        received_on=date(2026, 12, 14),
        now=NOW,
    )


def test_el_empleado_puede_abrir_el_escaner(client) -> None:
    login(client)

    response = client.get("/scanner")

    assert response.status_code == 200
    assert "Vender" in response.get_data(as_text=True)


def test_lookup_devuelve_producto_y_lote(client, catalog, owner) -> None:
    login(client)
    _seed(catalog, owner)

    response = client.post("/scanner/lookup", json={"barcode": "7791234567890"})

    assert response.status_code == 200
    data = response.get_json()
    assert data["product"]["name"] == "Leche entera 1L"
    assert data["lot"]["expiry_date"] == "2026-12-20"
    assert data["stock"] == 2


def test_lookup_de_codigo_inexistente_responde_404(client) -> None:
    login(client)

    response = client.post("/scanner/lookup", json={"barcode": "0000000000000"})

    assert response.status_code == 404


def test_confirmar_venta_descuenta_stock(client, catalog, owner) -> None:
    login(client)
    _seed(catalog, owner)

    response = client.post("/venta/confirmar", json={"barcode": "7791234567890"})

    assert response.status_code == 200
    assert response.get_json()["sale"]["revenue_label"] == "15,00"
    assert catalog["lots"].list_by_product(catalog["lots"]._items[0].product_id)[0].quantity == 1


def test_segunda_venta_cuando_queda_una_unidad(client, catalog, owner) -> None:
    login(client)
    _seed(catalog, owner)

    assert client.post("/venta/confirmar", json={"barcode": "7791234567890"}).status_code == 200
    assert client.post("/venta/confirmar", json={"barcode": "7791234567890"}).status_code == 200

    response = client.post("/venta/confirmar", json={"barcode": "7791234567890"})

    assert response.status_code == 409


def test_la_pantalla_de_venta_carga_el_lector_de_camara(client) -> None:
    """Sin barcode.js, `window.BarcodeScanner` no existe y la cámara no arranca."""
    login(client, "juan", "empleado-123")

    html = client.get("/scanner").get_data(as_text=True)

    assert "javascript/barcode.js" in html
    assert "javascript/scanner.js" in html


def test_la_pantalla_de_venta_carga_el_detector_para_ios(client) -> None:
    """Sin BarcodeDetector (iOS) se carga ZXing; el cargador debe estar en la página."""
    login(client, "juan", "empleado-123")

    html = client.get("/scanner").get_data(as_text=True)

    assert "javascript/detector_extra.js" in html
