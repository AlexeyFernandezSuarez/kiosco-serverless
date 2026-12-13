"""Punto de entrada de la aplicación Flask.

Este módulo construye la app y la expone como `app` para que el servidor WSGI
local y el adaptador de Lambda (`Mangum`) usen la misma instancia. No contiene
lógica de negocio: solo cablea configuración, extensiones, blueprints y manejadores
de error.

En Lambda el objeto `handler` es el que invoca API Gateway.
"""

from __future__ import annotations

from flask import Flask

from app.config import Config


def create_app(config: Config | None = None) -> Flask:
    """Crea y configura la aplicación Flask.

    Args:
        config: configuración explícita (útil en pruebas). Si es `None`, se lee del
            entorno con `Config.from_env()`.

    Returns:
        Flask: aplicación lista para servir.
    """
    cfg = config or Config.from_env()

    app = Flask(__name__, static_folder="static", template_folder="templates")
    app.config.update(
        SECRET_KEY=cfg.secret_key,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=cfg.session_cookie_secure,
    )

    # TODO(new-ai-project): registrar Flask-WTF (CSRFProtect) y los blueprints de
    # auth, catálogo, ventas, alertas y reportes. Ver specs/features/001..005.
    # TODO(new-ai-project): registrar manejadores de error que traduzcan las
    # excepciones de dominio a códigos HTTP (401, 403, 409, 422).
    return app


# TODO(new-ai-project): exponer `handler = Mangum(app)` para Lambda una vez que
# Mangum esté en requirements.txt (ver specs/constitution/tech-stack.md).
