"""Pruebas de los casos de uso de autenticación (spec 001)."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from app.application.auth import authenticate, register_employee, require_role
from app.domain.audit import AuditAction
from app.domain.errors import AuthError, ConflictError, ForbiddenError, ValidationError
from app.domain.user import Role, User

NOW = datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc)


def test_login_correcto_devuelve_usuario_y_audita(users, audit, employee) -> None:
    """Un login válido devuelve el usuario y deja un registro LOGIN."""
    result = authenticate(
        users, audit, username="juan", password="empleado-123", now=NOW, source_ip="10.0.0.1"
    )

    assert result.username == "juan"
    assert audit.actions == [AuditAction.LOGIN]
    assert audit.records[0].source_ip == "10.0.0.1"


def test_password_incorrecta_da_error_generico(users, audit) -> None:
    """Credenciales inválidas: 401 y registro LOGIN_FAILED."""
    with pytest.raises(AuthError) as error:
        authenticate(users, audit, username="juan", password="incorrecta-1", now=NOW)

    assert str(error.value) == "Usuario o contraseña incorrectos."
    assert audit.actions == [AuditAction.LOGIN_FAILED]


def test_usuario_inexistente_da_el_mismo_error(users, audit) -> None:
    """No se revela si el usuario existe: mismo mensaje y misma auditoría."""
    with pytest.raises(AuthError) as error:
        authenticate(users, audit, username="fantasma", password="cualquiera-1", now=NOW)

    assert str(error.value) == "Usuario o contraseña incorrectos."
    assert audit.actions == [AuditAction.LOGIN_FAILED]
    assert audit.records[0].actor == "anon"


def test_usuario_inactivo_no_entra_aunque_la_clave_sea_correcta(users, audit) -> None:
    """FR-8: un usuario INACTIVO se comporta como credenciales inválidas."""
    users.put(
        User(
            user_id="usr_off",
            username="baja",
            password_hash=users.get_by_username("juan").password_hash,
            role=Role.EMPLEADO,
            person_name="Baja",
            status="INACTIVO",
        )
    )

    with pytest.raises(AuthError):
        authenticate(users, audit, username="baja", password="empleado-123", now=NOW)


def test_alta_de_empleado_por_duenio(users, audit, owner) -> None:
    """El dueño crea un empleado y la acción queda auditada."""
    created = register_employee(
        users,
        audit,
        actor=owner,
        username="  Nueva ",
        password="clave-nueva-1",
        person_name="Nueva Persona",
        now=NOW,
    )

    assert created.username == "nueva"
    assert created.role is Role.EMPLEADO
    assert created.password_hash.startswith("pbkdf2:sha256:")
    assert users.get_by_username("nueva") is not None
    assert AuditAction.USER_CREATED in audit.actions


def test_empleado_no_puede_dar_de_alta(users, audit, employee) -> None:
    """FR-4: el rol se valida en el caso de uso, no en la plantilla."""
    with pytest.raises(ForbiddenError):
        register_employee(
            users,
            audit,
            actor=employee,
            username="otro",
            password="clave-otro-1",
            person_name="Otro",
            now=NOW,
        )


def test_usuario_duplicado_es_conflicto(users, audit, owner) -> None:
    """No se puede crear dos veces el mismo usuario."""
    with pytest.raises(ConflictError):
        register_employee(
            users,
            audit,
            actor=owner,
            username="juan",
            password="clave-otra-1",
            person_name="Juan",
            now=NOW,
        )


def test_alta_con_contrasena_debil_falla(users, audit, owner) -> None:
    """La política de contraseñas se aplica también en el alta."""
    with pytest.raises(ValidationError):
        register_employee(
            users,
            audit,
            actor=owner,
            username="debil",
            password="corta",
            person_name="Débil",
            now=NOW,
        )


def test_require_role_falla_con_rol_incorrecto() -> None:
    """El guardián de roles rechaza lo que no corresponde."""
    from app.application.auth import SessionUser

    employee = SessionUser("usr_1", "juan", Role.EMPLEADO, "Juan", 1)
    require_role(employee, Role.EMPLEADO, Role.JEFE)

    with pytest.raises(ForbiddenError):
        require_role(employee, Role.JEFE)
