"""Pruebas de la aritmética de dinero (spec 002, FR-2)."""

from __future__ import annotations

import pytest

from app.domain.errors import ValidationError
from app.domain.money import apply_margin, format_cents, parse_cents


def test_entero_se_interpreta_como_pesos() -> None:
    assert parse_cents("1234") == 123_400


def test_formato_local_con_miles_y_coma_decimal() -> None:
    assert parse_cents("1.234,50") == 123_450
    assert parse_cents("$ 1.234,50") == 123_450


def test_punto_decimal_estilo_ingles() -> None:
    assert parse_cents("1234.5") == 123_450


def test_monto_negativo_se_rechaza() -> None:
    with pytest.raises(ValidationError):
        parse_cents("-10")


def test_texto_invalido_se_rechaza() -> None:
    with pytest.raises(ValidationError):
        parse_cents("diez")


def test_formatea_centavos_con_dos_decimales() -> None:
    assert format_cents(123_450) == "1.234,50"
    assert format_cents(5) == "0,05"
    assert format_cents(0) == "0,00"


def test_margen_sobre_costo() -> None:
    assert apply_margin(1_000, 30) == 1_300
    assert apply_margin(1_000, 0) == 1_000


def test_margen_redondea_half_up() -> None:
    # 333 * 1.5 = 499.5 → 500 (no 499 por truncado)
    assert apply_margin(333, 50) == 500


def test_margen_negativo_se_rechaza() -> None:
    with pytest.raises(ValidationError):
        apply_margin(1_000, -5)
