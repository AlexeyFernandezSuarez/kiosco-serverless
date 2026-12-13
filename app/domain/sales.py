"""Reglas de venta y de rotación FEFO.

FEFO (*first expired, first out*) no es una preferencia: es la regla que evita que el
producto se venza en la góndola. Acá se decide **qué lote sale**, con una función
pura que no toca la base y se prueba con fechas inyectadas.

Referencia: `specs/features/003-venta-fefo/spec.md` (FR-1, FR-3, FR-5, FR-6).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

from app.domain.catalog import Lot, Product

# La fecha comercial es la del kiosco, no UTC: a las 23:00 de Buenos Aires la fecha
# UTC ya es la del día siguiente y el reporte del día quedaría partido.
#
# Se usa un huso fijo UTC-3 en vez de `zoneinfo`: Argentina no aplica horario de verano
# desde 2009 y `zoneinfo` depende de la base de zonas del sistema, que en Windows no
# existe (obligaría a instalar `tzdata` solo por esto).
BUSINESS_TZ = timezone(timedelta(hours=-3), "America/Argentina/Buenos_Aires")


@dataclass(frozen=True)
class SaleLine:
    """Línea de venta con el costo congelado del lote consumido."""

    product_id: str
    lot_id: str
    units: int
    price_cents: int
    cost_cents: int


@dataclass(frozen=True)
class Sale:
    """Venta confirmada."""

    sale_id: str
    user_id: str
    product_id: str
    units: int
    revenue_cents: int
    cost_cents: int
    business_date: date
    at: datetime


@dataclass(frozen=True)
class FefoSelection:
    """Resultado de aplicar FEFO sobre los lotes de un producto."""

    lot: Lot | None
    skipped_expired: list[Lot]


def business_date(now: datetime) -> date:
    """Devuelve la fecha comercial del kiosco para un instante dado."""
    return now.astimezone(BUSINESS_TZ).date()


def choose_lot(lots: list[Lot], today: date) -> FefoSelection:
    """Elige el lote que debe salir.

    Ordena por vencimiento, ignora lotes sin stock y **saltea los vencidos**, que se
    devuelven aparte para poder reportarlos (FR-6).

    Args:
        lots: lotes del producto (en cualquier orden).
        today: fecha comercial del kiosco.

    Returns:
        FefoSelection: lote elegido (o `None`) y lotes vencidos salteados.
    """
    skipped: list[Lot] = []
    for lot in sorted(lots, key=lambda item: (item.expiry_date, item.lot_id)):
        if lot.quantity <= 0:
            continue
        if lot.expiry_date < today:
            skipped.append(lot)
            continue
        return FefoSelection(lot=lot, skipped_expired=skipped)
    return FefoSelection(lot=None, skipped_expired=skipped)


def build_sale(
    *,
    sale_id: str,
    product: Product,
    lot: Lot,
    user_id: str,
    now: datetime,
) -> tuple[Sale, SaleLine]:
    """Construye la venta y su línea con los precios del momento.

    Args:
        sale_id: identificador generado.
        product: producto vendido (de acá sale el precio).
        lot: lote consumido (de acá sale el costo real).
        user_id: quién vende.
        now: momento de la venta.

    Returns:
        tuple[Sale, SaleLine]: cabecera y línea listas para persistir.
    """
    line = SaleLine(
        product_id=product.product_id,
        lot_id=lot.lot_id,
        units=1,
        price_cents=product.sale_price_cents,
        cost_cents=lot.unit_cost_cents,
    )
    sale = Sale(
        sale_id=sale_id,
        user_id=user_id,
        product_id=product.product_id,
        units=1,
        revenue_cents=product.sale_price_cents,
        cost_cents=lot.unit_cost_cents,
        business_date=business_date(now),
        at=now,
    )
    return sale, line
