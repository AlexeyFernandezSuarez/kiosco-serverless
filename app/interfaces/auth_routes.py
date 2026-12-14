"""Rutas de sesión: login, logout, alta de personal y tableros por rol.

La ruta no decide reglas: llama a los casos de uso y traduce el resultado a HTTP.
Los errores de dominio ya traen su código; el manejador global los convierte.
"""

from __future__ import annotations

from datetime import datetime, timezone

from flask import (
    Blueprint,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from app.application.auth import (
    SessionUser,
    authenticate,
    register_employee,
)
from app.application.auth import (
    logout as logout_use_case,
)
from app.application.dashboard import summary as dashboard_summary
from app.domain.errors import DomainError
from app.domain.money import format_cents
from app.domain.sales import business_date
from app.domain.user import Role
from app.interfaces.decorators import SESSION_STARTED_AT, current_user, require_role

bp = Blueprint("auth", __name__)

LANDING_BY_ROLE = {
    Role.JEFE: "auth.dashboard_jefe",
    Role.EMPLEADO: "sales.scanner",
}


def _now() -> datetime:
    """Momento actual en UTC. Se aísla para poder falsearlo en pruebas."""
    return datetime.now(timezone.utc)


def _source_ip() -> str:
    """IP de origen, respetando el proxy si existe."""
    forwarded = request.headers.get("X-Forwarded-For", "")
    return (forwarded.split(",")[0].strip() if forwarded else request.remote_addr) or ""


def _users():
    return current_app.extensions["users_repo"]


def _audit():
    return current_app.extensions["audit_repo"]


def _start_session(user) -> None:
    """Reinicia la sesión y guarda solo lo necesario (rota el identificador)."""
    session_user = SessionUser.from_user(user)
    session.clear()
    session["user_id"] = session_user.user_id
    session["username"] = session_user.username
    session["role"] = session_user.role.value
    session["person_name"] = session_user.person_name
    session["session_version"] = session_user.session_version
    session[SESSION_STARTED_AT] = _now().isoformat()


def _landing_url(user: SessionUser) -> str:
    return url_for(LANDING_BY_ROLE[user.role])


@bp.get("/")
def root():
    """Entrada: manda al tablero si hay sesión, al login si no."""
    user = current_user()
    if user is not None:
        return redirect(_landing_url(user))
    return redirect(url_for("auth.index"))


@bp.route("/index", methods=["GET", "POST"])
def index():
    """Formulario de login y autenticación (FR-1, FR-2)."""
    user = current_user()
    if request.method == "GET" and user is not None:
        return redirect(_landing_url(user))

    if request.method == "POST":
        try:
            authenticated = authenticate(
                _users(),
                _audit(),
                username=request.form.get("username", ""),
                password=request.form.get("password", ""),
                now=_now(),
                source_ip=_source_ip(),
            )
        except DomainError as error:
            # El aviso genérico no dice cuál dato falló: se muestra junto a la
            # contraseña, que es el único campo que la persona puede corregir.
            return (
                render_template(
                    "index.html",
                    errors={"password": error.message},
                    values=request.form,
                ),
                error.status_code,
            )
        _start_session(authenticated)
        return redirect(_landing_url(SessionUser.from_user(authenticated)))

    return render_template("index.html", errors={}, values=None)


@bp.post("/logout")
def logout():
    """Cierra la sesión y deja el registro de auditoría (FR-6)."""
    user = current_user()
    if user is not None:
        logout_use_case(_audit(), user=user, now=_now(), source_ip=_source_ip())
    session.clear()
    flash("Cerraste sesión.", "info")
    return redirect(url_for("auth.index"))


@bp.route("/register", methods=["GET", "POST"])
@require_role(Role.JEFE)
def register():
    """Alta de personal. Solo el dueño (FR-4)."""
    if request.method == "POST":
        try:
            register_employee(
                _users(),
                _audit(),
                actor=_current_domain_user(),
                username=request.form.get("username", ""),
                password=request.form.get("password", ""),
                person_name=request.form.get("person_name", ""),
                role=request.form.get("role", Role.EMPLEADO.value),
                phone=request.form.get("phone", ""),
                now=_now(),
                source_ip=_source_ip(),
            )
        except DomainError as error:
            return (
                render_template(
                    "register.html",
                    user=current_user(),
                    errors={error.field or "username": error.message},
                    values=request.form,
                ),
                error.status_code,
            )
        flash("Empleado creado.", "success")
        return redirect(url_for("auth.register"))

    return render_template("register.html", user=current_user(), errors={}, values=request.form)


def _current_domain_user():
    """Reconstruye el `User` del actor para pasarlo a los casos de uso.

    La sesión solo guarda el rol y el id; para auditar y autorizar alcanza, pero el
    caso de uso recibe un `User` para no duplicar la regla de autorización.
    """
    from app.domain.user import User

    session_user = current_user()
    assert session_user is not None  # garantizado por @require_role
    return User(
        user_id=session_user.user_id,
        username=session_user.username,
        password_hash="",
        role=session_user.role,
        person_name=session_user.person_name,
    )


@bp.get("/dashboard/jefe")
@require_role(Role.JEFE)
def dashboard_jefe():
    """Tablero del dueño: stock bajo, vencimientos y ventas del día."""
    data = dashboard_summary(
        current_app.extensions["products_repo"],
        current_app.extensions["lots_repo"],
        current_app.extensions["alerts_repo"],
        current_app.extensions["sales_repo"],
        today=business_date(_now()),
        now=_now(),
    )
    return render_template(
        "dashboard_jefe.html",
        user=current_user(),
        data=data,
        money=format_cents,
    )


@bp.get("/rol_empleado")
@require_role(Role.EMPLEADO, Role.JEFE)
def rol_empleado():
    """Pantalla de ventas del empleado."""
    return render_template("rol_empleado.html", user=current_user())
