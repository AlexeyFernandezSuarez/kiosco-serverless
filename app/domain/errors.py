"""Errores de dominio y su traducción a HTTP.

La capa de interfaz no decide códigos de estado a mano: cada error de dominio ya
declara el `status_code` que le corresponde. Así una ruta nueva no puede inventar
un 500 para un caso previsto.
"""

from __future__ import annotations


class DomainError(Exception):
    """Error previsto del negocio.

    Args:
        message: texto apto para el usuario final (en español).
        field: nombre del campo del formulario al que pertenece el error, si lo hay.
            La interfaz lo usa para mostrarlo junto al control y no solo arriba.
    """

    code = "domain_error"
    status_code = 400

    def __init__(self, message: str, field: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.field = field


class ValidationError(DomainError):
    """Dato de entrada inválido (rol desconocido, contraseña débil, monto negativo)."""

    code = "validation_error"
    status_code = 422


class AuthError(DomainError):
    """Credenciales inválidas o sesión inexistente.

    El mensaje es genérico a propósito: no debe revelar si el usuario existe.
    """

    code = "auth_error"
    status_code = 401


class ForbiddenError(DomainError):
    """El usuario está autenticado pero su rol no permite la acción."""

    code = "forbidden"
    status_code = 403


class NotFoundError(DomainError):
    """El recurso pedido no existe."""

    code = "not_found"
    status_code = 404


class ConflictError(DomainError):
    """El recurso ya existe o el estado cambió (usuario duplicado, stock agotado)."""

    code = "conflict"
    status_code = 409
