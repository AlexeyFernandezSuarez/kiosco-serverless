"""Configuración de la aplicación, leída del entorno.

Se mantiene fuera de las capas de dominio y aplicación a propósito: el dominio no
debe saber si corre en Lambda, en un contenedor o en una laptop. Toda la
configuración entra por variables de entorno y este módulo es el único lugar que
las conoce.
"""

from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Config:
    """Configuración inmutable de la aplicación.

    Atributos:
        secret_key: clave para firmar la cookie de sesión y los tokens CSRF.
        table_name: tabla de DynamoDB donde vive todo el estado transaccional.
        lake_bucket: bucket S3 del data lake (Parquet).
        static_bucket: bucket S3 con los estáticos del frontend.
        region: región de AWS.
        session_cookie_secure: `True` en producción; `False` solo en local por HTTP.
        csrf_enabled: permite desactivar CSRF en pruebas; nunca en producción.
        alert_email: destinatario de los avisos del batch (opcional).
    """

    secret_key: str
    table_name: str = "kiosco"
    lake_bucket: str = ""
    static_bucket: str = ""
    region: str = "us-east-1"
    session_cookie_secure: bool = True
    csrf_enabled: bool = True
    alert_email: str = ""

    @classmethod
    def from_env(cls) -> Config:
        """Construye la configuración desde variables de entorno.

        Falla rápido con `RuntimeError` si falta `SECRET_KEY`: un valor por defecto
        en producción es una vulnerabilidad, no una comodidad.

        Returns:
            Config: instancia validada.

        Raises:
            RuntimeError: si falta una variable obligatoria.
        """
        secret_key = os.environ.get("SECRET_KEY", "")
        if not secret_key:
            raise RuntimeError("Falta SECRET_KEY en el entorno.")

        return cls(
            secret_key=secret_key,
            table_name=os.environ.get("TABLE_NAME", "kiosco"),
            lake_bucket=os.environ.get("LAKE_BUCKET", ""),
            static_bucket=os.environ.get("STATIC_BUCKET", ""),
            region=os.environ.get("AWS_REGION", "us-east-1"),
            session_cookie_secure=os.environ.get("SESSION_COOKIE_SECURE", "true").lower()
            != "false",
            csrf_enabled=os.environ.get("CSRF_ENABLED", "true").lower() != "false",
            alert_email=os.environ.get("ALERT_EMAIL", ""),
        )
