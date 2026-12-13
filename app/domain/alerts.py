"""Reglas de alertas de vencimiento y combos de liquidación.

Dos decisiones importantes viven acá y son puras:

1. **Qué es "por vencer"**: una ventana de días sobre la fecha comercial del kiosco.
2. **Qué combo es aceptable**: solo si el precio del combo cubre el costo y deja el
   margen mínimo. Si no se puede, no se propone nada (FR-4). El código original podía
   sugerir combos a pérdida; acá eso es imposible por construcción.

Referencia: `specs/features/004-alertas-ofertas/spec.md`.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime

from app.domain.catalog import Lot
from app.domain.money import apply_margin

DEFAULT_WINDOW_DAYS = 7
DEFAULT_MIN_MARGIN_PCT = 10
DEFAULT_DISCOUNT_PCT = 10


@dataclass(frozen=True)
class ComboItem:
    """Producto candidato a entrar en un combo."""

    product_id: str
    lot_id: str
    name: str
    price_cents: int
    cost_cents: int
    expiry_date: date


@dataclass(frozen=True)
class ComboSuggestion:
    """Combo propuesto con su margen resultante."""

    items: list[ComboItem]
    combo_price_cents: int
    cost_cents: int
    margin_pct: int


def within_window(expiry: date, today: date, window_days: int = DEFAULT_WINDOW_DAYS) -> bool:
    """Indica si un vencimiento cae dentro de la ventana de alerta.

    Args:
        expiry: fecha de vencimiento del lote.
        today: fecha comercial.
        window_days: días hacia adelante.

    Returns:
        bool: `True` si vence entre hoy y hoy + ventana (inclusive).
    """
    return today <= expiry <= date.fromordinal(today.toordinal() + window_days)


def should_alert(lot: Lot, today: date, window_days: int = DEFAULT_WINDOW_DAYS) -> bool:
    """Indica si un lote merece una alerta: tiene stock y vence dentro de la ventana."""
    return lot.quantity > 0 and within_window(lot.expiry_date, today, window_days)


def _round_price(cents: int) -> int:
    """Redondea a múltiplos de 100 centavos: los precios de combo se leen mejor."""
    return max(100, int(round(cents / 100.0)) * 100)


def suggest_combo(
    alert_item: ComboItem,
    extras: list[ComboItem],
    *,
    min_margin_pct: int = DEFAULT_MIN_MARGIN_PCT,
    discount_pct: int = DEFAULT_DISCOUNT_PCT,
) -> ComboSuggestion | None:
    """Propone un combo que liquide el producto por vencer sin vender a pérdida.

    Intenta primero con hasta dos productos acompañantes (para que el combo tenga
    sentido comercial) y, si no alcanza el margen, prueba solo con el producto por
    vencer.

    Args:
        alert_item: producto que está por vencer.
        extras: otros productos disponibles para acompañar (se toman hasta dos).
        min_margin_pct: margen mínimo aceptable sobre el costo.
        discount_pct: descuento sobre la suma de precios individuales.

    Returns:
        ComboSuggestion | None: el combo posible, o `None` si ningún precio cubre el
        costo con el margen mínimo (FR-4).
    """
    attempts = [
        [alert_item, *extras[:2]],
        [alert_item, *extras[:1]],
        [alert_item],
    ]

    for items in attempts:
        cost = sum(item.cost_cents for item in items)
        individual = sum(item.price_cents for item in items)
        discounted = individual * (100 - discount_pct) // 100
        floor = apply_margin(cost, min_margin_pct)
        price = _round_price(max(discounted, floor))

        # El combo tiene que ser más barato que comprar por separado; si el precio
        # mínimo rentable ya no es atractivo, no se propone.
        if price >= individual:
            continue
        if price < floor:
            continue

        margin = 0 if price == 0 else int(round((price - cost) * 100 / price))
        return ComboSuggestion(
            items=items, combo_price_cents=price, cost_cents=cost, margin_pct=margin
        )

    return None


def build_alert_id(lot_id: str) -> str:
    """Clave determinista de la alerta: una sola por lote, repetir no duplica.

    Args:
        lot_id: identificador del lote.

    Returns:
        str: identificador estable de la alerta.
    """
    return f"alrt_{lot_id}"


def alert_is_stale(created_at: datetime, now: datetime, max_days: int = 30) -> bool:
    """Indica si una alerta abierta quedó vieja y conviene cerrarla."""
    return (now - created_at).days > max_days
