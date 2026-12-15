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
    deactivate_supplier,
    list_inventory_by_lot,
    list_products_with_stock,
    receive_purchase,
)
from app.domain.errors import DomainError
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


def _mark(errors: dict[str, str], exc: DomainError, default_field: str) -> None:
    """Anota el error en el campo que corresponde.

    Los errores de dominio traen su campo; si alguno no lo trae (regla que abarca
    varios datos), se muestra en el primer control del formulario.
    """
    errors[exc.field or default_field] = exc.message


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


def _product_numbers(errors: dict[str, str]) -> tuple[int, int | None, int]:
    """Lee costo, precio y margen del alta de producto.

    Anota en `errors` lo que no se pueda leer para que la plantilla lo muestre
    junto al control, en vez de un aviso genérico arriba.

    Returns:
        tuple: (costo en centavos, precio de venta o None, margen entero).
    """
    cost_cents = 0
    sale_price_cents = None
    margin_pct = 0

    try:
        cost_cents = parse_cents(request.form.get("cost", "0"), field="cost")
    except DomainError as exc:
        _mark(errors, exc, "cost")

    price_raw = request.form.get("price", "")
    if price_raw:
        try:
            sale_price_cents = parse_cents(price_raw, field="price")
        except DomainError as exc:
            _mark(errors, exc, "price")

    try:
        margin_pct = int(request.form.get("margin", "0") or 0)
    except ValueError:
        errors["margin"] = "El margen debe ser un número entero."

    return cost_cents, sale_price_cents, margin_pct


def _purchase_numbers(errors: dict[str, str]) -> tuple[int, int, date]:
    """Lee cantidad, costo y vencimiento de la compra, anotando errores por campo."""
    quantity = 0
    unit_cost_cents = 0
    expiry_date = date.min

    try:
        quantity = int(request.form.get("quantity", "0") or 0)
    except ValueError:
        errors["quantity"] = "La cantidad debe ser un número entero."

    try:
        unit_cost_cents = parse_cents(request.form.get("unit_cost", "0"), field="unit_cost")
    except DomainError as exc:
        _mark(errors, exc, "unit_cost")

    try:
        expiry_date = date.fromisoformat(request.form.get("expiry", ""))
    except ValueError:
        errors["expiry"] = "Elegí la fecha de vencimiento."

    return quantity, unit_cost_cents, expiry_date


@bp.route("/productos", methods=["GET", "POST"])
@require_role(Role.JEFE, Role.EMPLEADO)
def products():
    """Lista el catálogo y el inventario por lote."""
    repos = _repos()
    status = 200
    errors: dict[str, str] = {}

    if request.method == "POST":
        cost_cents, sale_price_cents, margin_pct = _product_numbers(errors)

        if errors:
            status = 422
        else:
            try:
                create_product(
                    repos["products"],
                    repos["audit"],
                    actor=_actor(),
                    barcode=request.form.get("barcode", ""),
                    name=request.form.get("name", ""),
                    category=request.form.get("category", ""),
                    cost_cents=cost_cents,
                    margin_pct=margin_pct,
                    sale_price_cents=sale_price_cents,
                    now=_now(),
                    source_ip=_ip(),
                )
            except DomainError as exc:
                _mark(errors, exc, "barcode")
                status = exc.status_code
            else:
                flash("Producto creado.", "success")
                return redirect(url_for("catalog.products"))

        flash("Revisá los datos marcados.", "error")

    # Stock total por producto (consulta original).
    rows = list_products_with_stock(
        repos["products"],
        repos["lots"],
    )

    # NUEVO: inventario detallado por lote.
    inventory = list_inventory_by_lot(
        repos["products"],
        repos["lots"],
        today=date.today(),
    )

    return (
        render_template(
            "productos.html",
            user=current_user(),
            rows=rows,
            inventory=inventory,
            money=format_cents,
            can_create=current_user().role is Role.JEFE,
            errors=errors,
            values=request.form,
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
    errors: dict[str, str] = {}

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
        except DomainError as exc:
            _mark(errors, exc, "business_name")
            status = exc.status_code
            flash("Revisá los datos marcados.", "error")
        else:
            flash("Proveedor creado.", "success")
            return redirect(url_for("catalog.suppliers"))

    return (
        render_template(
            "proveedores.html",
            user=current_user(),
            suppliers=repos["suppliers"].list_all(),
            errors=errors,
            values=request.form,
        ),
        status,
    )


@bp.post("/proveedores/<supplier_id>/eliminar")
@require_role(Role.JEFE)
def delete_supplier(supplier_id: str):
    """Baja lógica: solo POST autorizado; CSRF lo valida la app."""
    repos = _repos()
    try:
        deactivate_supplier(
            repos["suppliers"],
            repos["audit"],
            actor=_actor(),
            supplier_id=supplier_id,
            now=_now(),
            source_ip=_ip(),
        )
    except DomainError as exc:
        flash(exc.message, "error")
        return render_template(
            "proveedores.html",
            user=current_user(),
            suppliers=repos["suppliers"].list_all(),
            errors={},
            values={},
        ), exc.status_code
    flash("Proveedor eliminado del listado. Su historial se conserva.", "success")
    return redirect(url_for("catalog.suppliers"))


@bp.route("/registrar_compra", methods=["GET", "POST"])
@require_role(Role.JEFE, Role.EMPLEADO)
def purchase():
    """Registra la recepción de un lote (compra)."""
    repos = _repos()
    status = 200
    errors: dict[str, str] = {}

    if request.method == "POST":
        quantity, unit_cost_cents, expiry_date = _purchase_numbers(errors)
        if errors:
            status = 422
        else:
            try:
                receive_purchase(
                    repos["products"],
                    repos["suppliers"],
                    repos["lots"],
                    repos["audit"],
                    actor=_actor(),
                    barcode=request.form.get("barcode", ""),
                    supplier_id=request.form.get("supplier_id", ""),
                    quantity=quantity,
                    unit_cost_cents=unit_cost_cents,
                    expiry_date=expiry_date,
                    received_on=date.today(),
                    location=request.form.get("location", ""),
                    now=_now(),
                    source_ip=_ip(),
                )
            except DomainError as exc:
                _mark(errors, exc, "barcode")
                status = exc.status_code
            else:
                flash("Compra registrada: el lote ya está en stock.", "success")
                return redirect(url_for("catalog.purchase"))
        flash("Revisá los datos marcados.", "error")

    return (
        render_template(
            "registrar_compra.html",
            user=current_user(),
            suppliers=repos["suppliers"].list_all(),
            errors=errors,
            values=request.form,
        ),
        status,
    )


@bp.route("/precios", methods=["GET", "POST"])
@require_role(Role.JEFE)
def prices():
    """Lista productos y permite cambiar el precio (solo dueño)."""
    repos = _repos()
    status = 200
    errors: dict[str, str] = {}
    error_product_id = ""
    creating = request.method == "POST" and request.form.get("action") == "create"

    if creating:
        cost_cents, sale_price_cents, margin_pct = _product_numbers(errors)
        fields = {
            key: request.form.get(key, "").strip()
            for key in ("product_type", "brand", "presentation")
        }
        for key, label in (
            ("product_type", "tipo de producto"),
            ("brand", "marca"),
            ("presentation", "presentación"),
        ):
            if not fields[key]:
                errors[key] = f"Ingresá {label}."
        if cost_cents < 0:
            errors["cost"] = "El costo no puede ser negativo."
        if margin_pct < 0:
            errors["margin"] = "El margen no puede ser negativo."
        if errors:
            status = 422
        else:
            try:
                create_product(
                    repos["products"],
                    repos["audit"],
                    actor=_actor(),
                    barcode=request.form.get("barcode", ""),
                    name=" ".join(fields.values()),
                    category=request.form.get("category", ""),
                    cost_cents=cost_cents,
                    margin_pct=margin_pct,
                    sale_price_cents=sale_price_cents,
                    now=_now(),
                    source_ip=_ip(),
                    **fields,
                )
            except DomainError as exc:
                _mark(errors, exc, "barcode")
                status = exc.status_code
            else:
                flash("Producto creado.", "success")
                return redirect(url_for("catalog.prices"))
        flash("Revisá los datos marcados.", "error")
    elif request.method == "POST":
        error_product_id = request.form.get("product_id", "")
        try:
            change_price(
                repos["products"],
                repos["audit"],
                actor=_actor(),
                product_id=error_product_id,
                sale_price_cents=parse_cents(request.form.get("price", "0"), field="price"),
                now=_now(),
                source_ip=_ip(),
            )
        except DomainError as exc:
            _mark(errors, exc, "price")
            status = exc.status_code
            flash("Revisá el precio marcado.", "error")
        else:
            flash("Precio actualizado.", "success")
            return redirect(url_for("catalog.prices"))

    from app.application.price_groups import group_catalog

    products = repos["products"].list_all()
    groups, brand_count, categories = group_catalog(products)
    return (
        render_template(
            "precios.html",
            user=current_user(),
            products=products,
            groups=groups,
            brand_count=brand_count,
            categories=categories,
            money=format_cents,
            errors=errors,
            error_product_id=error_product_id,
            values=request.form,
        ),
        status,
    )


@bp.get("/deposito")
@require_role(Role.JEFE, Role.EMPLEADO)
def deposito():
    """Compatibilidad: Productos y Depósito son la misma pantalla.

    El diseño de Florencia unificó ambas vistas en `/productos`. Esta ruta se
    conserva solo como redirección para no romper enlaces viejos: no existe una
    plantilla `deposito.html` ni se duplica la pantalla.
    """
    return redirect(url_for("catalog.products"))
