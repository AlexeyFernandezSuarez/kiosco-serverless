"""Pruebas de contrato HTTP de la autenticación (spec 001).

Se usa el cliente de pruebas de Flask: se ejercitan rutas, sesión, redirecciones y
códigos de error sin levantar un servidor.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.config import Config
from app.domain.audit import AuditAction
from app.main import create_app


def login(client, username: str, password: str):
    """Helper: envía el formulario de login."""
    return client.post("/index", data={"username": username, "password": password})


def test_login_de_empleado_redirige_a_ventas(client) -> None:
    """FR-1: cada rol aterriza en su pantalla."""
    response = login(client, "juan", "empleado-123")

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/scanner")


def test_login_de_duenio_redirige_al_tablero(client) -> None:
    """FR-1: el dueño va al tablero."""
    response = login(client, "rosa", "duenio-1234")

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/dashboard/jefe")


def test_login_invalido_responde_401_y_no_revela(client) -> None:
    """FR-2: 401 con mensaje genérico."""
    response = login(client, "juan", "clave-mala-1")

    assert response.status_code == 401
    assert "Usuario o contraseña incorrectos." in response.get_data(as_text=True)


def test_empleado_no_entra_al_tablero_del_duenio(client) -> None:
    """FR-4: el rol se valida en servidor."""
    login(client, "juan", "empleado-123")

    response = client.get("/dashboard/jefe")

    assert response.status_code == 403


def test_sin_sesion_las_rutas_protegidas_redirigen_al_login(client) -> None:
    """Sin sesión no se ve el alta de personal."""
    response = client.get("/register")

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/index")


def test_duenio_puede_ver_el_alta_de_personal(client) -> None:
    """El dueño sí entra al formulario de alta."""
    login(client, "rosa", "duenio-1234")

    response = client.get("/register")

    assert response.status_code == 200


def test_alta_de_empleado_desde_el_formulario(client, users) -> None:
    """El formulario crea el usuario y lo deja disponible para login."""
    login(client, "rosa", "duenio-1234")

    response = client.post(
        "/register",
        data={
            "person_name": "Ana",
            "username": "ana",
            "password": "clave-ana-1",
            "role": "EMPLEADO",
            "phone": "",
        },
    )

    assert response.status_code == 302
    assert users.get_by_username("ana") is not None


def test_logout_limpia_la_sesion_y_audita(client, audit) -> None:
    """FR-6: cerrar sesión deja rastro y deja de permitir el acceso."""
    login(client, "juan", "empleado-123")

    response = client.post("/logout")

    assert response.status_code == 302
    assert AuditAction.LOGOUT in audit.actions
    assert client.get("/scanner").status_code == 302


def test_sesion_caducada_pide_login_otra_vez(client) -> None:
    """FR-7: a las 8 horas la sesión deja de valer."""
    login(client, "juan", "empleado-123")

    with client.session_transaction() as session:
        session["started_at"] = (datetime.now(timezone.utc) - timedelta(hours=9)).isoformat()

    response = client.get("/scanner")

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/index")


def test_usuario_eliminado_pierde_la_sesion(client, users) -> None:
    """Una sesión abierta no sobrevive al borrado del usuario.

    La cookie está firmada del lado del cliente: sin esta comprobación, un empleado
    dado de baja seguiría entrando hasta que caducara la sesión.
    """
    login(client, "juan", "empleado-123")
    assert client.get("/scanner").status_code == 200

    users._items.pop("juan")

    response = client.get("/scanner")

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/index")


def test_usuario_deshabilitado_pierde_la_sesion(client, users) -> None:
    """Deshabilitar a un empleado corta su sesión en la siguiente petición."""
    from dataclasses import replace

    login(client, "juan", "empleado-123")
    users.put(replace(users.get_by_username("juan"), status="INACTIVO"))

    assert client.get("/scanner").status_code == 302


def test_csrf_obligatorio_cuando_esta_activo(users, audit) -> None:
    """FR-5: sin token, un POST se rechaza con 400."""
    app = create_app(
        Config(secret_key="clave", csrf_enabled=True, session_cookie_secure=False),
        users_repo=users,
        audit_repo=audit,
    )
    app.config.update(TESTING=True)
    client = app.test_client()

    response = client.post("/index", data={"username": "juan", "password": "empleado-123"})

    assert response.status_code == 400


def test_las_paginas_html_no_se_cachean(client) -> None:
    """Un formulario cacheado trae un token CSRF viejo (bug reportado por el usuario)."""
    response = client.get("/index")

    assert response.headers["Cache-Control"].startswith("no-store")


def test_el_token_csrf_no_caduca_por_tiempo(app) -> None:
    """El login puede quedar abierto en el mostrador: la sesión marca el límite real."""
    assert app.config["WTF_CSRF_TIME_LIMIT"] is None


def test_el_duenio_ve_el_tablero_con_resumen(client) -> None:
    """La pantalla de entrada muestra ventas del día, reposición y vencimientos."""
    login(client, "rosa", "duenio-1234")

    response = client.get("/dashboard/jefe")
    html = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "Ventas de hoy" in html
    assert "Sin productos" in html
    assert "Por vencer" in html


def test_el_alta_de_personal_conserva_la_navegacion(client) -> None:
    """La pantalla de alta de personal mantiene barra inferior y salida de sesión."""
    login(client, "rosa", "duenio-1234")

    html = client.get("/register").get_data(as_text=True)

    assert "Salir" in html
    assert 'class="bottomnav"' in html
    assert "Administración" in html


def test_el_login_fallido_marca_el_campo_de_la_contrasena(client) -> None:
    """FR-6: el aviso genérico se muestra junto a la contraseña."""
    response = login(client, "juan", "clave-mala-1")
    html = response.get_data(as_text=True)

    assert response.status_code == 401
    assert 'id="error-password"' in html
    assert 'value="juan"' in html


def test_el_alta_de_personal_muestra_el_error_junto_al_campo(client) -> None:
    login(client, "rosa", "duenio-1234")

    response = client.post(
        "/register",
        data={
            "person_name": "Ana Gómez",
            "username": "ana",
            "password": "corta",
            "role": "EMPLEADO",
            "phone": "",
        },
    )
    html = response.get_data(as_text=True)

    assert response.status_code == 422
    assert 'id="error-password"' in html
    assert 'value="ana"' in html
