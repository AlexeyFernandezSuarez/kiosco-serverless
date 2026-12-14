"""Aritmética de dinero en centavos.

Regla del proyecto: los montos son enteros en centavos. No se usan `float` en ningún
punto del camino (ni en la base, ni en el dominio, ni en la API); el formateo ocurre
solo al mostrar.

Referencia: `specs/features/002-catalogo-lotes/spec.md` (FR-2).
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

from app.domain.errors import ValidationError


def parse_cents(raw: str | int, field: str | None = None) -> int:
    """Convierte un monto escrito por una persona a centavos.

    Acepta `"1234"`, `"1234.5"`, `"1.234,50"` y `"$ 1.234,50"`. Se usa `Decimal` para
    no arrastrar el error binario de `float` en valores como `0.1`.

    Args:
        raw: monto en pesos, con o sin separadores.
        field: campo del formulario, para mostrar el error junto al control.

    Returns:
        int: monto en centavos.

    Raises:
        ValidationError: si el texto no es un número o es negativo.
    """
    text = str(raw).strip().replace("$", "").replace(" ", "")
    if not text:
        raise ValidationError("Falta el monto.", field=field)

    # Formato local: punto de miles y coma decimal. Si hay ambas, la última manda.
    if "," in text and "." in text:
        text = text.replace(".", "").replace(",", ".")
    elif "," in text:
        text = text.replace(",", ".")

    try:
        value = Decimal(text)
    except ArithmeticError as exc:
        raise ValidationError(f"Monto inválido: {raw!r}", field=field) from exc

    if value < 0:
        raise ValidationError("El monto no puede ser negativo.", field=field)

    return int((value * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def format_cents(cents: int) -> str:
    """Formatea centavos como monto con dos decimales y separador de miles.

    Args:
        cents: monto en centavos.

    Returns:
        str: por ejemplo `"1.234,50"`.
    """
    sign = "-" if cents < 0 else ""
    units, remainder = divmod(abs(int(cents)), 100)
    return f"{sign}{units:,}".replace(",", ".") + f",{remainder:02d}"


def apply_margin(cost_cents: int, margin_pct: int) -> int:
    """Calcula el precio de venta a partir del costo y el margen.

    Args:
        cost_cents: costo unitario en centavos.
        margin_pct: margen en porcentaje entero (30 significa 30 %).

    Returns:
        int: precio de venta en centavos, redondeado half-up.

    Raises:
        ValidationError: si el costo o el margen son negativos.
    """
    if cost_cents < 0 or margin_pct < 0:
        raise ValidationError("Costo y margen no pueden ser negativos.")
    factor = Decimal(100 + margin_pct) / Decimal(100)
    return int((Decimal(cost_cents) * factor).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
