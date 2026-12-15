from datetime import date, timedelta

from app.domain.audit import AuditAction


def login(client, username="rosa", password="duenio-1234"):
    return client.post("/index", data={"username": username, "password": password})


def create_supplier(client, catalog):
    response = client.post(
        "/proveedores",
        data={
            "business_name": "Distribuidora de prueba",
            "tax_id": "30-12345678-9",
            "phone": "2657000000",
        },
    )
    assert response.status_code == 302
    return catalog["suppliers"].list_all()[0]


def endpoint(supplier):
    return f"/proveedores/{supplier.supplier_id}/eliminar"


def test_baja_proveedor_oculta_y_audita(client, catalog, audit):
    login(client)
    supplier = create_supplier(client, catalog)
    assert "Confirmar eliminación" in client.get("/proveedores").get_data(as_text=True)
    assert client.post(endpoint(supplier)).status_code == 302
    assert catalog["suppliers"].list_all() == []
    stored = catalog["suppliers"].get(supplier.supplier_id)
    assert stored is not None and not stored.active
    assert stored.business_name == supplier.business_name
    assert AuditAction.SUPPLIER_DEACTIVATED in audit.actions
    assert supplier.business_name not in client.get("/proveedores").get_data(as_text=True)
    assert supplier.supplier_id not in client.get("/registrar_compra").get_data(as_text=True)


def test_baja_conserva_lote_e_impide_nuevas_compras(client, catalog):
    login(client)
    supplier = create_supplier(client, catalog)
    barcode = "7791234567890"
    assert (
        client.post(
            "/productos",
            data={
                "barcode": barcode,
                "name": "Leche",
                "category": "LACTEOS",
                "cost": "1000",
                "margin": "30",
                "price": "",
            },
        ).status_code
        == 302
    )
    product = catalog["products"].get_by_barcode(barcode)
    purchase = {
        "barcode": barcode,
        "supplier_id": supplier.supplier_id,
        "quantity": "5",
        "unit_cost": "1000",
        "expiry": (date.today() + timedelta(days=30)).isoformat(),
        "location": "A",
    }
    assert client.post("/registrar_compra", data=purchase).status_code == 302
    before = catalog["lots"].list_by_product(product.product_id)
    assert len(before) == 1 and before[0].quantity == 5
    assert client.post(endpoint(supplier)).status_code == 302
    assert client.post("/registrar_compra", data=purchase).status_code == 404
    assert catalog["lots"].list_by_product(product.product_id) == before


def test_baja_solo_post_y_solo_duenio(client, catalog):
    login(client)
    supplier = create_supplier(client, catalog)
    assert client.get(endpoint(supplier)).status_code == 405
    login(client, "juan", "empleado-123")
    assert client.post(endpoint(supplier)).status_code == 403
    assert catalog["suppliers"].get(supplier.supplier_id).active


def test_baja_inexistente_o_repetida(client, catalog):
    login(client)
    assert client.post("/proveedores/no-existe/eliminar").status_code == 404
    supplier = create_supplier(client, catalog)
    assert client.post(endpoint(supplier)).status_code == 302
    assert client.post(endpoint(supplier)).status_code == 404
