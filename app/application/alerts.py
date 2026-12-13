"""Casos de uso de alertas de vencimiento y combos.

La generación de alertas es **idempotente**: la clave se deriva del lote, así que
refrescar la pantalla dos veces no duplica la cola ni genera correos repetidos.

Referencia: `specs/features/004-alertas-ofertas/spec.md`.
"""

from __future__ import annotations

from datetime import date, datetime

from app.application.auth import new_id
from app.application.ports import (
    AlertRepository,
    AuditRepository,
    LotRepository,
    OfferRepository,
    ProductRepository,
)
from app.domain.alerts import (
    DEFAULT_WINDOW_DAYS,
    ComboItem,
    ComboSuggestion,
    build_alert_id,
    should_alert,
    suggest_combo,
)
from app.domain.audit import AuditAction, AuditRecord
from app.domain.catalog import Lot
from app.domain.errors import ForbiddenError, NotFoundError
from app.domain.user import Role, User


def refresh_alerts(
    products: ProductRepository,
    lots: LotRepository,
    alerts: AlertRepository,
    *,
    today: date,
    now: datetime,
    window_days: int = DEFAULT_WINDOW_DAYS,
) -> int:
    """Crea las alertas que falten para los lotes por vencer.

    Args:
        products: repositorio de productos (para el nombre).
        lots: repositorio de lotes.
        alerts: repositorio de alertas.
        today: fecha comercial.
        now: momento del refresco.
        window_days: ventana en días.

    Returns:
        int: cantidad de alertas nuevas.
    """
    created = 0
    for product in products.list_all():
        for lot in lots.list_by_product(product.product_id):
            if not should_alert(lot, today, window_days):
                continue
            if alerts.get(build_alert_id(lot.lot_id)) is not None:
                continue
            alerts.put(
                {
                    "alert_id": build_alert_id(lot.lot_id),
                    "lot_id": lot.lot_id,
                    "product_id": product.product_id,
                    "product_name": product.name,
                    "expiry_date": lot.expiry_date,
                    "quantity": lot.quantity,
                    "status": "OPEN",
                    "created_at": now,
                }
            )
            created += 1
    return created


def list_open(alerts: AlertRepository) -> list[dict]:
    """Lista las alertas abiertas, ordenadas por vencimiento."""
    return sorted(alerts.list_open(), key=lambda alert: alert["expiry_date"])


def count_open(alerts: AlertRepository) -> int:
    """Cuenta las alertas abiertas (para el indicador del tablero)."""
    return len(alerts.list_open())


def suggest_for_alert(
    alerts: AlertRepository,
    products: ProductRepository,
    lots: LotRepository,
    *,
    alert_id: str,
    today: date,
    window_days: int = DEFAULT_WINDOW_DAYS,
) -> ComboSuggestion | None:
    """Genera un combo para una alerta concreta.

    Args:
        alerts: repositorio de alertas.
        products: repositorio de productos.
        lots: repositorio de lotes.
        alert_id: alerta seleccionada.
        today: fecha comercial.
        window_days: ventana para elegir acompañantes.

    Returns:
        ComboSuggestion | None: propuesta, o `None` si no hay margen posible.

    Raises:
        NotFoundError: si la alerta no existe.
    """
    alert = alerts.get(alert_id)
    if alert is None:
        raise NotFoundError("Esa alerta no existe.")

    product = products.get(alert["product_id"])
    if product is None:
        raise NotFoundError("El producto de la alerta ya no existe.")

    alert_lot = next(
        (lot for lot in lots.list_by_product(alert["product_id"]) if lot.lot_id == alert["lot_id"]),
        None,
    )
    if alert_lot is None:
        raise NotFoundError("El lote de la alerta ya no existe.")

    item = ComboItem(
        product_id=product.product_id,
        lot_id=alert_lot.lot_id,
        name=product.name,
        price_cents=product.sale_price_cents,
        cost_cents=alert_lot.unit_cost_cents,
        expiry_date=alert_lot.expiry_date,
    )

    # Acompañantes: otros productos con stock que también vencen pronto.
    extras: list[ComboItem] = []
    for other in products.list_all():
        if other.product_id == product.product_id:
            continue
        for lot in lots.list_by_product(other.product_id):
            if lot.quantity <= 0 or not should_alert(lot, today, window_days):
                continue
            extras.append(
                ComboItem(
                    product_id=other.product_id,
                    lot_id=lot.lot_id,
                    name=other.name,
                    price_cents=other.sale_price_cents,
                    cost_cents=lot.unit_cost_cents,
                    expiry_date=lot.expiry_date,
                )
            )
    extras.sort(key=lambda candidate: candidate.expiry_date)

    return suggest_combo(item, extras)


def save_offer(
    offers: OfferRepository,
    audit: AuditRepository,
    *,
    actor: User,
    suggestion: ComboSuggestion,
    name: str,
    now: datetime,
    source_ip: str = "",
) -> dict:
    """Guarda una oferta a partir de un combo sugerido.

    Args:
        offers: repositorio de ofertas.
        audit: repositorio de auditoría.
        actor: usuario que guarda (dueño).
        suggestion: combo propuesto.
        name: nombre comercial de la oferta.
        now: momento del guardado.
        source_ip: IP de origen.

    Returns:
        dict: oferta persistida.

    Raises:
        ForbiddenError: si el actor no es dueño (FR-5, la decisión es del dueño).
    """
    if actor.role is not Role.JEFE:
        raise ForbiddenError("Solo el dueño puede guardar ofertas.")

    offer = {
        "offer_id": new_id("ofr"),
        "name": name.strip() or "Combo oferta",
        "combo_price_cents": suggestion.combo_price_cents,
        "cost_cents": suggestion.cost_cents,
        "margin_pct": suggestion.margin_pct,
        "items": [
            {"product_id": item.product_id, "lot_id": item.lot_id, "name": item.name}
            for item in suggestion.items
        ],
        "created_at": now,
    }
    offers.put(offer)
    audit.append(
        AuditRecord(actor.user_id, AuditAction.OFFER_CREATED, offer["offer_id"], now, source_ip)
    )
    return offer


def resolve_alert(
    alerts: AlertRepository,
    audit: AuditRepository,
    *,
    actor: User,
    alert_id: str,
    now: datetime,
    source_ip: str = "",
) -> None:
    """Marca una alerta como atendida.

    Raises:
        NotFoundError: si la alerta no existe.
    """
    if alerts.get(alert_id) is None:
        raise NotFoundError("Esa alerta no existe.")
    alerts.resolve(alert_id)
    audit.append(AuditRecord(actor.user_id, AuditAction.ALERT_RESOLVED, alert_id, now, source_ip))


__all__ = [
    "count_open",
    "list_open",
    "refresh_alerts",
    "resolve_alert",
    "save_offer",
    "suggest_for_alert",
    "Lot",
]
