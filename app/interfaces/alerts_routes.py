"""Rutas de alertas de vencimiento y ofertas.

La vista refresca las alertas antes de mostrarlas (idempotente). El combo se calcula
siempre en el servidor: el precio que ve el dueño y el que se guarda salen del mismo
cálculo, no de un valor que viajó por el navegador.

Referencia: `specs/features/004-alertas-ofertas/spec.md`.
"""

from __future__ import annotations

from datetime import datetime, timezone

from flask import (
    Blueprint,
    current_app,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    url_for,
)

from app.application.alerts import (
    count_open,
    list_open,
    refresh_alerts,
    resolve_alert,
    save_offer,
    suggest_for_alert,
)
from app.domain.errors import DomainError, NotFoundError
from app.domain.money import format_cents
from app.domain.sales import business_date
from app.domain.user import Role, User
from app.interfaces.decorators import current_user, require_role

bp = Blueprint("alerts", __name__)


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


def _repos() -> dict:
    return {
        "products": current_app.extensions["products_repo"],
        "lots": current_app.extensions["lots_repo"],
        "alerts": current_app.extensions["alerts_repo"],
        "offers": current_app.extensions["offers_repo"],
        "audit": current_app.extensions["audit_repo"],
    }


@bp.get("/alerta_vencimiento")
@require_role(Role.JEFE, Role.EMPLEADO)
def expiry_alerts():
    """Lista de productos por vencer y cola de alertas abiertas."""
    repos = _repos()
    today = business_date(_now())
    refresh_alerts(repos["products"], repos["lots"], repos["alerts"], today=today, now=_now())

    alerts = list_open(repos["alerts"])
    for alert in alerts:
        alert["days_left"] = (alert["expiry_date"] - today).days

    return render_template(
        "alerta_vencimiento.html",
        user=current_user(),
        alerts=alerts,
        total=count_open(repos["alerts"]),
        can_decide=current_user().role is Role.JEFE,
    )


@bp.post("/api/oferta_candidatos/<alert_id>")
@require_role(Role.JEFE)
def offer_candidates(alert_id: str):
    """Calcula un combo para la alerta y lo devuelve sin guardarlo."""
    repos = _repos()
    try:
        suggestion = suggest_for_alert(
            repos["alerts"],
            repos["products"],
            repos["lots"],
            alert_id=alert_id,
            today=business_date(_now()),
        )
    except NotFoundError as exc:
        return jsonify({"error": exc.message}), exc.status_code

    if suggestion is None:
        # FR-4: se dice explícitamente que no hay combo rentable.
        return jsonify(
            {"possible": False, "message": "No hay un combo que cubra el costo con margen."}
        )

    return jsonify(
        {
            "possible": True,
            "combo_price_cents": suggestion.combo_price_cents,
            "combo_price_label": format_cents(suggestion.combo_price_cents),
            "cost_label": format_cents(suggestion.cost_cents),
            "margin_pct": suggestion.margin_pct,
            "items": [
                {"name": item.name, "price_label": format_cents(item.price_cents)}
                for item in suggestion.items
            ],
        }
    )


@bp.post("/ofertas/guardar")
@require_role(Role.JEFE)
def save():
    """Recalcula el combo y guarda la oferta (el precio no se confía al navegador)."""
    repos = _repos()
    alert_id = request.form.get("alert_id", "")
    try:
        suggestion = suggest_for_alert(
            repos["alerts"],
            repos["products"],
            repos["lots"],
            alert_id=alert_id,
            today=business_date(_now()),
        )
        if suggestion is None:
            flash("Ese combo no cubre el costo. No se guardó nada.", "error")
            return redirect(url_for("alerts.expiry_alerts"))
        save_offer(
            repos["offers"],
            repos["audit"],
            actor=_actor(),
            suggestion=suggestion,
            name=request.form.get("name", ""),
            now=_now(),
            source_ip=request.remote_addr or "",
        )
    except DomainError as exc:
        flash(exc.message, "error")
        return redirect(url_for("alerts.expiry_alerts"))

    flash(f"Oferta guardada con margen {suggestion.margin_pct} %.", "success")
    return redirect(url_for("alerts.expiry_alerts"))


@bp.post("/alertas/<alert_id>/resolver")
@require_role(Role.JEFE)
def resolve(alert_id: str):
    """Marca la alerta como atendida."""
    repos = _repos()
    try:
        resolve_alert(
            repos["alerts"],
            repos["audit"],
            actor=_actor(),
            alert_id=alert_id,
            now=_now(),
            source_ip=request.remote_addr or "",
        )
    except DomainError as exc:
        flash(exc.message, "error")
    else:
        flash("Alerta marcada como atendida.", "success")
    return redirect(url_for("alerts.expiry_alerts"))
