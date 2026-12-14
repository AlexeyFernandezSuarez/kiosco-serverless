"""Pruebas de las reglas puras de usuario (spec 001)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from app.domain.errors import ValidationError
from app.domain.user import (
    MIN_PASSWORD_LENGTH,
    Role,
    hash_password,
    normalise_role,
    session_expired,
    verify_password,
)


def test_normaliza_rol_con_espacios_y_minusculas() -> None:
    """Un rol en minúsculas con espacios sigue siendo el mismo rol."""
    assert normalise_role("  jefe ") is Role.JEFE
    assert normalise_role("empleado") is Role.EMPLEADO


def test_rol_desconocido_es_un_error_no_un_valor_por_defecto() -> None:
    """Un rol corrupto no debe degradar a empleado: se rechaza."""
    with pytest.raises(ValidationError):
        normalise_role("administrador")


def test_hash_pbkdf2_y_verificacion() -> None:
    """El hash usa pbkdf2:sha256 y verifica correctamente."""
    hashed = hash_password("clave-segura-1")

    assert hashed.startswith("pbkdf2:sha256:")
    assert verify_password("clave-segura-1", hashed)
    assert not verify_password("otra-clave-1", hashed)


def test_hash_corrupto_no_lanza_y_devuelve_falso() -> None:
    """Un hash guardado mal no debe tumbar el login con un 500."""
    assert verify_password("clave", "texto-que-no-es-un-hash") is False
    assert verify_password("clave", "") is False


def test_contrasena_corta_se_rechaza() -> None:
    """La política mínima se valida antes de hashear."""
    with pytest.raises(ValidationError):
        hash_password("corta1")


def test_contrasena_sin_numeros_se_rechaza() -> None:
    """Se exige mezcla de letras y números."""
    with pytest.raises(ValidationError):
        hash_password("sololetras")


def test_contrasena_en_el_limite_se_acepta() -> None:
    """Justo en el mínimo, con letra y número, debe pasar."""
    password = "a1" + "x" * (MIN_PASSWORD_LENGTH - 2)
    assert verify_password(password, hash_password(password))


def test_sesion_vigente_y_caducada() -> None:
    """La caducidad es absoluta: 8 horas desde el inicio."""
    now = datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc)

    assert not session_expired(now - timedelta(hours=7), now)
    assert session_expired(now - timedelta(hours=8), now)
    assert session_expired(now - timedelta(hours=9), now)
