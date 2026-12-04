"""Repository tests against the test database (Phase 1 data-access layer)."""

from datetime import UTC, datetime
from decimal import Decimal

from argon2 import PasswordHasher
from sqlalchemy.orm import Session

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
from app.models import ManagerRole, MenuCategory, OrderPaymentStatus, PaymentStatus, POSStatus
from tests.integration.factories import make_item, make_menu, make_order, make_session

# --- tables and sessions ------------------------------------------------------------------


def test_fr1_find_table_by_qr_reference(db: Session) -> None:
    tables = TableRepository(db)
    table = tables.add("qr-abc")

    assert tables.get_by_qr_reference("qr-abc") is table
    assert tables.get_by_qr_reference("qr-unknown") is None
    assert table.get_table_reference() == "qr-abc"


def test_fr2_new_session_is_linked_to_table_and_has_empty_basket(db: Session) -> None:
    table = TableRepository(db).add("qr-session")

    session = SessionRepository(db).create(table)

    assert len(session.session_id) >= 40  # secrets.token_urlsafe(32) -> 43 characters
    assert session.get_table() is table
    basket = session.get_basket()
    assert basket is not None
    assert basket.is_empty()
    assert SessionRepository(db).get(session.session_id) is session


def test_session_ids_are_unique(db: Session) -> None:
    table = TableRepository(db).add("qr-unique")
    sessions = SessionRepository(db)

    ids = {sessions.create(table).session_id for _ in range(5)}

    assert len(ids) == 5


# --- menu ---------------------------------------------------------------------------------


def test_fr3_list_items_hides_soft_deleted_items(db: Session) -> None:
    menus = MenuRepository(db)
    menu = make_menu(db)
    kept = make_item(db, menu, name="Kept")
    gone = make_item(db, menu, name="Gone")

    menus.soft_delete_item(gone)

    assert menus.list_items(menu.menu_id) == [kept]
    assert menus.get_item(gone.item_id) is None
    assert menus.get_item(gone.item_id, include_deleted=True) is gone
    assert gone.deleted_at is not None
    assert menu.get_items() == [kept]


def test_fr3_list_items_includes_unavailable_items_unless_asked(db: Session) -> None:
    menus = MenuRepository(db)
    menu = make_menu(db)
    available = make_item(db, menu, name="Available")
    unavailable = make_item(db, menu, name="Unavailable", is_available=False)

    assert set(menus.list_items(menu.menu_id)) == {available, unavailable}
    assert menus.list_items(menu.menu_id, available_only=True) == [available]


def test_fr7_filter_by_category(db: Session) -> None:
    menus = MenuRepository(db)
    menu = make_menu(db)
    coffee = make_item(db, menu, name="Coffee", category=MenuCategory.DRINKS)
    make_item(db, menu, name="Scone", category=MenuCategory.CAKES_PASTRIES)

    assert menus.list_items(menu.menu_id, category=MenuCategory.DRINKS) == [coffee]


def test_fr7_search_matches_name_or_description_case_insensitively(db: Session) -> None:
    menus = MenuRepository(db)
    menu = make_menu(db)
    latte = make_item(db, menu, name="Oat Latte", description="Espresso and oat milk.")
    toastie = make_item(
        db,
        menu,
        name="Toastie",
        description="Cheese with OAT crumb.",
        category=MenuCategory.LIGHT_BITES,
    )
    make_item(db, menu, name="Tea", description="Breakfast tea.")

    assert set(menus.search_items(menu.menu_id, "oat")) == {latte, toastie}
    assert menus.search_items(menu.menu_id, "oat", category=MenuCategory.DRINKS) == [latte]


def test_fr8_search_with_no_match_returns_empty_list(db: Session) -> None:
    menu = make_menu(db)
    make_item(db, menu)

    assert MenuRepository(db).search_items(menu.menu_id, "pizza") == []


def test_fr7_search_treats_wildcards_literally(db: Session) -> None:
    menu = make_menu(db)
    make_item(db, menu, name="Plain Tea", description="Tea.")

    assert MenuRepository(db).search_items(menu.menu_id, "%") == []
    assert MenuRepository(db).search_items(menu.menu_id, "_") == []


def test_fr4_menu_item_details_and_price(db: Session) -> None:
    item = make_item(db, make_menu(db), name="Flat White", price="3.20")

    assert item.get_price() == Decimal("3.20")
    assert "Flat White" in item.get_details()
    item.set_availability(False)
    assert item.is_available is False


# --- basket -------------------------------------------------------------------------------


def test_fr10_add_and_remove_basket_lines(db: Session) -> None:
    baskets = BasketRepository(db)
    item = make_item(db, make_menu(db))
    session = make_session(db)
    basket = baskets.get_for_session(session.session_id)
    assert basket is not None

    line = baskets.add_line(basket, item, 2, item.price)
    assert baskets.get_line(basket, item.item_id) is line

    baskets.remove_line(basket, line)
    assert baskets.get_line(basket, item.item_id) is None
    assert basket.is_empty()


def test_fr12_fr13_basket_subtotals_and_total_use_decimal(db: Session) -> None:
    baskets = BasketRepository(db)
    menu = make_menu(db)
    coffee = make_item(db, menu, name="Coffee", price="3.20")
    cake = make_item(db, menu, name="Cake", price="2.95")
    basket = make_session(db).basket
    assert basket is not None

    coffee_line = baskets.add_line(basket, coffee, 3, coffee.price)
    baskets.add_line(basket, cake, 1, cake.price)
    baskets.save_total(basket, basket.calculate_total())

    assert coffee_line.calculate_subtotal() == Decimal("9.60")
    assert basket.calculate_total() == Decimal("12.55")
    db.expire_all()
    reloaded = baskets.get(basket.basket_id)
    assert reloaded is not None
    assert reloaded.total == Decimal("12.55")


def test_fr11_update_basket_quantity(db: Session) -> None:
    baskets = BasketRepository(db)
    item = make_item(db, make_menu(db))
    basket = make_session(db).basket
    assert basket is not None
    line = baskets.add_line(basket, item, 1, item.price)

    line.update_quantity(4)
    db.flush()
    db.expire_all()

    reloaded = baskets.get_line(basket, item.item_id)
    assert reloaded is not None
    assert reloaded.quantity == 4


# --- orders and payments ------------------------------------------------------------------


def test_order_snapshots_item_name_and_unit_price(db: Session) -> None:
    menus = MenuRepository(db)
    item = make_item(db, make_menu(db), name="Flat White", price="3.20")
    order = make_order(db, item, quantity=2)

    item.name = "Flat White (large)"
    item.price = Decimal("4.00")
    db.flush()
    db.expire_all()

    reloaded = OrderRepository(db).get(order.order_id)
    assert reloaded is not None
    line = reloaded.items[0]
    assert line.item_name == "Flat White"
    assert line.unit_price == Decimal("3.20")
    assert reloaded.calculate_total() == Decimal("6.40")
    assert reloaded.get_total() == Decimal("6.40")
    assert menus.get_item(item.item_id).price == Decimal("4.00")  # type: ignore[union-attr]


def test_order_records_session_table_customer_details_and_notes(db: Session) -> None:
    item = make_item(db, make_menu(db))
    session = make_session(db)

    order = OrderRepository(db).add(
        session,
        customer_name="Sam",
        customer_email="sam@example.com",
        customer_phone="07700 900000",
        notes="No dairy please",
        total=item.price,
        lines=[OrderLine(item=item, quantity=1, unit_price=item.price)],
    )

    assert order.session_id == session.session_id
    assert order.table_id == session.table_id
    assert order.customer_phone == "07700 900000"
    assert order.notes == "No dairy please"
    assert OrderRepository(db).list_for_session(session.session_id) == [order]


def test_update_payment_status_and_is_paid(db: Session) -> None:
    order = make_order(db, make_item(db, make_menu(db)))

    order.update_payment_status(OrderPaymentStatus.PAID)
    db.flush()

    assert order.payment_status == "paid"
    assert order.is_paid() is True


def test_fr20_list_awaiting_pos_returns_only_paid_undelivered_orders(db: Session) -> None:
    orders = OrderRepository(db)
    item = make_item(db, make_menu(db))
    unpaid = make_order(db, item)
    pending = make_order(db, item)
    failed = make_order(db, item)
    confirmed = make_order(db, item)
    for order in (pending, failed, confirmed):
        order.update_payment_status(OrderPaymentStatus.PAID)
    failed.pos_status = POSStatus.FAILED.value
    confirmed.pos_status = POSStatus.CONFIRMED.value
    db.flush()

    awaiting = orders.list_awaiting_pos()

    assert pending in awaiting
    assert failed in awaiting
    assert unpaid not in awaiting
    assert confirmed not in awaiting


def test_payment_lookups_by_idempotency_key_and_provider_reference(db: Session) -> None:
    payments = PaymentRepository(db)
    order = make_order(db, make_item(db, make_menu(db)))
    payment = payments.add(order, amount=order.total, idempotency_key="idem-1")
    payment.provider_reference = "pi_test_1"
    db.flush()

    assert payments.get_by_idempotency_key("idem-1") is payment
    assert payments.get_by_provider_reference("pi_test_1") is payment
    assert payments.get_by_provider_reference("pi_missing") is None
    assert payment.amount == order.total


def test_list_unresolved_payments(db: Session) -> None:
    payments = PaymentRepository(db)
    order = make_order(db, make_item(db, make_menu(db)))
    unresolved = payments.add(order, amount=order.total, idempotency_key="u-1")
    payments.add(order, amount=order.total, idempotency_key="p-1")
    unresolved.status = PaymentStatus.UNRESOLVED.value
    db.flush()

    assert unresolved in payments.list_unresolved()
    assert all(p.status == "unresolved" for p in payments.list_unresolved())


# --- ratings and managers -----------------------------------------------------------------


def test_rating_average_is_rounded_to_one_decimal(db: Session) -> None:
    ratings = RatingRepository(db)
    item = make_item(db, make_menu(db))
    for score in (5, 4, 4):
        ratings.add(make_order(db, item).items[0], score)

    assert ratings.average_for_item(item.item_id) == Decimal("4.3")


def test_rating_average_is_none_without_ratings(db: Session) -> None:
    item = make_item(db, make_menu(db))

    assert RatingRepository(db).average_for_item(item.item_id) is None


def test_rating_lookup_by_order_item(db: Session) -> None:
    ratings = RatingRepository(db)
    order_item = make_order(db, make_item(db, make_menu(db))).items[0]
    rating = ratings.add(order_item, 5)

    assert ratings.get_for_order_item(order_item.order_item_id) is rating
    assert rating.item_id == order_item.item_id


def test_nfr7_manager_stored_with_hash_and_found_by_username(db: Session) -> None:
    managers = ManagerRepository(db)
    hashed = PasswordHasher().hash("correct horse")

    manager = managers.add("alfie", hashed, ManagerRole.ADMIN)

    assert managers.get_by_username("alfie") is manager
    assert manager.role == "admin"
    assert manager.credential_hash != "correct horse"
    assert "credential_hash" not in repr(manager)
    assert managers.get_by_username("nobody") is None


def test_soft_delete_uses_given_time(db: Session) -> None:
    item = make_item(db, make_menu(db))
    when = datetime(2026, 1, 1, tzinfo=UTC)

    MenuRepository(db).soft_delete_item(item, when=when)

    assert item.is_deleted is True
    assert item.deleted_at == when
