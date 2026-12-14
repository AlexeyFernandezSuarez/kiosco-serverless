"""Punto de entrada de la aplicación Flask.

Construye la app y la expone como `app` para el servidor WSGI local y para el
adaptador de Lambda. En este módulo solo se cablea: configuración, CSRF, repositorios,
blueprints y traducción de errores de dominio a HTTP.
"""

from __future__ import annotations

import os

from flask import Flask, jsonify, render_template, request
from flask_wtf.csrf import CSRFProtect

from app.application.ports import AuditRepository, UserRepository
from app.config import Config
from app.domain.errors import DomainError
from app.infrastructure.dynamodb import build_table
from app.infrastructure.repositories.alerts import DynamoAlertRepository, DynamoOfferRepository
from app.infrastructure.repositories.audit import DynamoAuditRepository
from app.infrastructure.repositories.catalog import (
    DynamoLotRepository,
    DynamoProductRepository,
    DynamoSupplierRepository,
)
from app.infrastructure.repositories.sales import DynamoSaleRepository
from app.infrastructure.repositories.users import DynamoUserRepository
from app.interfaces.alerts_routes import bp as alerts_bp
from app.interfaces.auth_routes import bp as auth_bp
from app.interfaces.catalog_routes import bp as catalog_bp
from app.interfaces.sales_routes import bp as sales_bp

CSRF = CSRFProtect()


def _asset_version(carpeta: str) -> str:
    """Versión de los estáticos para invalidar la caché tras cada despliegue.

    Se toma la fecha de modificación más reciente del árbol `static`. El valor se
    agrega como `?v=` a CSS y JavaScript: sin esto, un navegador puede seguir
    ejecutando una copia vieja después de corregir un archivo.
    """
    try:
        ultimo = max(
            os.path.getmtime(os.path.join(raiz, nombre))
            for raiz, _, nombres in os.walk(carpeta)
            for nombre in nombres
        )
        return str(int(ultimo))
    except ValueError:
        return "1"


def create_app(
    config: Config | None = None,
    users_repo: UserRepository | None = None,
    audit_repo: AuditRepository | None = None,
    catalog_repos: dict | None = None,
) -> Flask:
    """Crea y configura la aplicación.

    Args:
        config: configuración explícita (pruebas). Si es `None`, se lee del entorno.
        users_repo: repositorio de usuarios; si es `None`, se usa DynamoDB.
        audit_repo: repositorio de auditoría; si es `None`, se usa DynamoDB.
        catalog_repos: repositorios de catálogo (`products`, `suppliers`, `lots`);
            si es `None`, se usan los de DynamoDB.

    Returns:
        Flask: aplicación lista para servir.
    """
    cfg = config or Config.from_env()

    app = Flask(__name__, static_folder="static", template_folder="templates")
    app.jinja_env.globals["asset_v"] = _asset_version(app.static_folder)
    app.config.update(
        SECRET_KEY=cfg.secret_key,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=cfg.session_cookie_secure,
        WTF_CSRF_ENABLED=cfg.csrf_enabled,
        # CloudFront reescribe el Host al del origen (`execute-api`), así que el
        # chequeo de referer de Flask-WTF compara hosts distintos y rechaza el POST.
        # El token CSRF se sigue validando; solo se desactiva la comprobación de
        # referer, que es la que depende de que el proxy preserve el Host.
        WTF_CSRF_SSL_STRICT=False,
        # El formulario de login puede quedar abierto en el mostrador durante horas.
        # Con el límite por defecto (1 h) el token caducaba y el empleado veía
        # "The CSRF token has expired". La firma sigue atada a la SECRET_KEY y a la
        # sesión; el control de duración real es el TTL de 8 h de la sesión.
        WTF_CSRF_TIME_LIMIT=None,
    )

    CSRF.init_app(app)

    # Los repositorios se inyectan para poder probar sin AWS. En producción se
    # construyen una sola vez por contenedor de Lambda (fuera del handler).
    if users_repo is None or audit_repo is None or catalog_repos is None:
        table = build_table(cfg.table_name, cfg.region)
        users_repo = users_repo or DynamoUserRepository(table)
        audit_repo = audit_repo or DynamoAuditRepository(table)
        catalog_repos = catalog_repos or {
            "products": DynamoProductRepository(table),
            "suppliers": DynamoSupplierRepository(table),
            "lots": DynamoLotRepository(table),
            "sales": DynamoSaleRepository(table),
            "alerts": DynamoAlertRepository(table),
            "offers": DynamoOfferRepository(table),
        }
    app.extensions["users_repo"] = users_repo
    app.extensions["audit_repo"] = audit_repo
    app.extensions["products_repo"] = catalog_repos["products"]
    app.extensions["suppliers_repo"] = catalog_repos["suppliers"]
    app.extensions["lots_repo"] = catalog_repos["lots"]
    app.extensions["sales_repo"] = catalog_repos["sales"]
    app.extensions["alerts_repo"] = catalog_repos["alerts"]
    app.extensions["offers_repo"] = catalog_repos["offers"]

    @app.after_request
    def avoid_stale_pages(response):
        """Las páginas HTML no se cachean: un formulario viejo trae un token viejo."""
        if response.mimetype == "text/html":
            response.headers["Cache-Control"] = "no-store, max-age=0"
        return response

    app.register_blueprint(auth_bp)
    app.register_blueprint(catalog_bp)
    app.register_blueprint(sales_bp)
    app.register_blueprint(alerts_bp)

    _register_error_handlers(app)
    return app


def _wants_json() -> bool:
    return request.path.startswith("/api") or request.accept_mimetypes.best == "application/json"


def _register_error_handlers(app: Flask) -> None:
    """Traduce errores de dominio y HTTP a respuestas coherentes."""

    @app.errorhandler(DomainError)
    def handle_domain_error(error: DomainError):
        if _wants_json():
            return jsonify({"error": error.message, "code": error.code}), error.status_code
        return (
            render_template("error.html", title="No se pudo completar", detail=error.message),
            error.status_code,
        )

    @app.errorhandler(403)
    def handle_forbidden(error):
        if _wants_json():
            return jsonify({"error": "No tenés permiso para esta acción."}), 403
        return render_template(
            "error.html", title="Sin permiso", detail="Tu rol no permite esta acción."
        ), 403

    @app.errorhandler(404)
    def handle_not_found(error):
        if _wants_json():
            return jsonify({"error": "No encontrado."}), 404
        return render_template(
            "error.html", title="No encontrado", detail="La página no existe."
        ), 404


# TODO(new-ai-project): exponer `handler = Mangum(app)` cuando se despliegue en
# Lambda. Requiere Mangum instalado (ya está en requirements.txt).
