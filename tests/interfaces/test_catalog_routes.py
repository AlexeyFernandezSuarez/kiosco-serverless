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


def test_el_error_de_codigo_se_muestra_junto_al_campo(client) -> None:
    """FR-6: el mensaje va junto al control, no solo en el aviso general."""
    login(client)

    response = client.post("/productos", data={**PRODUCT_FORM, "barcode": "123"})
    html = response.get_data(as_text=True)

    assert response.status_code == 422
    assert 'id="error-barcode"' in html
    assert 'aria-invalid="true"' in html
    assert "8 y 14 dígitos" in html
    assert "Revisá los datos marcados." in html


def test_el_formulario_conserva_lo_escrito_al_fallar(client) -> None:
    """Un error no debe obligar a reescribir todo el formulario."""
    login(client)

    response = client.post(
        "/productos", data={**PRODUCT_FORM, "barcode": "123", "name": "Yerba 1kg"}
    )
    html = response.get_data(as_text=True)

    assert 'value="Yerba 1kg"' in html
    assert 'value="123"' in html


def test_el_error_de_vencimiento_apunta_al_campo(client, catalog) -> None:
    login(client)
    client.post("/productos", data=PRODUCT_FORM)
    client.post(
        "/proveedores",
        data={"business_name": "Distribuidora Sur", "tax_id": "30-12345678-9", "phone": ""},
    )
    supplier = catalog["suppliers"].list_all()[0]

    response = client.post(
        "/registrar_compra",
        data={
            "barcode": "7791234567890",
            "supplier_id": supplier.supplier_id,
            "quantity": "5",
            "unit_cost": "1000",
            "expiry": "2020-01-01",
            "location": "góndola A",
        },
    )
    html = response.get_data(as_text=True)

    assert response.status_code == 422
    assert 'id="error-expiry"' in html
    assert "anterior a la fecha de recepción" in html


def test_el_error_de_precio_aparece_en_la_fila_del_producto(client, catalog) -> None:
    login(client)
    client.post("/productos", data=PRODUCT_FORM)
    product = catalog["products"].get_by_barcode("7791234567890")

    response = client.post(
        "/precios", data={"product_id": product.product_id, "price": "no-es-un-precio"}
    )
    html = response.get_data(as_text=True)

    assert response.status_code == 422
    assert f'id="error-price-{product.product_id}"' in html


def test_el_catalogo_vacio_dice_que_hacer(client) -> None:
    login(client)

    html = client.get("/productos").get_data(as_text=True)

    assert "Todavía no hay productos cargados." in html
    assert "Cargá el primero" in html


def test_precios_sin_productos_muestra_estado_vacio(client) -> None:
    login(client)

    html = client.get("/precios").get_data(as_text=True)

    assert "Todavía no hay productos para cambiar de precio." in html
    assert "Cargá un producto" in html


def test_proveedores_sin_datos_muestra_estado_vacio(client) -> None:
    login(client)

    html = client.get("/proveedores").get_data(as_text=True)

    assert "Todavía no hay proveedores." in html
    assert "sin proveedor no se puede registrar una compra" in html


def test_vencimientos_sin_alertas_muestra_estado_vacio(client) -> None:
    login(client)

    html = client.get("/alerta_vencimiento").get_data(as_text=True)

    assert "Nada por vencer por ahora." in html
    assert "0 alertas abiertas" in html


def test_la_compra_permite_escanear_el_codigo(client) -> None:
    """FR-8: la compra tiene el mismo lector de cámara que el alta de producto."""
    login(client)

    html = client.get("/registrar_compra").get_data(as_text=True)

    assert "javascript/barcode.js" in html
    assert "javascript/camara_campo.js" in html
    assert 'data-camara="#barcode"' in html
    assert 'id="purchase-scan-stage"' in html


def test_el_alta_de_producto_usa_el_componente_comun(client) -> None:
    login(client)

    html = client.get("/productos").get_data(as_text=True)

    assert "javascript/camara_campo.js" in html
    assert 'data-camara="#barcode"' in html
