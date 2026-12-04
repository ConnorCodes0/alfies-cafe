"""Phase 1 test & verify step: checks the implement step's tests didn't cover directly.

- Decimal money keeps exact values through save/load (no float drift).
- Create/read through the repositories for every one of the 11 tables.
- The seed (function and ``python -m app.data.seed`` entry point) is idempotent and loads
  the exact expected counts.
"""

from decimal import Decimal

import pytest
from argon2 import PasswordHasher
from pydantic import SecretStr
from sqlalchemy import func, select
from sqlalchemy.orm import Session

import app.core.config as config_module
import app.data.database as database_module
from app.core.config import Settings
from app.data import seed as seed_module
from app.data.repositories import (
    BasketRepository,
    ManagerRepository,
    MenuRepository,
    OrderLine,
    OrderRepository,
    PaymentRepository,
    RatingRepository,
    SessionRepository,
    TableRepository,
)
from app.data.seed import MENU_NAME, SEED_ITEMS, TABLE_COUNT, qr_reference_for, seed
from app.models import (
    Basket,
    BasketItem,
    CafeTable,
    CustomerSession,
    ItemRating,
    Manager,
    Menu,
    MenuItem,
    Order,
    OrderItem,
    Payment,
)
from tests.integration.factories import make_item, make_menu

EXPECTED_ITEMS = 15
EXPECTED_UNAVAILABLE = 3

# --- money: no float drift ----------------------------------------------------------------


def test_fr13_decimal_prices_add_without_float_drift_after_round_trip(db: Session) -> None:
    menu = make_menu(db)
    first = make_item(db, menu, name="Tea", price="2.10")
    second = make_item(db, menu, name="Oat milk", price="0.20")
    db.expire_all()

    first_loaded = MenuRepository(db).get_item(first.item_id)
    second_loaded = MenuRepository(db).get_item(second.item_id)
    assert first_loaded is not None and second_loaded is not None

    assert isinstance(first_loaded.price, Decimal)
    assert isinstance(second_loaded.price, Decimal)
    assert first_loaded.price + second_loaded.price == Decimal("2.30")
    assert 2.10 + 0.20 != 2.30  # the float drift the Decimal type avoids


def test_fr13_order_and_payment_totals_stay_exact_decimals(db: Session) -> None:
    menu = make_menu(db)
    tea = make_item(db, menu, name="Tea", price="2.10")
    extra = make_item(db, menu, name="Oat milk", price="0.20")
    session = SessionRepository(db).create(TableRepository(db).add("qr-decimal"))
    order = OrderRepository(db).add(
        session,
        customer_name="Test Customer",
        customer_email="customer@example.com",
        customer_phone=None,
        notes=None,
        total=tea.price + extra.price,
        lines=[
            OrderLine(item=tea, quantity=1, unit_price=tea.price),
            OrderLine(item=extra, quantity=1, unit_price=extra.price),
        ],
    )
    payment = PaymentRepository(db).add(order, amount=order.total, idempotency_key="dec-1")
    db.expire_all()

    reloaded_order = OrderRepository(db).get(order.order_id)
    reloaded_payment = PaymentRepository(db).get(payment.payment_id)
    assert reloaded_order is not None and reloaded_payment is not None

    assert isinstance(reloaded_order.total, Decimal)
    assert reloaded_order.total == Decimal("2.30")
    assert reloaded_order.calculate_total() == Decimal("2.30")
    assert reloaded_payment.amount == Decimal("2.30")


# --- create/read for every table ----------------------------------------------------------


def test_repositories_create_and_read_every_table(db: Session) -> None:
    menus = MenuRepository(db)
    tables = TableRepository(db)
    sessions = SessionRepository(db)
    baskets = BasketRepository(db)
    orders = OrderRepository(db)
    payments = PaymentRepository(db)
    ratings = RatingRepository(db)
    managers = ManagerRepository(db)

    menu = menus.add_menu("Create/read menu")
    item = make_item(db, menu, name="Scone", price="2.75")
    table = tables.add("qr-create-read")
    session = sessions.create(table)
    basket = session.get_basket()
    assert basket is not None
    line = baskets.add_line(basket, item, 2, item.price)
    order = orders.add(
        session,
        customer_name="Test Customer",
        customer_email="customer@example.com",
        customer_phone=None,
        notes="Warm please",
        total=item.price * 2,
        lines=[OrderLine(item=item, quantity=2, unit_price=item.price)],
    )
    order_item = order.items[0]
    payment = payments.add(order, amount=order.total, idempotency_key="cr-1")
    rating = ratings.add(order_item, 4)
    manager = managers.add("create-read-manager", PasswordHasher().hash("pw-for-test"))
    db.flush()

    ids = {
        "menu": menu.menu_id,
        "menu_item": item.item_id,
        "cafe_table": table.table_id,
        "customer_session": session.session_id,
        "basket": basket.basket_id,
        "basket_item": line.item_id,
        "customer_order": order.order_id,
        "order_item": order_item.order_item_id,
        "payment": payment.payment_id,
        "item_rating": rating.order_item_id,
        "manager": manager.manager_id,
    }
    db.expire_all()

    loaded_menu = menus.get_menu(ids["menu"])
    loaded_item = menus.get_item(ids["menu_item"])
    loaded_table = tables.get(ids["cafe_table"])
    loaded_session = sessions.get(ids["customer_session"])
    loaded_basket = baskets.get(ids["basket"])
    assert loaded_basket is not None
    loaded_line = baskets.get_line(loaded_basket, ids["basket_item"])
    loaded_order = orders.get(ids["customer_order"])
    loaded_payment = payments.get(ids["payment"])
    loaded_rating = ratings.get_for_order_item(ids["item_rating"])
    loaded_manager = managers.get(ids["manager"])

    assert isinstance(loaded_menu, Menu) and loaded_menu.menu_name == "Create/read menu"
    assert isinstance(loaded_item, MenuItem) and loaded_item.price == Decimal("2.75")
    assert isinstance(loaded_table, CafeTable) and loaded_table.qr_reference == "qr-create-read"
    assert isinstance(loaded_session, CustomerSession)
    assert loaded_session.table_id == ids["cafe_table"]
    assert isinstance(loaded_basket, Basket)
    assert loaded_basket.session_id == ids["customer_session"]
    assert isinstance(loaded_line, BasketItem) and loaded_line.quantity == 2
    assert isinstance(loaded_order, Order) and loaded_order.total == Decimal("5.50")
    assert loaded_order.notes == "Warm please"
    loaded_order_item = loaded_order.items[0]
    assert isinstance(loaded_order_item, OrderItem)
    assert loaded_order_item.order_item_id == ids["order_item"]
    assert loaded_order_item.unit_price == Decimal("2.75")
    assert isinstance(loaded_payment, Payment) and loaded_payment.amount == Decimal("5.50")
    assert loaded_payment.status == "pending"
    assert isinstance(loaded_rating, ItemRating) and loaded_rating.rating == 4
    assert isinstance(loaded_manager, Manager)
    assert loaded_manager.username == "create-read-manager"


# --- seed: idempotent with the expected counts --------------------------------------------


def _seed_counts(db: Session, manager_username: str) -> dict[str, int]:
    menu_ids = select(Menu.menu_id).where(Menu.menu_name == MENU_NAME)
    references = [qr_reference_for(n) for n in range(1, TABLE_COUNT + 1)]
    return {
        "menus": db.scalar(select(func.count()).where(Menu.menu_name == MENU_NAME)) or 0,
        "items": db.scalar(select(func.count()).where(MenuItem.menu_id.in_(menu_ids))) or 0,
        "unavailable": db.scalar(
            select(func.count()).where(
                MenuItem.menu_id.in_(menu_ids), MenuItem.is_available.is_(False)
            )
        )
        or 0,
        "categories": db.scalar(
            select(func.count(func.distinct(MenuItem.category))).where(
                MenuItem.menu_id.in_(menu_ids)
            )
        )
        or 0,
        "tables": db.scalar(select(func.count()).where(CafeTable.qr_reference.in_(references)))
        or 0,
        "managers": db.scalar(select(func.count()).where(Manager.username == manager_username))
        or 0,
    }


EXPECTED_SEED_COUNTS = {
    "menus": 1,
    "items": EXPECTED_ITEMS,
    "unavailable": EXPECTED_UNAVAILABLE,
    "categories": 6,
    "tables": 10,
    "managers": 1,
}


def test_seed_definition_matches_documented_counts() -> None:
    assert len(SEED_ITEMS) == EXPECTED_ITEMS
    assert sum(not item.is_available for item in SEED_ITEMS) == EXPECTED_UNAVAILABLE
    assert TABLE_COUNT == 10


def test_seed_twice_loads_exact_expected_counts(db: Session) -> None:
    first = seed(db, manager_username="verify-manager", manager_password="pw-for-test")
    after_first = _seed_counts(db, "verify-manager")
    second = seed(db, manager_username="verify-manager", manager_password="pw-for-test")
    after_second = _seed_counts(db, "verify-manager")

    assert first.items_created == EXPECTED_ITEMS
    assert first.tables_created == TABLE_COUNT
    assert first.managers_created == 1
    assert (
        second.menus_created,
        second.items_created,
        second.tables_created,
        second.managers_created,
    ) == (0, 0, 0, 0)
    assert after_first == EXPECTED_SEED_COUNTS
    assert after_second == EXPECTED_SEED_COUNTS


class _BorrowedSession:
    """Lets ``main()`` use the test's rolled-back session as if it were ``SessionLocal()``."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def __enter__(self) -> Session:
        return self._db

    def __exit__(self, *_: object) -> None:
        return None


def test_seed_command_runs_twice_without_errors(
    db: Session, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        seed_manager_username="cli-manager",
        seed_manager_password=SecretStr("pw-for-test"),
    )
    monkeypatch.setattr(config_module, "get_settings", lambda: settings)
    monkeypatch.setattr(database_module, "SessionLocal", lambda: _BorrowedSession(db))

    assert seed_module.main() == 0
    assert seed_module.main() == 0

    output = capsys.readouterr().out.splitlines()
    assert output[0] == (
        f"Seed complete: 1 menu, {EXPECTED_ITEMS} items, {TABLE_COUNT} tables, 1 manager created."
    )
    assert output[1] == "Seed complete: 0 menu, 0 items, 0 tables, 0 manager created."
    assert _seed_counts(db, "cli-manager") == EXPECTED_SEED_COUNTS


def test_seed_command_refuses_to_run_without_password(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    settings = Settings(_env_file=None, seed_manager_password=None)  # type: ignore[call-arg]
    monkeypatch.setattr(config_module, "get_settings", lambda: settings)

    assert seed_module.main() == 1
    assert "SEED_MANAGER_PASSWORD" in capsys.readouterr().err
