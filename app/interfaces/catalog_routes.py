"""Rutas del catálogo: productos, proveedores, compras y precios.

La ruta valida el formulario y llama al caso de uso; no decide reglas de negocio.
Los errores previstos se muestran con su código HTTP real (409 para duplicados,
422 para datos inválidos) y los de autorización suben al manejador global (403).
"""

from __future__ import annotations

from datetime import date, datetime, timezone

from flask import (
    Blueprint,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)

from app.application.catalog import (
    change_price,
    create_product,
    create_supplier,
    list_products_with_stock,
    receive_purchase,
)
from app.domain.errors import ConflictError, NotFoundError, ValidationError
from app.domain.money import format_cents, parse_cents
from app.domain.user import Role, User
from app.interfaces.decorators import current_user, require_role

bp = Blueprint("catalog", __name__)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _ip() -> str:
    forwarded = request.headers.get("X-Forwarded-For", "")
    return (forwarded.split(",")[0].strip() if forwarded else request.remote_addr) or ""


def _repos() -> dict:
    return {
        "products": current_app.extensions["products_repo"],
        "suppliers": current_app.extensions["suppliers_repo"],
        "lots": current_app.extensions["lots_repo"],
        "audit": current_app.extensions["audit_repo"],
    }


def _actor() -> User:
    """Reconstruye el actor desde la sesión para pasarlo a los casos de uso."""
    session_user = current_user()
    assert session_user is not None  # garantizado por @require_role
    return User(
        user_id=session_user.user_id,
        username=session_user.username,
        password_hash="",
        role=session_user.role,
        person_name=session_user.person_name,
    )


@bp.route("/productos", methods=["GET", "POST"])
@require_role(Role.JEFE, Role.EMPLEADO)
def products():
    """Lista el catálogo; el alta la valida el caso de uso (solo dueño)."""
    repos = _repos()
    status = 200

    if request.method == "POST":
        try:
            create_product(
                repos["products"],
                repos["audit"],
                actor=_actor(),
                barcode=request.form.get("barcode", ""),
                name=request.form.get("name", ""),
                category=request.form.get("category", ""),
                cost_cents=parse_cents(request.form.get("cost", "0")),
                margin_pct=int(request.form.get("margin", "0") or 0),
                sale_price_cents=(
                    parse_cents(request.form["price"]) if request.form.get("price") else None
                ),
                now=_now(),
                source_ip=_ip(),
            )
        except ValueError:
            flash("El margen debe ser un número entero.", "error")
            status = 422
        except (ValidationError, ConflictError, NotFoundError) as exc:
            flash(exc.message, "error")
            status = exc.status_code
        else:
            flash("Producto creado.", "success")
            return redirect(url_for("catalog.products"))

    rows = list_products_with_stock(repos["products"], repos["lots"])
    return (
        render_template(
            "productos.html",
            user=current_user(),
            rows=rows,
            money=format_cents,
            can_create=current_user().role is Role.JEFE,
        ),
        status,
    )


@bp.get("/admin")
@require_role(Role.JEFE)
def admin():
    """Menú de las tareas poco frecuentes: precios, proveedores y personal."""
    return render_template("admin.html", user=current_user())


@bp.route("/proveedores", methods=["GET", "POST"])
@require_role(Role.JEFE)
def suppliers():
    """Lista y crea proveedores (solo dueño)."""
    repos = _repos()
    status = 200

    if request.method == "POST":
        try:
            create_supplier(
                repos["suppliers"],
                repos["audit"],
                actor=_actor(),
                business_name=request.form.get("business_name", ""),
                tax_id=request.form.get("tax_id", ""),
                phone=request.form.get("phone", ""),
                now=_now(),
                source_ip=_ip(),
            )
        except (ValidationError, ConflictError, NotFoundError) as exc:
            flash(exc.message, "error")
            status = exc.status_code
        else:
            flash("Proveedor creado.", "success")
            return redirect(url_for("catalog.suppliers"))

    return (
        render_template(
            "proveedores.html", user=current_user(), suppliers=repos["suppliers"].list_all()
        ),
        status,
    )


@bp.route("/registrar_compra", methods=["GET", "POST"])
@require_role(Role.JEFE, Role.EMPLEADO)
def purchase():
    """Registra la recepción de un lote (compra)."""
    repos = _repos()
    status = 200

    if request.method == "POST":
        try:
            receive_purchase(
                repos["products"],
                repos["suppliers"],
                repos["lots"],
                repos["audit"],
                actor=_actor(),
                barcode=request.form.get("barcode", ""),
                supplier_id=request.form.get("supplier_id", ""),
                quantity=int(request.form.get("quantity", "0") or 0),
                unit_cost_cents=parse_cents(request.form.get("unit_cost", "0")),
                expiry_date=date.fromisoformat(request.form.get("expiry", "")),
                received_on=date.today(),
                location=request.form.get("location", ""),
                now=_now(),
                source_ip=_ip(),
            )
        except ValueError:
            flash("Revisá la cantidad y la fecha de vencimiento.", "error")
            status = 422
        except (ValidationError, ConflictError, NotFoundError) as exc:
            flash(exc.message, "error")
            status = exc.status_code
        else:
            flash("Compra registrada: el lote ya está en stock.", "success")
            return redirect(url_for("catalog.purchase"))

    return (
        render_template(
            "registrar_compra.html", user=current_user(), suppliers=repos["suppliers"].list_all()
        ),
        status,
    )


@bp.route("/precios", methods=["GET", "POST"])
@require_role(Role.JEFE)
def prices():
    """Lista productos y permite cambiar el precio (solo dueño)."""
    repos = _repos()
    status = 200

    if request.method == "POST":
        try:
            change_price(
                repos["products"],
                repos["audit"],
                actor=_actor(),
                product_id=request.form.get("product_id", ""),
                sale_price_cents=parse_cents(request.form.get("price", "0")),
                now=_now(),
                source_ip=_ip(),
            )
        except (ValidationError, ConflictError, NotFoundError) as exc:
            flash(exc.message, "error")
            status = exc.status_code
        else:
            flash("Precio actualizado.", "success")
            return redirect(url_for("catalog.prices"))

    return (
        render_template(
            "precios.html",
            user=current_user(),
            products=repos["products"].list_all(),
            money=format_cents,
        ),
        status,
    )
