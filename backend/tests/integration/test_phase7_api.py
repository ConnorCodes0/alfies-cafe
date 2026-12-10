"""Phase 7 backend additions for the customer frontend.

- ``BasketOut.can_checkout`` (FR14, diagrams/03): decided by the service, read by the UI.
- ``POST /api/orders/{id}/ratings`` and ``is_rated`` (project objective, Open questions 4
  and 19): paid orders only, one rating per order line, own session only, 1-5 stars.
"""

from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.integrations.payment import FakePaymentGateway
from app.models import Menu, MenuItem, Payment
from tests.integration.conftest import DETAILS, send_webhook
from tests.integration.factories import first_or_new_menu, make_item, make_table


@pytest.fixture
def menu(db: Session) -> Menu:
    return first_or_new_menu(db)


@pytest.fixture
def latte(db: Session, menu: Menu) -> MenuItem:
    return make_item(db, menu, name="Latte", price="3.40")


@pytest.fixture
def scone(db: Session, menu: Menu) -> MenuItem:
    return make_item(db, menu, name="Scone", price="2.50")


def add(client: TestClient, item: MenuItem, quantity: int = 1) -> dict[str, Any]:
    response = client.post(
        "/api/basket/items", json={"item_id": item.item_id, "quantity": quantity}
    )
    assert response.status_code == 200, response.text
    body: dict[str, Any] = response.json()
    return body


def start_checkout(client: TestClient, db: Session) -> dict[str, Any]:
    response = client.post("/api/orders", json=DETAILS)
    assert response.status_code == 201, response.text
    body: dict[str, Any] = response.json()
    payment = db.get(Payment, body["payment_id"])
    assert payment is not None
    body["reference"] = payment.provider_reference
    return body


@pytest.fixture
def paid_order(
    shopper: TestClient,
    db: Session,
    fake_gateway: FakePaymentGateway,
    latte: MenuItem,
    scone: MenuItem,
) -> dict[str, Any]:
    add(shopper, latte, 2)
    add(shopper, scone, 1)
    started = start_checkout(shopper, db)
    fake_gateway.pay(started["reference"])
    send_webhook(shopper, fake_gateway, "checkout.session.completed", started["reference"])
    order = shopper.get(f"/api/orders/{started['order_id']}").json()
    assert order["payment_status"] == "paid"
    return started


def rate(client: TestClient, order_id: int, item_id: int, rating: object) -> Any:
    return client.post(
        f"/api/orders/{order_id}/ratings", json={"item_id": item_id, "rating": rating}
    )


# --- BasketOut.can_checkout -----------------------------------------------------------------


def test_fr14_empty_basket_reports_can_checkout_false(shopper: TestClient) -> None:
    body = shopper.get("/api/basket").json()
    assert body["is_empty"] is True
    assert body["can_checkout"] is False


def test_fr14_basket_with_available_items_can_checkout(
    shopper: TestClient, latte: MenuItem
) -> None:
    assert add(shopper, latte)["can_checkout"] is True


def test_fr6_basket_with_unavailable_line_cannot_checkout(
    shopper: TestClient, db: Session, latte: MenuItem, scone: MenuItem
) -> None:
    add(shopper, latte)
    add(shopper, scone)
    scone.is_available = False
    db.flush()
    body = shopper.get("/api/basket").json()
    assert body["can_checkout"] is False
    # Removing the unavailable line makes the basket checkable again (server decides).
    after = shopper.delete(f"/api/basket/items/{scone.item_id}").json()
    assert after["can_checkout"] is True


# --- Ratings ---------------------------------------------------------------------------------


def test_ratings_order_lines_start_unrated(shopper: TestClient, paid_order: dict[str, Any]) -> None:
    order = shopper.get(f"/api/orders/{paid_order['order_id']}").json()
    assert [line["is_rated"] for line in order["items"]] == [False, False]


def test_fr5_rating_a_paid_order_line_marks_it_rated_and_updates_average(
    shopper: TestClient, db: Session, paid_order: dict[str, Any], latte: MenuItem
) -> None:
    response = rate(shopper, paid_order["order_id"], latte.item_id, 4)
    assert response.status_code == 201, response.text
    rated = {line["item_id"]: line["is_rated"] for line in response.json()["items"]}
    assert rated[latte.item_id] is True
    assert list(rated.values()).count(True) == 1

    db.refresh(latte)
    assert latte.average_rating == Decimal("4.0")
    detail = shopper.get(f"/api/menu/items/{latte.item_id}").json()
    assert detail["average_rating"] == "4.0"
    # is_rated persists on later reads of the order.
    again = shopper.get(f"/api/orders/{paid_order['order_id']}").json()
    assert {line["item_id"]: line["is_rated"] for line in again["items"]}[latte.item_id]


def test_ratings_average_is_recalculated_across_orders(
    shopper: TestClient,
    db: Session,
    fake_gateway: FakePaymentGateway,
    paid_order: dict[str, Any],
    latte: MenuItem,
) -> None:
    assert rate(shopper, paid_order["order_id"], latte.item_id, 5).status_code == 201
    add(shopper, latte)
    second = start_checkout(shopper, db)
    fake_gateway.pay(second["reference"])
    send_webhook(shopper, fake_gateway, "checkout.session.completed", second["reference"])
    assert shopper.get(f"/api/orders/{second['order_id']}").json()["payment_status"] == "paid"
    assert rate(shopper, second["order_id"], latte.item_id, 2).status_code == 201
    db.refresh(latte)
    assert latte.average_rating == Decimal("3.5")


def test_ratings_one_rating_per_order_line(
    shopper: TestClient, paid_order: dict[str, Any], latte: MenuItem
) -> None:
    assert rate(shopper, paid_order["order_id"], latte.item_id, 5).status_code == 201
    response = rate(shopper, paid_order["order_id"], latte.item_id, 1)
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "already_rated"


def test_ratings_unpaid_order_cannot_be_rated(
    shopper: TestClient, db: Session, latte: MenuItem
) -> None:
    add(shopper, latte)
    started = start_checkout(shopper, db)
    response = rate(shopper, started["order_id"], latte.item_id, 5)
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "rating_not_allowed"


@pytest.mark.parametrize("bad", [0, 6, -1])
def test_ratings_must_be_between_1_and_5(
    shopper: TestClient, paid_order: dict[str, Any], latte: MenuItem, bad: int
) -> None:
    response = rate(shopper, paid_order["order_id"], latte.item_id, bad)
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "invalid_rating"


def test_ratings_item_must_be_in_the_order(
    shopper: TestClient, db: Session, menu: Menu, paid_order: dict[str, Any]
) -> None:
    other = make_item(db, menu, name="Cake", price="3.00")
    response = rate(shopper, paid_order["order_id"], other.item_id, 4)
    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "item_not_in_order"


def test_ratings_other_sessions_cannot_rate_the_order(
    shopper: TestClient, db: Session, paid_order: dict[str, Any], latte: MenuItem
) -> None:
    # Scanning another table replaces the session cookie: a different customer.
    other_table = make_table(db)
    assert (
        shopper.post("/api/sessions", json={"qr_reference": other_table.qr_reference}).status_code
        == 201
    )
    response = rate(shopper, paid_order["order_id"], latte.item_id, 5)
    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "order_not_found"


def test_ratings_need_a_session(api: TestClient) -> None:
    response = rate(api, 1, 1, 5)
    assert response.status_code == 401
