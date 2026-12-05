"""Phase 4: checkout summary and order creation (FR14-FR17, client Q1, diagrams/03, 08)."""

from datetime import UTC, datetime
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.integrations.payment import FakePaymentGateway
from app.models import Menu, MenuItem, Order, Payment
from app.services.errors import InvalidCustomerDetails
from app.services.orders import CustomerDetails, validate_customer_details
from tests.integration.conftest import DETAILS, POSSpy, send_webhook
from tests.integration.factories import first_or_new_menu, make_item, make_table


@pytest.fixture
def menu(db: Session) -> Menu:
    return first_or_new_menu(db)


@pytest.fixture
def latte(db: Session, menu: Menu) -> MenuItem:
    return make_item(db, menu, name="Latte", price="3.40")


@pytest.fixture
def toastie(db: Session, menu: Menu) -> MenuItem:
    return make_item(db, menu, name="Toastie", price="5.10")


def add(client: TestClient, item: MenuItem, quantity: int = 1) -> None:
    response = client.post(
        "/api/basket/items", json={"item_id": item.item_id, "quantity": quantity}
    )
    assert response.status_code == 200


def count(db: Session, model: type) -> int:
    return db.scalar(select(func.count()).select_from(model)) or 0


# --- checkout summary (FR14, FR15) --------------------------------------------------------


def test_fr14_summary_blocks_empty_basket(shopper: TestClient) -> None:
    response = shopper.get("/api/checkout/summary")
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "basket_empty"


def test_fr15_summary_returns_items_quantities_prices_and_total(
    shopper: TestClient, latte: MenuItem, toastie: MenuItem
) -> None:
    add(shopper, latte, 2)
    add(shopper, toastie)
    body = shopper.get("/api/checkout/summary").json()
    assert body["total"] == "11.90"
    assert body["item_count"] == 3
    assert body["can_checkout"] is True
    assert body["problems"] == []
    lines = {line["name"]: line for line in body["items"]}
    assert lines["Latte"] == {
        "item_id": latte.item_id,
        "name": "Latte",
        "unit_price": "3.40",
        "quantity": 2,
        "subtotal": "6.80",
        "is_available": True,
    }


def test_fr15_summary_flags_item_that_became_unavailable(
    shopper: TestClient, db: Session, latte: MenuItem
) -> None:
    add(shopper, latte)
    latte.is_available = False
    db.flush()
    body = shopper.get("/api/checkout/summary").json()
    assert body["can_checkout"] is False
    assert body["problems"] == [
        {"item_id": latte.item_id, "name": "Latte", "reason": "unavailable"}
    ]


def test_checkout_requires_session(checkout_api: TestClient) -> None:
    assert checkout_api.get("/api/checkout/summary").status_code == 401
    assert checkout_api.post("/api/orders", json=DETAILS).status_code == 401


# --- final check before payment (FR14, diagrams/03) ----------------------------------------


def test_fr14_empty_basket_cannot_checkout(
    shopper: TestClient, db: Session, fake_gateway: FakePaymentGateway
) -> None:
    response = shopper.post("/api/orders", json=DETAILS)
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "basket_empty"
    assert count(db, Order) == 0
    assert fake_gateway.create_calls == []


def test_diagram03_availability_rechecked_just_before_payment(
    shopper: TestClient,
    db: Session,
    latte: MenuItem,
    toastie: MenuItem,
    fake_gateway: FakePaymentGateway,
) -> None:
    add(shopper, latte)
    add(shopper, toastie)
    toastie.is_available = False  # sold out between summary and payment
    db.flush()
    response = shopper.post("/api/orders", json=DETAILS)
    assert response.status_code == 409
    detail = response.json()["detail"]
    assert detail["code"] == "basket_invalid"
    assert detail["problems"] == [
        {"item_id": toastie.item_id, "name": "Toastie", "reason": "unavailable"}
    ]
    assert count(db, Order) == 0
    assert fake_gateway.create_calls == []
    # The customer goes back to an unchanged basket.
    assert len(shopper.get("/api/basket").json()["items"]) == 2


def test_diagram03_deleted_item_removed_then_empty_basket_refused(
    shopper: TestClient, db: Session, latte: MenuItem
) -> None:
    add(shopper, latte)
    latte.is_deleted = True
    latte.deleted_at = datetime.now(UTC)
    db.flush()
    response = shopper.post("/api/orders", json=DETAILS)
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "basket_empty"


# --- customer details (client Q1) and notes (FR16) -----------------------------------------


def test_client_q1_name_and_email_required(shopper: TestClient, latte: MenuItem) -> None:
    add(shopper, latte)
    response = shopper.post(
        "/api/orders", json={**DETAILS, "customer_name": "  ", "customer_email": "not-an-email"}
    )
    assert response.status_code == 422
    detail = response.json()["detail"]
    assert detail["code"] == "invalid_customer_details"
    assert detail["fields"] == ["customer_name", "customer_email"]
    # The submitted values are never echoed back (NFR12).
    assert "not-an-email" not in response.text


def test_client_q1_missing_fields_are_validation_errors(shopper: TestClient) -> None:
    response = shopper.post("/api/orders", json={"customer_name": "Sam"})
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "validation_error"


def test_client_q1_phone_optional_but_checked() -> None:
    ok = validate_customer_details(
        CustomerDetails(name=" Sam ", email="Sam@Example.com", phone="  ", notes="")
    )
    assert ok == CustomerDetails(name="Sam", email="Sam@example.com", phone=None, notes=None)
    with pytest.raises(InvalidCustomerDetails) as error:
        validate_customer_details(CustomerDetails(name="Sam", email="s@example.com", phone="abc"))
    assert error.value.fields == ["customer_phone"]


def test_fr16_notes_too_long_rejected() -> None:
    with pytest.raises(InvalidCustomerDetails) as error:
        validate_customer_details(
            CustomerDetails(name="Sam", email="s@example.com", notes="x" * 501)
        )
    assert error.value.fields == ["notes"]


def test_fr16_notes_and_details_saved_on_order(
    shopper: TestClient, db: Session, latte: MenuItem
) -> None:
    add(shopper, latte)
    order_id = shopper.post("/api/orders", json=DETAILS).json()["order_id"]
    order = db.get(Order, order_id)
    assert order is not None
    assert order.notes == "No nuts please"
    assert (order.customer_name, order.customer_email, order.customer_phone) == (
        "Sam Customer",
        "sam@example.com",
        "07700 900123",
    )
    assert shopper.get(f"/api/orders/{order_id}").json()["notes"] == "No nuts please"


# --- Order.createOrder(basket) and the hosted checkout (FR15, FR17, NFR8) ------------------


def test_fr15_create_order_snapshots_unit_prices(
    shopper: TestClient, db: Session, latte: MenuItem, toastie: MenuItem
) -> None:
    add(shopper, latte, 2)
    add(shopper, toastie)
    response = shopper.post("/api/orders", json=DETAILS)
    assert response.status_code == 201
    body = response.json()
    assert body["total"] == "11.90"
    assert body["payment_status"] == "pending"

    latte.price = Decimal("9.99")  # a later menu change must not alter the order
    db.flush()
    order = shopper.get(f"/api/orders/{body['order_id']}").json()
    assert order["total"] == "11.90"
    assert [(line["name"], line["unit_price"], line["quantity"]) for line in order["items"]] == [
        ("Latte", "3.40", 2),
        ("Toastie", "5.10", 1),
    ]


def test_fr17_hosted_checkout_started_without_card_or_customer_data(
    shopper: TestClient, db: Session, latte: MenuItem, fake_gateway: FakePaymentGateway
) -> None:
    add(shopper, latte, 3)
    body = shopper.post("/api/orders", json=DETAILS).json()
    assert body["checkout_url"].startswith("https://checkout.stripe.test/")

    payment = db.get(Payment, body["payment_id"])
    assert payment is not None
    assert payment.status == "pending"
    assert payment.amount == Decimal("10.20")
    (call,) = fake_gateway.create_calls
    assert call["amount_minor"] == 1020  # exact pence, no float
    assert call["idempotency_key"] == payment.idempotency_key
    assert call["order_id"] == body["order_id"]
    assert payment.provider_reference is not None
    assert call["success_url"].endswith(
        f"/order/{body['order_id']}?session_id={{CHECKOUT_SESSION_ID}}"
    )
    # NFR12: no customer details go to the provider.
    assert "sam@example.com" not in repr(call)
    assert "Sam Customer" not in repr(call)


def test_nfr8_payment_row_holds_no_card_data() -> None:
    columns = set(Payment.__table__.columns.keys())
    assert columns == {
        "payment_id",
        "order_id",
        "amount",
        "status",
        "provider_reference",
        "idempotency_key",
        "created_at",
        "updated_at",
    }


def test_fr20_order_not_sent_to_pos_before_payment(
    shopper: TestClient, latte: MenuItem, pos_spy: POSSpy
) -> None:
    add(shopper, latte)
    assert shopper.post("/api/orders", json=DETAILS).status_code == 201
    assert pos_spy.submitted == []


def test_payment_provider_unavailable_creates_nothing_and_keeps_basket(
    shopper: TestClient, db: Session, latte: MenuItem, fake_gateway: FakePaymentGateway
) -> None:
    add(shopper, latte)
    fake_gateway.fail_create = True
    response = shopper.post("/api/orders", json=DETAILS)
    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "payment_unavailable"
    assert count(db, Order) == 0
    assert count(db, Payment) == 0
    assert len(shopper.get("/api/basket").json()["items"]) == 1


def test_order_is_private_to_its_session(
    shopper: TestClient, db: Session, latte: MenuItem, checkout_api: TestClient
) -> None:
    add(shopper, latte)
    order_id = shopper.post("/api/orders", json=DETAILS).json()["order_id"]
    other = make_table(db)
    assert (
        checkout_api.post("/api/sessions", json={"qr_reference": other.qr_reference}).status_code
        == 201
    )
    response = checkout_api.get(f"/api/orders/{order_id}")
    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "order_not_found"
    assert checkout_api.post(f"/api/orders/{order_id}/payments").status_code == 404


# --- one payable attempt at a time (no double charge) -----------------------------------


def test_second_checkout_closes_the_first_attempt(
    shopper: TestClient, db: Session, latte: MenuItem, fake_gateway: FakePaymentGateway
) -> None:
    add(shopper, latte)
    first = shopper.post("/api/orders", json=DETAILS).json()
    second = shopper.post("/api/orders", json=DETAILS)
    assert second.status_code == 201
    old = db.get(Payment, first["payment_id"])
    assert old is not None
    db.refresh(old)
    assert old.status == "declined"
    assert fake_gateway.expire_calls == [old.provider_reference]
    assert len(fake_gateway.create_calls) == 2


def test_second_checkout_refused_when_first_attempt_was_already_paid(
    shopper: TestClient,
    db: Session,
    latte: MenuItem,
    fake_gateway: FakePaymentGateway,
    pos_spy: POSSpy,
) -> None:
    add(shopper, latte)
    first = shopper.post("/api/orders", json=DETAILS).json()
    payment = db.get(Payment, first["payment_id"])
    assert payment is not None and payment.provider_reference is not None
    fake_gateway.pay(payment.provider_reference)  # paid, but the webhook hasn't arrived

    response = shopper.post("/api/orders", json=DETAILS)
    assert response.status_code == 409
    assert response.json()["detail"] == {
        "code": "order_already_paid",
        "message": "This order has already been paid.",
        "order_id": first["order_id"],
    }
    assert len(fake_gateway.create_calls) == 1  # no second charge possible
    assert shopper.get(f"/api/orders/{first['order_id']}").json()["payment_status"] == "paid"
    assert pos_spy.submitted == [first["order_id"]]
    # Late webhook for the same payment changes nothing.
    assert (
        send_webhook(
            shopper, fake_gateway, "checkout.session.completed", payment.provider_reference
        ).status_code
        == 200
    )
    assert pos_spy.submitted == [first["order_id"]]
