"""Pruebas de contrato HTTP del catálogo (spec 002)."""

from __future__ import annotations


def login(client, username: str = "rosa", password: str = "duenio-1234"):
    """Inicia sesión como dueño por defecto."""
    return client.post("/index", data={"username": username, "password": password})


PRODUCT_FORM = {
    "barcode": "7791234567890",
    "name": "Leche entera 1L",
    "category": "lácteos",
    "cost": "1000",
    "margin": "30",
    "price": "",
}


def test_el_empleado_puede_ver_el_catalogo(client) -> None:
    login(client, "juan", "empleado-123")

    response = client.get("/productos")

    assert response.status_code == 200
    assert "Productos" in response.get_data(as_text=True)


def test_el_empleado_no_puede_crear_productos(client) -> None:
    login(client, "juan", "empleado-123")

    response = client.post("/productos", data=PRODUCT_FORM)

    assert response.status_code == 403


def test_el_duenio_crea_un_producto(client, catalog) -> None:
    login(client)

    response = client.post("/productos", data=PRODUCT_FORM)

    assert response.status_code == 302
    assert catalog["products"].get_by_barcode("7791234567890") is not None


def test_codigo_duplicado_responde_409(client) -> None:
    login(client)
    client.post("/productos", data=PRODUCT_FORM)

    response = client.post("/productos", data={**PRODUCT_FORM, "name": "Otra leche"})

    assert response.status_code == 409


def test_precio_invalido_responde_422(client) -> None:
    login(client)

    response = client.post("/productos", data={**PRODUCT_FORM, "cost": "mucho"})

    assert response.status_code == 422


def test_proveedores_solo_para_el_duenio(client) -> None:
    login(client, "juan", "empleado-123")

    response = client.get("/proveedores")

    assert response.status_code == 403


def test_alta_de_proveedor(client, catalog) -> None:
    login(client)

    response = client.post(
        "/proveedores",
        data={"business_name": "Distribuidora Sur", "tax_id": "30-12345678-9", "phone": ""},
    )

    assert response.status_code == 302
    assert len(catalog["suppliers"].list_all()) == 1


def test_compra_sin_proveedor_responde_404(client) -> None:
    login(client)
    client.post("/productos", data=PRODUCT_FORM)

    response = client.post(
        "/registrar_compra",
        data={
            "barcode": "7791234567890",
            "supplier_id": "sup_inexistente",
            "quantity": "5",
            "unit_cost": "1000",
            "expiry": "2027-01-10",
            "location": "góndola A",
        },
    )

    assert response.status_code == 404
