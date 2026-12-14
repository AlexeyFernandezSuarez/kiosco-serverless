"""Rutas del escáner y de la venta FEFO.

El escáner habla JSON: la cámara detecta un código, se consulta el producto y, si el
empleado confirma, se registra la venta. La consulta no toca stock; la confirmación sí,
y es la que puede fallar con 409 si otra caja se adelantó.

Referencia: `specs/features/003-venta-fefo/spec.md`.
"""

from __future__ import annotations

from datetime import datetime, timezone

from flask import Blueprint, current_app, jsonify, render_template, request

from app.application.sales import lookup, sell
from app.domain.errors import ConflictError, NotFoundError
from app.domain.money import format_cents
from app.domain.sales import business_date
from app.domain.user import Role, User
from app.interfaces.decorators import current_user, require_role

bp = Blueprint("sales", __name__)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _actor() -> User:
    session_user = current_user()
    assert session_user is not None
    return User(
        user_id=session_user.user_id,
        username=session_user.username,
        password_hash="",
        role=session_user.role,
        person_name=session_user.person_name,
    )


def _barcode() -> str:
    payload = request.get_json(silent=True) or {}
    return str(payload.get("barcode") or request.form.get("barcode") or "").strip()


def _repos() -> dict:
    return {
        "products": current_app.extensions["products_repo"],
        "lots": current_app.extensions["lots_repo"],
        "sales": current_app.extensions["sales_repo"],
        "audit": current_app.extensions["audit_repo"],
    }


def _lot_dto(lot) -> dict:
    return {
        "lot_id": lot.lot_id,
        "expiry_date": lot.expiry_date.isoformat(),
        "quantity": lot.quantity,
        "cost_label": format_cents(lot.unit_cost_cents),
    }


@bp.get("/scanner")
@require_role(Role.JEFE, Role.EMPLEADO)
def scanner():
    """Pantalla de escaneo con la cámara del celular."""
    return render_template("scanner.html", user=current_user())


@bp.post("/scanner/lookup")
@require_role(Role.JEFE, Role.EMPLEADO)
def scanner_lookup():
    """Consulta precio, stock y el lote que saldría (no descuenta)."""
    repos = _repos()
    try:
        data = lookup(
            repos["products"], repos["lots"], barcode=_barcode(), today=business_date(_now())
        )
    except NotFoundError as exc:
        return jsonify({"error": exc.message}), exc.status_code

    product = data["product"]
    lot = data["lot"]
    return jsonify(
        {
            "product": {
                "name": product.name,
                "barcode": product.barcode,
                "price_cents": product.sale_price_cents,
                "price_label": format_cents(product.sale_price_cents),
            },
            "stock": data["stock"],
            "lot": _lot_dto(lot) if lot else None,
            "expired_lots": len(data["expired_lots"]),
        }
    )


@bp.post("/venta/confirmar")
@require_role(Role.JEFE, Role.EMPLEADO)
def confirm_sale():
    """Confirma la venta de una unidad del lote FEFO."""
    repos = _repos()
    try:
        result = sell(
            repos["products"],
            repos["lots"],
            repos["sales"],
            repos["audit"],
            actor=_actor(),
            barcode=_barcode(),
            now=_now(),
            today=business_date(_now()),
            source_ip=request.headers.get("X-Forwarded-For", "") or request.remote_addr or "",
        )
    except NotFoundError as exc:
        return jsonify({"error": exc.message}), exc.status_code
    except ConflictError as exc:
        return jsonify({"error": exc.message}), exc.status_code

    sale = result["sale"]
    lot = result["lot"]
    return jsonify(
        {
            "sale": {
                "sale_id": sale.sale_id,
                "revenue_label": format_cents(sale.revenue_cents),
                "cost_label": format_cents(sale.cost_cents),
                "business_date": sale.business_date.isoformat(),
            },
            "lot": _lot_dto(lot),
            "expired_lots": len(result["expired_lots"]),
        }
    )
