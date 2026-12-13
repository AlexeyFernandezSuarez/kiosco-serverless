"""Fixtures compartidas: dobles de repositorio y app configurada para pruebas.

La regla es que ninguna prueba toque AWS: los repositorios falsos implementan los
mismos métodos que los reales, así que la capa de aplicación no nota la diferencia.
"""

from __future__ import annotations

import pytest

from app.config import Config
from app.domain.audit import AuditRecord
from app.domain.user import Role, User, hash_password
from app.main import create_app


class FakeUserRepository:
    """Doble en memoria del repositorio de usuarios."""

    def __init__(self) -> None:
        self._items: dict[str, User] = {}

    def get_by_username(self, username: str) -> User | None:
        return self._items.get(username)

    def put(self, user: User) -> None:
        self._items[user.username] = user

    def list_by_role(self, role: Role) -> list[User]:
        return [user for user in self._items.values() if user.role is role]


class FakeAuditRepository:
    """Doble en memoria del registro de auditoría."""

    def __init__(self) -> None:
        self.records: list[AuditRecord] = []

    def append(self, record: AuditRecord) -> None:
        self.records.append(record)

    @property
    def actions(self) -> list[str]:
        return [record.action for record in self.records]


@pytest.fixture
def owner() -> User:
    """Dueño activo con contraseña válida."""
    return User(
        user_id="usr_owner",
        username="rosa",
        password_hash=hash_password("duenio-1234"),
        role=Role.JEFE,
        person_name="Rosa",
    )


@pytest.fixture
def employee() -> User:
    """Empleado activo con contraseña válida."""
    return User(
        user_id="usr_employee",
        username="juan",
        password_hash=hash_password("empleado-123"),
        role=Role.EMPLEADO,
        person_name="Juan",
    )


@pytest.fixture
def users(owner: User, employee: User) -> FakeUserRepository:
    """Repositorio con un dueño y un empleado."""
    repository = FakeUserRepository()
    repository.put(owner)
    repository.put(employee)
    return repository


@pytest.fixture
def audit() -> FakeAuditRepository:
    """Auditoría vacía que registra en memoria."""
    return FakeAuditRepository()


@pytest.fixture
def config() -> Config:
    """Configuración de pruebas: sin CSRF y sin cookie segura (HTTP local)."""
    return Config(
        secret_key="clave-de-pruebas",
        table_name="kiosco-test",
        csrf_enabled=False,
        session_cookie_secure=False,
    )


@pytest.fixture
def app(config: Config, users: FakeUserRepository, audit: FakeAuditRepository):
    """Aplicación con repositorios falsos inyectados."""
    application = create_app(config, users_repo=users, audit_repo=audit)
    application.config.update(TESTING=True)
    return application


@pytest.fixture
def client(app):
    """Cliente de pruebas de Flask."""
    return app.test_client()
