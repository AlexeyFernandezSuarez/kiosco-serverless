"""Resumen del tablero del dueño.

Junta tres cosas que se miran todos los días y que hoy estaban en pantallas distintas:
qué se está por agotar, qué se está por vencer y cuánto se vendió hoy.

Es una función de aplicación: lee de los repositorios y devuelve un diccionario listo
para la plantilla. No calcula reglas nuevas; reutiliza las de stock, alertas y ventas.
"""

from __future__ import annotations

from datetime import date

from app.application.alerts import list_open, refresh_alerts
from app.application.catalog import list_products_with_stock
from app.application.ports import AlertRepository, LotRepository, ProductRepository, SaleRepository
from app.domain.alerts import DEFAULT_WINDOW_DAYS

LOW_STOCK_THRESHOLD = 5
MAX_LIST = 5


def summary(
    products: ProductRepository,
    lots: LotRepository,
    alerts: AlertRepository,
    sales: SaleRepository,
    *,
    today: date,
    now,
    window_days: int = DEFAULT_WINDOW_DAYS,
) -> dict:
    """Arma el resumen que ve el dueño al entrar.

    Args:
        products: repositorio de productos.
        lots: repositorio de lotes.
        alerts: repositorio de alertas.
        sales: repositorio de ventas.
        today: fecha comercial.
        now: momento del cálculo (para crear las alertas que falten).
        window_days: ventana de vencimientos.

    Returns:
        dict: conteos, listas cortas y totales del día.
    """
    # Refrescar acá es idempotente y evita que el dueño vea la cola desactualizada.
    refresh_alerts(products, lots, alerts, today=today, now=now, window_days=window_days)

    rows = list_products_with_stock(products, lots)
    low_stock = sorted(
        (row for row in rows if row["stock"] <= LOW_STOCK_THRESHOLD),
        key=lambda row: row["stock"],
    )

    open_alerts = list_open(alerts)
    for alert in open_alerts:
        alert["days_left"] = (alert["expiry_date"] - today).days

    today_sales = sales.list_by_date(today)

    return {
        "products": len(rows),
        "low_stock_count": len(low_stock),
        "low_stock": [
            {"name": row["product"].name, "qty": row["stock"]} for row in low_stock[:MAX_LIST]
        ],
        "alerts_count": len(open_alerts),
        "alerts": [
            {
                "product_name": alert["product_name"],
                "expiry_date": alert["expiry_date"].isoformat(),
                "days_left": alert["days_left"],
            }
            for alert in open_alerts[:MAX_LIST]
        ],
        "today": {
            "sales": len(today_sales),
            "units": sum(int(sale.get("units", 0)) for sale in today_sales),
            "revenue_cents": sum(int(sale.get("revenue_cents", 0)) for sale in today_sales),
        },
    }
