"""Decoradores de sesión y roles.

La autorización vive acá y no en las plantillas: ocultar un botón no es seguridad.
Cada ruta protegida declara qué rol necesita y la comprobación se prueba con el
cliente de pruebas de Flask.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from functools import wraps
from typing import Any

from flask import abort, jsonify, redirect, request, session, url_for

from app.application.auth import SessionUser
from app.domain.user import Role, normalise_role, session_expired

SESSION_STARTED_AT = "started_at"


def current_user() -> SessionUser | None:
    """Reconstruye el usuario desde la sesión firmada, o `None` si no hay sesión."""
    user_id = session.get("user_id")
    role = session.get("role")
    if not user_id or not role:
        return None
    return SessionUser(
        user_id=user_id,
        username=session.get("username", ""),
        role=normalise_role(role),
        person_name=session.get("person_name", ""),
        session_version=int(session.get("session_version", 1)),
    )


def _session_is_valid() -> bool:
    """Comprueba que la sesión exista y no haya caducado (FR-7)."""
    if current_user() is None:
        return False
    started_raw = session.get(SESSION_STARTED_AT)
    if not started_raw:
        return False
    try:
        started_at = datetime.fromisoformat(started_raw)
    except ValueError:
        return False
    return not session_expired(started_at, datetime.now(UTC))


def _wants_json() -> bool:
    """Detecta si la petición espera JSON (API) o HTML (pantalla)."""
    return request.path.startswith("/api") or request.accept_mimetypes.best == "application/json"


def _deny(status: int, message: str):
    """Responde 401/403 en JSON o redirige al login según el tipo de petición."""
    if status == 401 and not _wants_json():
        return redirect(url_for("auth.index"))
    if _wants_json():
        return jsonify({"error": message}), status
    abort(status, description=message)


def login_required(view: Callable[..., Any]) -> Callable[..., Any]:
    """Exige sesión válida; si caducó, la limpia y pide login otra vez."""

    @wraps(view)
    def wrapper(*args: Any, **kwargs: Any):
        if _session_is_valid():
            return view(*args, **kwargs)
        session.clear()
        return _deny(401, "Sesión vencida o inexistente.")

    return wrapper


def require_role(*roles: Role) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Exige sesión válida y uno de los roles indicados.

    Args:
        *roles: roles autorizados.

    Returns:
        Decorador que envuelve la vista.
    """

    def decorator(view: Callable[..., Any]) -> Callable[..., Any]:
        @wraps(view)
        def wrapper(*args: Any, **kwargs: Any):
            if not _session_is_valid():
                session.clear()
                return _deny(401, "Sesión vencida o inexistente.")
            user = current_user()
            if user is None or user.role not in roles:
                return _deny(403, "No tenés permiso para esta acción.")
            return view(*args, **kwargs)

        return wrapper

    return decorator
