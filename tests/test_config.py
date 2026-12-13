"""Pruebas de la configuración.

Se elige `Config` como primera prueba porque no depende de Flask, ni de AWS, ni de
red: si esto falla, el problema es del entorno, no del sistema.
"""

from __future__ import annotations

import pytest

from app.config import Config


def test_falla_sin_secret_key(monkeypatch: pytest.MonkeyPatch) -> None:
    """Sin `SECRET_KEY` la aplicación no debe arrancar.

    Un valor por defecto sería una vulnerabilidad silenciosa: la sesión quedaría
    firmada con una clave conocida.
    """
    monkeypatch.delenv("SECRET_KEY", raising=False)

    with pytest.raises(RuntimeError):
        Config.from_env()


def test_lee_variables_de_entorno(monkeypatch: pytest.MonkeyPatch) -> None:
    """Las variables del entorno se mapean a la configuración esperada."""
    monkeypatch.setenv("SECRET_KEY", "clave-de-prueba")
    monkeypatch.setenv("TABLE_NAME", "kiosco-test")
    monkeypatch.setenv("LAKE_BUCKET", "lake-test")
    monkeypatch.setenv("STATIC_BUCKET", "static-test")
    monkeypatch.setenv("SESSION_COOKIE_SECURE", "false")

    config = Config.from_env()

    assert config.secret_key == "clave-de-prueba"
    assert config.table_name == "kiosco-test"
    assert config.lake_bucket == "lake-test"
    assert config.session_cookie_secure is False
