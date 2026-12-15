"""Fixtures compartidas: dobles de repositorio y app configurada para pruebas.

La regla es que ninguna prueba toque AWS: los repositorios falsos implementan los
mismos métodos que los reales, así que la capa de aplicación no nota la diferencia.
"""

from __future__ import annotations

import os
from dataclasses import replace

import pytest

from app.config import Config
from app.domain.audit import AuditRecord
from app.domain.catalog import Lot, Product, Supplier
from app.domain.errors import ConflictError
from app.domain.sales import Sale, SaleLine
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


class FakeProductRepository:
    """Doble en memoria del catálogo."""

    def __init__(self) -> None:
        self._items: dict[str, Product] = {}
        self.price_history: list[tuple[str, int, int]] = []

    def get(self, product_id: str) -> Product | None:
        return self._items.get(product_id)

    def get_by_barcode(self, barcode: str) -> Product | None:
        return next((p for p in self._items.values() if p.barcode == barcode), None)

    def put(self, product: Product, previous_price_cents: int | None = None) -> None:
        self._items[product.product_id] = product
        if previous_price_cents is not None and previous_price_cents != product.sale_price_cents:
            self.price_history.append(
                (product.product_id, previous_price_cents, product.sale_price_cents)
            )

    def list_all(self) -> list[Product]:
        return list(self._items.values())


class FakeSupplierRepository:
    """Doble en memoria de proveedores."""

    def __init__(self) -> None:
        self._items: dict[str, Supplier] = {}

    def get(self, supplier_id: str) -> Supplier | None:
        return self._items.get(supplier_id)

    def put(self, supplier: Supplier) -> None:
        self._items[supplier.supplier_id] = supplier

    def list_all(self) -> list[Supplier]:
        return [supplier for supplier in self._items.values() if supplier.active]


class FakeLotRepository:
    """Doble en memoria de lotes, ordenado por vencimiento como DynamoDB."""

    def __init__(self) -> None:
        self._items: list[Lot] = []

    def add(self, lot: Lot) -> None:
        self._items.append(lot)

    def list_by_product(self, product_id: str) -> list[Lot]:
        lots = [lot for lot in self._items if lot.product_id == product_id]
        return sorted(lots, key=lambda lot: lot.expiry_date)


class FakeSaleRepository:
    """Doble en memoria de ventas: descuenta stock y puede simular una carrera."""

    def __init__(self, lots: FakeLotRepository) -> None:
        self._lots = lots
        self.sales: list[Sale] = []
        self.fail_with_conflict = False

    def list_by_date(self, business_date) -> list[dict]:
        return [
            {"sale_id": sale.sale_id, "units": sale.units, "revenue_cents": sale.revenue_cents}
            for sale in self.sales
            if sale.business_date == business_date
        ]

    def register(self, sale: Sale, line: SaleLine, lot: Lot) -> None:
        if self.fail_with_conflict:
            raise ConflictError("Ese producto se quedó sin stock. Volvé a escanear.")
        current = next((item for item in self._lots._items if item.lot_id == lot.lot_id), None)
        if current is None or current.quantity <= 0:
            raise ConflictError("Ese producto se quedó sin stock. Volvé a escanear.")
        self._lots._items = [
            replace(item, quantity=item.quantity - 1) if item.lot_id == lot.lot_id else item
            for item in self._lots._items
        ]
        self.sales.append(sale)


class FakeAlertRepository:
    """Doble en memoria de alertas, con clave determinista como la real."""

    def __init__(self) -> None:
        self._items: dict[str, dict] = {}

    def get(self, alert_id: str) -> dict | None:
        return self._items.get(alert_id)

    def put(self, alert: dict) -> None:
        self._items.setdefault(alert["alert_id"], alert)

    def list_open(self) -> list[dict]:
        return [alert for alert in self._items.values() if alert["status"] == "OPEN"]

    def resolve(self, alert_id: str) -> None:
        self._items[alert_id]["status"] = "RESOLVED"


class FakeOfferRepository:
    """Doble en memoria de ofertas."""

    def __init__(self) -> None:
        self.items: list[dict] = []

    def put(self, offer: dict) -> None:
        self.items.append(offer)

    def list_all(self) -> list[dict]:
        return list(self.items)


@pytest.fixture
def catalog(audit: FakeAuditRepository) -> dict:
    """Repositorios de catálogo falsos, con la misma auditoría que usa la app."""
    lots = FakeLotRepository()
    return {
        "products": FakeProductRepository(),
        "suppliers": FakeSupplierRepository(),
        "lots": lots,
        "sales": FakeSaleRepository(lots),
        "alerts": FakeAlertRepository(),
        "offers": FakeOfferRepository(),
        "audit": audit,
    }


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
def app(config: Config, users: FakeUserRepository, audit: FakeAuditRepository, catalog: dict):
    """Aplicación con todos los repositorios falsos inyectados."""
    application = create_app(config, users_repo=users, audit_repo=audit, catalog_repos=catalog)
    application.config.update(TESTING=True)
    return application


@pytest.fixture
def client(app):
    """Cliente de pruebas de Flask."""
    return app.test_client()


def pytest_collection_modifyitems(config, items):
    """Salta las pruebas contra AWS real salvo que se habiliten explícitamente.

    El resto de la suite es offline (dobles, `moto` o nada de red). Las pruebas
    marcadas `e2e_aws` crean recursos efímeros en la cuenta real y cuestan tiempo,
    así que solo corren con `KIOSCO_AWS_E2E=1`; en CI y en un `pytest` común se
    informan como omitidas en vez de fallar por falta de credenciales.
    """
    if os.environ.get("KIOSCO_AWS_E2E") == "1":
        return
    skip = pytest.mark.skip(
        reason="Prueba contra AWS real: definir KIOSCO_AWS_E2E=1 para ejecutarla."
    )
    for item in items:
        if "e2e_aws" in item.keywords:
            item.add_marker(skip)
