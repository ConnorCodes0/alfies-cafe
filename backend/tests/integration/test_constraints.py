"""Every data dictionary constraint is enforced by the database itself (Phase 1).

Rows are inserted with raw SQL where the ORM would otherwise hide the database's own
behaviour, so these tests prove the constraint is real, not just a Python check.
"""

from decimal import Decimal
from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.data.repositories import BasketRepository, PaymentRepository
from app.models import Basket, ItemRating, Manager, MenuItem, Order, Payment
from tests.integration.factories import make_item, make_menu, make_order, make_session


def assert_rejected(db: Session, sql: str, params: dict[str, Any]) -> None:
    with pytest.raises(IntegrityError), db.begin_nested():
        db.execute(text(sql), params)


def assert_accepted(db: Session, sql: str, params: dict[str, Any]) -> None:
    with db.begin_nested():
        db.execute(text(sql), params)


INSERT_ITEM = (
    "INSERT INTO menu_item (menu_id, name, description, price, image_url, category, "
    "average_rating) VALUES (:menu_id, 'X', 'Y', :price, '/x.jpg', :category, :rating)"
)


# --- menu_item ---------------------------------------------------------------------------


@pytest.mark.parametrize("price", [Decimal("-0.01"), Decimal("-5.00")])
def test_menu_item_price_cannot_be_negative(db: Session, price: Decimal) -> None:
    menu = make_menu(db)

    assert_rejected(
        db,
        INSERT_ITEM,
        {"menu_id": menu.menu_id, "price": price, "category": "drinks", "rating": None},
    )


def test_menu_item_price_zero_is_allowed(db: Session) -> None:
    menu = make_menu(db)

    assert_accepted(
        db, INSERT_ITEM, {"menu_id": menu.menu_id, "price": 0, "category": "drinks", "rating": None}
    )


@pytest.mark.parametrize("rating", [Decimal("0.9"), Decimal("5.1")])
def test_menu_item_average_rating_must_be_between_1_and_5(db: Session, rating: Decimal) -> None:
    menu = make_menu(db)

    assert_rejected(
        db,
        INSERT_ITEM,
        {"menu_id": menu.menu_id, "price": 1, "category": "drinks", "rating": rating},
    )


@pytest.mark.parametrize("category", ["Food", "Drink", "snacks", ""])
def test_menu_item_category_must_be_one_of_the_six_codes(db: Session, category: str) -> None:
    menu = make_menu(db)

    assert_rejected(
        db, INSERT_ITEM, {"menu_id": menu.menu_id, "price": 1, "category": category, "rating": None}
    )


def test_menu_item_requires_existing_menu(db: Session) -> None:
    assert_rejected(
        db, INSERT_ITEM, {"menu_id": -1, "price": 1, "category": "drinks", "rating": None}
    )


def test_menu_item_defaults_to_available_and_not_deleted(db: Session) -> None:
    menu = make_menu(db)
    item_id = db.execute(
        text(INSERT_ITEM + " RETURNING item_id"),
        {"menu_id": menu.menu_id, "price": 1, "category": "drinks", "rating": None},
    ).scalar_one()

    item = db.get(MenuItem, item_id)

    assert item is not None
    assert item.is_available is True
    assert item.is_deleted is False
    assert item.deleted_at is None


def test_menu_item_deleted_flag_and_timestamp_must_agree(db: Session) -> None:
    item = make_item(db, make_menu(db))

    assert_rejected(
        db, "UPDATE menu_item SET is_deleted = TRUE WHERE item_id = :id", {"id": item.item_id}
    )


def test_menu_item_name_is_required(db: Session) -> None:
    menu = make_menu(db)

    assert_rejected(
        db,
        "INSERT INTO menu_item (menu_id, name, description, price, image_url, category) "
        "VALUES (:menu_id, NULL, 'Y', 1, '/x.jpg', 'drinks')",
        {"menu_id": menu.menu_id},
    )


def test_money_round_trips_as_decimal(db: Session) -> None:
    item = make_item(db, make_menu(db), price="3.20")
    db.expire_all()

    reloaded = db.get(MenuItem, item.item_id)

    assert reloaded is not None
    assert isinstance(reloaded.price, Decimal)
    assert reloaded.price == Decimal("3.20")


# --- cafe_table / customer_session / basket -----------------------------------------------


def test_fr1_qr_reference_is_unique(db: Session) -> None:
    db.execute(text("INSERT INTO cafe_table (qr_reference) VALUES ('dup-ref')"))

    assert_rejected(db, "INSERT INTO cafe_table (qr_reference) VALUES ('dup-ref')", {})


def test_customer_session_requires_existing_table(db: Session) -> None:
    assert_rejected(db, "INSERT INTO customer_session (session_id, table_id) VALUES ('s1', -1)", {})


def test_one_basket_per_session(db: Session) -> None:
    session = make_session(db)  # already has its basket

    assert_rejected(
        db, "INSERT INTO basket (session_id) VALUES (:sid)", {"sid": session.session_id}
    )


def test_fr13_new_basket_total_defaults_to_zero(db: Session) -> None:
    session = make_session(db)
    db.expire_all()

    basket = BasketRepository(db).get_for_session(session.session_id)

    assert basket is not None
    assert basket.total == Decimal("0.00")


def test_basket_total_cannot_be_negative(db: Session) -> None:
    session = make_session(db)

    assert_rejected(
        db,
        "UPDATE basket SET total = -1 WHERE session_id = :sid",
        {"sid": session.session_id},
    )


@pytest.mark.parametrize("quantity", [0, -1])
def test_fr11_basket_quantity_must_be_positive(db: Session, quantity: int) -> None:
    item = make_item(db, make_menu(db))
    basket = make_session(db).basket
    assert basket is not None

    assert_rejected(
        db,
        "INSERT INTO basket_item (basket_id, item_id, quantity, unit_price) VALUES (:b, :i, :q, 1)",
        {"b": basket.basket_id, "i": item.item_id, "q": quantity},
    )


def test_basket_unit_price_cannot_be_negative(db: Session) -> None:
    item = make_item(db, make_menu(db))
    basket = make_session(db).basket
    assert basket is not None

    assert_rejected(
        db,
        "INSERT INTO basket_item (basket_id, item_id, quantity, unit_price) "
        "VALUES (:b, :i, 1, -0.01)",
        {"b": basket.basket_id, "i": item.item_id},
    )


def test_same_item_appears_once_per_basket(db: Session) -> None:
    item = make_item(db, make_menu(db))
    basket = make_session(db).basket
    assert basket is not None
    BasketRepository(db).add_line(basket, item, 1, item.price)

    assert_rejected(
        db,
        "INSERT INTO basket_item (basket_id, item_id, quantity, unit_price) VALUES (:b, :i, 1, 1)",
        {"b": basket.basket_id, "i": item.item_id},
    )


def test_deleting_a_session_cascades_to_its_basket(db: Session) -> None:
    item = make_item(db, make_menu(db))
    session = make_session(db)
    assert session.basket is not None
    basket_id = session.basket.basket_id
    BasketRepository(db).add_line(session.basket, item, 2, item.price)

    db.execute(
        text("DELETE FROM customer_session WHERE session_id = :sid"), {"sid": session.session_id}
    )
    db.expire_all()

    assert db.get(Basket, basket_id) is None
    remaining = db.execute(
        text("SELECT count(*) FROM basket_item WHERE basket_id = :b"), {"b": basket_id}
    ).scalar_one()
    assert remaining == 0


# --- customer_order / order_item ----------------------------------------------------------


def test_order_status_columns_default_to_pending(db: Session) -> None:
    order = make_order(db, make_item(db, make_menu(db)))
    db.expire_all()

    reloaded = db.get(Order, order.order_id)

    assert reloaded is not None
    assert reloaded.payment_status == "pending"
    assert reloaded.pos_status == "pending"
    assert reloaded.pos_attempts == 0
    assert reloaded.created_at is not None
    assert reloaded.is_paid() is False


@pytest.mark.parametrize(
    ("column", "value"),
    [
        ("payment_status", "succeeded"),
        ("payment_status", "approved"),
        ("pos_status", "sent_to_pos"),
        ("pos_attempts", -1),
        ("total", -1),
        ("customer_name", None),
        ("customer_email", None),
    ],
)
def test_order_columns_reject_invalid_values(db: Session, column: str, value: object) -> None:
    order = make_order(db, make_item(db, make_menu(db)))

    assert_rejected(
        db,
        f"UPDATE customer_order SET {column} = :v WHERE order_id = :id",
        {"v": value, "id": order.order_id},
    )


@pytest.mark.parametrize("status", ["pending", "paid", "declined", "unresolved"])
def test_order_payment_status_accepts_agreed_values(db: Session, status: str) -> None:
    order = make_order(db, make_item(db, make_menu(db)))

    assert_accepted(
        db,
        "UPDATE customer_order SET payment_status = :v WHERE order_id = :id",
        {"v": status, "id": order.order_id},
    )


@pytest.mark.parametrize("status", ["pending", "sent", "confirmed", "failed"])
def test_fr20_order_pos_status_accepts_agreed_values(db: Session, status: str) -> None:
    order = make_order(db, make_item(db, make_menu(db)))

    assert_accepted(
        db,
        "UPDATE customer_order SET pos_status = :v WHERE order_id = :id",
        {"v": status, "id": order.order_id},
    )


@pytest.mark.parametrize(("column", "value"), [("quantity", 0), ("unit_price", -1)])
def test_order_item_rejects_invalid_values(db: Session, column: str, value: int) -> None:
    order = make_order(db, make_item(db, make_menu(db)))

    assert_rejected(
        db,
        f"UPDATE order_item SET {column} = :v WHERE order_id = :id",
        {"v": value, "id": order.order_id},
    )


def test_ordered_menu_item_cannot_be_hard_deleted(db: Session) -> None:
    item = make_item(db, make_menu(db))
    make_order(db, item)

    assert_rejected(db, "DELETE FROM menu_item WHERE item_id = :id", {"id": item.item_id})


def test_unordered_menu_item_hard_delete_removes_basket_lines(db: Session) -> None:
    item = make_item(db, make_menu(db))
    basket = make_session(db).basket
    assert basket is not None
    BasketRepository(db).add_line(basket, item, 1, item.price)

    db.execute(text("DELETE FROM menu_item WHERE item_id = :id"), {"id": item.item_id})

    remaining = db.execute(
        text("SELECT count(*) FROM basket_item WHERE item_id = :id"), {"id": item.item_id}
    ).scalar_one()
    assert remaining == 0


# --- payment ------------------------------------------------------------------------------


def test_payment_defaults_to_pending(db: Session) -> None:
    order = make_order(db, make_item(db, make_menu(db)))
    payment = PaymentRepository(db).add(order, amount=order.total, idempotency_key="key-1")
    db.expire_all()

    reloaded = db.get(Payment, payment.payment_id)

    assert reloaded is not None
    assert reloaded.status == "pending"
    assert reloaded.provider_reference is None
    assert reloaded.created_at is not None
    assert reloaded.updated_at is not None


@pytest.mark.parametrize(
    ("column", "value"), [("status", "succeeded"), ("status", "paid"), ("amount", -1)]
)
def test_payment_rejects_invalid_values(db: Session, column: str, value: object) -> None:
    order = make_order(db, make_item(db, make_menu(db)))
    payment = PaymentRepository(db).add(order, amount=order.total, idempotency_key="key-1")

    assert_rejected(
        db,
        f"UPDATE payment SET {column} = :v WHERE payment_id = :id",
        {"v": value, "id": payment.payment_id},
    )


def test_one_order_can_have_many_payments(db: Session) -> None:
    order = make_order(db, make_item(db, make_menu(db)))
    payments = PaymentRepository(db)

    payments.add(order, amount=order.total, idempotency_key="attempt-1").status = "declined"
    payments.add(order, amount=order.total, idempotency_key="attempt-2")
    db.flush()
    db.expire_all()

    reloaded = db.get(Order, order.order_id)
    assert reloaded is not None
    assert [p.idempotency_key for p in reloaded.payments] == ["attempt-1", "attempt-2"]


def test_payment_idempotency_key_is_unique(db: Session) -> None:
    order = make_order(db, make_item(db, make_menu(db)))
    PaymentRepository(db).add(order, amount=order.total, idempotency_key="same-key")

    assert_rejected(
        db,
        "INSERT INTO payment (order_id, amount, idempotency_key) VALUES (:o, 1, 'same-key')",
        {"o": order.order_id},
    )


def test_payment_provider_reference_is_unique_when_present(db: Session) -> None:
    order = make_order(db, make_item(db, make_menu(db)))
    insert = (
        "INSERT INTO payment (order_id, amount, idempotency_key, provider_reference) "
        "VALUES (:o, 1, :k, :ref)"
    )
    # Several payments may have no provider reference yet.
    assert_accepted(db, insert, {"o": order.order_id, "k": "a", "ref": None})
    assert_accepted(db, insert, {"o": order.order_id, "k": "b", "ref": None})
    assert_accepted(db, insert, {"o": order.order_id, "k": "c", "ref": "pi_123"})

    assert_rejected(db, insert, {"o": order.order_id, "k": "d", "ref": "pi_123"})


def test_order_with_payments_cannot_be_deleted(db: Session) -> None:
    order = make_order(db, make_item(db, make_menu(db)))
    PaymentRepository(db).add(order, amount=order.total, idempotency_key="k")

    assert_rejected(db, "DELETE FROM customer_order WHERE order_id = :id", {"id": order.order_id})


# --- manager ------------------------------------------------------------------------------


def test_nfr7_manager_username_is_unique(db: Session) -> None:
    db.add(Manager(username="alfie", credential_hash="$argon2id$x"))
    db.flush()

    assert_rejected(db, "INSERT INTO manager (username, credential_hash) VALUES ('alfie', 'h')", {})


def test_nfr7_manager_role_defaults_to_manager_and_is_checked(db: Session) -> None:
    manager_id = db.execute(
        text(
            "INSERT INTO manager (username, credential_hash) VALUES ('m1', 'h') "
            "RETURNING manager_id"
        )
    ).scalar_one()

    assert db.get(Manager, manager_id).role == "manager"  # type: ignore[union-attr]
    assert_rejected(
        db, "INSERT INTO manager (username, credential_hash, role) VALUES ('m2', 'h', 'owner')", {}
    )


def test_nfr7_manager_credential_hash_is_required(db: Session) -> None:
    assert_rejected(db, "INSERT INTO manager (username) VALUES ('m3')", {})


# --- item_rating --------------------------------------------------------------------------


@pytest.mark.parametrize("rating", [0, 6])
def test_rating_must_be_between_1_and_5(db: Session, rating: int) -> None:
    item = make_item(db, make_menu(db))
    order = make_order(db, item)

    assert_rejected(
        db,
        "INSERT INTO item_rating (order_item_id, item_id, rating) VALUES (:oi, :i, :r)",
        {"oi": order.items[0].order_item_id, "i": item.item_id, "r": rating},
    )


def test_one_rating_per_order_item(db: Session) -> None:
    item = make_item(db, make_menu(db))
    order = make_order(db, item)
    db.add(ItemRating(order_item=order.items[0], item_id=item.item_id, rating=5))
    db.flush()

    assert_rejected(
        db,
        "INSERT INTO item_rating (order_item_id, item_id, rating) VALUES (:oi, :i, 4)",
        {"oi": order.items[0].order_item_id, "i": item.item_id},
    )
