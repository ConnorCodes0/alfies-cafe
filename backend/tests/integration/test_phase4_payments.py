"""Phase 4: payment results, webhooks, declines, unknown outcomes (FR17, NFR8, NFR9,
UC-10, diagrams/08, 11). Uses the fake provider; one optional test talks to Stripe in
test mode and is skipped unless an ``sk_test_`` key is configured."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.integrations.payment import (
    FakePaymentGateway,
    GatewayStatus,
    PaymentNotConfigured,
    StripePaymentGateway,
    to_minor_units,
)
from app.integrations.payment.stripe_gateway import event_result, session_status
from app.integrations.pos import DeferredPOSService
from app.models import Basket, Menu, MenuItem, Order, Payment
from app.services.orders import PaymentService
from tests.integration.conftest import DETAILS, POSSpy, send_webhook
from tests.integration.factories import first_or_new_menu, make_item


@pytest.fixture
def latte(db: Session) -> MenuItem:
    menu: Menu = first_or_new_menu(db)
    return make_item(db, menu, name="Latte", price="3.40")


@pytest.fixture
def checkout(shopper: TestClient, db: Session, latte: MenuItem) -> dict[str, Any]:
    """A started checkout: 2 lattes (6.80), order pending, one open attempt."""
    assert (
        shopper.post(
            "/api/basket/items", json={"item_id": latte.item_id, "quantity": 2}
        ).status_code
        == 200
    )
    body = shopper.post("/api/orders", json=DETAILS).json()
    payment = db.get(Payment, body["payment_id"])
    assert payment is not None
    body["reference"] = payment.provider_reference
    return body


def order_of(db: Session, checkout: dict[str, Any]) -> Order:
    order = db.get(Order, checkout["order_id"])
    assert order is not None
    db.refresh(order)
    return order


def basket_lines(client: TestClient) -> int:
    return len(client.get("/api/basket").json()["items"])


# --- approved (diagrams/08 "Payment approved") ---------------------------------------------


def test_fr17_webhook_approved_marks_order_paid_and_clears_basket(
    shopper: TestClient,
    db: Session,
    checkout: dict[str, Any],
    fake_gateway: FakePaymentGateway,
    pos_spy: POSSpy,
) -> None:
    fake_gateway.pay(checkout["reference"])
    response = send_webhook(
        shopper, fake_gateway, "checkout.session.completed", checkout["reference"]
    )
    assert response.status_code == 200
    assert response.json() == {"received": True}

    order = order_of(db, checkout)
    assert order.payment_status == "paid"
    assert order.pos_status == "pending"  # the POS is Phase 5
    assert [p.status for p in order.payments] == ["approved"]
    assert basket_lines(shopper) == 0
    assert pos_spy.submitted == [order.order_id]  # the hook, called once, only when paid


def test_client_q9_confirmation_shows_order_number_and_total(
    shopper: TestClient, checkout: dict[str, Any], fake_gateway: FakePaymentGateway
) -> None:
    fake_gateway.pay(checkout["reference"])
    send_webhook(shopper, fake_gateway, "checkout.session.completed", checkout["reference"])
    body = shopper.get(f"/api/orders/{checkout['order_id']}").json()
    assert body["order_id"] == checkout["order_id"]
    assert body["total"] == "6.80"
    assert body["payment_status"] == "paid"
    # diagrams/08 "Payment confirmed, POS processing pending".
    assert body["pos_status"] == "pending"
    assert body["can_retry_payment"] is False
    assert "customer_email" not in body  # NFR12


def test_nfr9_duplicate_webhook_is_idempotent(
    shopper: TestClient,
    db: Session,
    checkout: dict[str, Any],
    fake_gateway: FakePaymentGateway,
    pos_spy: POSSpy,
) -> None:
    fake_gateway.pay(checkout["reference"])
    for _ in range(3):
        response = send_webhook(
            shopper, fake_gateway, "checkout.session.completed", checkout["reference"]
        )
        assert response.status_code == 200
    order = order_of(db, checkout)
    assert order.payment_status == "paid"
    assert len(order.payments) == 1
    assert pos_spy.submitted == [order.order_id]


def test_nfr9_out_of_order_webhook_never_moves_paid_back(
    shopper: TestClient, db: Session, checkout: dict[str, Any], fake_gateway: FakePaymentGateway
) -> None:
    fake_gateway.pay(checkout["reference"])
    send_webhook(shopper, fake_gateway, "checkout.session.completed", checkout["reference"])
    send_webhook(shopper, fake_gateway, "checkout.session.expired", checkout["reference"])
    send_webhook(
        shopper, fake_gateway, "checkout.session.async_payment_failed", checkout["reference"]
    )
    order = order_of(db, checkout)
    assert order.payment_status == "paid"
    assert order.payments[0].status == "approved"


def test_customer_return_verifies_with_provider_when_webhook_is_late(
    shopper: TestClient,
    checkout: dict[str, Any],
    fake_gateway: FakePaymentGateway,
    pos_spy: POSSpy,
) -> None:
    fake_gateway.pay(checkout["reference"])  # Stripe redirected back; no webhook yet
    body = shopper.get(f"/api/orders/{checkout['order_id']}").json()
    assert body["payment_status"] == "paid"
    assert fake_gateway.retrieve_calls == [checkout["reference"]]
    assert pos_spy.submitted == [checkout["order_id"]]


# --- webhook security -----------------------------------------------------------------------


def test_webhook_rejects_bad_or_missing_signature(
    shopper: TestClient, db: Session, checkout: dict[str, Any], fake_gateway: FakePaymentGateway
) -> None:
    fake_gateway.pay(checkout["reference"])
    body = fake_gateway.event("checkout.session.completed", checkout["reference"])
    wrong = fake_gateway.sign(body, secret="whsec_attacker")
    tampered = fake_gateway.sign(body)
    for headers, payload in [
        ({}, body),
        ({"Stripe-Signature": wrong}, body),
        ({"Stripe-Signature": "garbage"}, body),
        ({"Stripe-Signature": tampered}, body.replace(b"6.80", b"0.01") + b" "),
    ]:
        response = shopper.post("/api/payments/webhook", content=payload, headers=headers)
        assert response.status_code == 400
        assert response.json()["detail"]["code"] == "invalid_signature"
    assert order_of(db, checkout).payment_status == "pending"


def test_webhook_for_unknown_session_is_ignored(
    shopper: TestClient, fake_gateway: FakePaymentGateway
) -> None:
    fake_gateway.sessions["cs_not_ours"] = {
        "id": "cs_not_ours",
        "status": "complete",
        "payment_status": "paid",
        "amount_total": 100,
        "currency": "gbp",
    }
    response = send_webhook(shopper, fake_gateway, "checkout.session.completed", "cs_not_ours")
    assert response.status_code == 200


def test_webhook_amount_mismatch_marks_payment_unresolved(
    shopper: TestClient,
    db: Session,
    checkout: dict[str, Any],
    fake_gateway: FakePaymentGateway,
    pos_spy: POSSpy,
) -> None:
    fake_gateway.pay(checkout["reference"])
    send_webhook(
        shopper,
        fake_gateway,
        "checkout.session.completed",
        checkout["reference"],
        amount_total=1,
    )
    order = order_of(db, checkout)
    assert order.payment_status == "unresolved"
    assert order.payments[0].status == "unresolved"
    assert pos_spy.submitted == []


def test_webhook_without_configured_secret_is_503(api: TestClient) -> None:
    # Real Stripe adapter with no keys (the default in tests): refuses, doesn't crash.
    response = api.post(
        "/api/payments/webhook", content=b"{}", headers={"Stripe-Signature": "t=1,v1=x"}
    )
    if get_settings().stripe_webhook_secret:
        pytest.skip("a webhook secret is configured locally")
    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "payment_unavailable"


# --- declined (diagrams/08 "Payment declined") ---------------------------------------------


@pytest.mark.parametrize(
    "event_type", ["checkout.session.expired", "checkout.session.async_payment_failed"]
)
def test_uc10_declined_payment_keeps_basket_and_allows_retry(
    shopper: TestClient,
    db: Session,
    checkout: dict[str, Any],
    fake_gateway: FakePaymentGateway,
    pos_spy: POSSpy,
    event_type: str,
) -> None:
    send_webhook(shopper, fake_gateway, event_type, checkout["reference"])
    body = shopper.get(f"/api/orders/{checkout['order_id']}").json()
    assert body["payment_status"] == "declined"
    assert body["can_retry_payment"] is True
    assert basket_lines(shopper) == 1  # basket kept
    assert pos_spy.submitted == []

    retry = shopper.post(f"/api/orders/{checkout['order_id']}/payments")
    assert retry.status_code == 201
    retry_body = retry.json()
    assert retry_body["order_id"] == checkout["order_id"]
    assert retry_body["payment_id"] != checkout["payment_id"]
    assert retry_body["payment_status"] == "pending"
    order = order_of(db, checkout)
    # Both attempts are kept; each has its own idempotency key.
    assert [p.status for p in order.payments] == ["declined", "pending"]
    keys = [call["idempotency_key"] for call in fake_gateway.create_calls]
    assert len(set(keys)) == 2

    new_reference = order.payments[1].provider_reference
    assert new_reference is not None
    fake_gateway.pay(new_reference)
    send_webhook(shopper, fake_gateway, "checkout.session.completed", new_reference)
    assert order_of(db, checkout).payment_status == "paid"
    assert basket_lines(shopper) == 0


def test_retry_refused_for_paid_order(
    shopper: TestClient, checkout: dict[str, Any], fake_gateway: FakePaymentGateway
) -> None:
    fake_gateway.pay(checkout["reference"])
    send_webhook(shopper, fake_gateway, "checkout.session.completed", checkout["reference"])
    response = shopper.post(f"/api/orders/{checkout['order_id']}/payments")
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "order_already_paid"
    assert len(fake_gateway.create_calls) == 1


def test_retry_rechecks_items_still_available(
    shopper: TestClient,
    db: Session,
    checkout: dict[str, Any],
    fake_gateway: FakePaymentGateway,
    latte: MenuItem,
) -> None:
    send_webhook(shopper, fake_gateway, "checkout.session.expired", checkout["reference"])
    latte.is_available = False
    db.flush()
    response = shopper.post(f"/api/orders/{checkout['order_id']}/payments")
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "basket_invalid"
    assert len(fake_gateway.create_calls) == 1


def test_async_payment_pending_then_succeeds(
    shopper: TestClient, db: Session, checkout: dict[str, Any], fake_gateway: FakePaymentGateway
) -> None:
    fake_gateway.pay(checkout["reference"], settled=False)
    send_webhook(shopper, fake_gateway, "checkout.session.completed", checkout["reference"])
    assert order_of(db, checkout).payment_status == "pending"
    # A new attempt is refused while the first is still settling.
    response = shopper.post(f"/api/orders/{checkout['order_id']}/payments")
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "payment_in_progress"
    send_webhook(
        shopper, fake_gateway, "checkout.session.async_payment_succeeded", checkout["reference"]
    )
    assert order_of(db, checkout).payment_status == "paid"


# --- unknown / timeout (diagrams/08 "Payment status unknown") ------------------------------


def test_unknown_status_becomes_unresolved_and_is_never_recharged(
    shopper: TestClient, db: Session, checkout: dict[str, Any], fake_gateway: FakePaymentGateway
) -> None:
    fake_gateway.unreachable = True  # the status check times out
    body = shopper.get(f"/api/orders/{checkout['order_id']}").json()
    assert body["payment_status"] == "unresolved"
    assert body["can_retry_payment"] is False
    assert order_of(db, checkout).payments[0].status == "unresolved"

    fake_gateway.unreachable = False
    for response in (
        shopper.post(f"/api/orders/{checkout['order_id']}/payments"),
        shopper.post("/api/orders", json=DETAILS),
    ):
        assert response.status_code == 409
        assert response.json()["detail"]["code"] == "payment_unresolved"
    assert len(fake_gateway.create_calls) == 1  # no automatic second charge
    assert basket_lines(shopper) == 1


def test_unresolved_payment_reconciled_to_paid(
    shopper: TestClient,
    db: Session,
    checkout: dict[str, Any],
    fake_gateway: FakePaymentGateway,
    pos_spy: POSSpy,
) -> None:
    fake_gateway.unreachable = True
    shopper.get(f"/api/orders/{checkout['order_id']}")
    fake_gateway.unreachable = False
    fake_gateway.pay(checkout["reference"])

    service = PaymentService(db, fake_gateway, pos_spy)
    assert service.reconcile_unresolved() >= 1
    order = order_of(db, checkout)
    assert order.payment_status == "paid"
    assert pos_spy.submitted == [order.order_id]
    assert len(fake_gateway.create_calls) == 1


def test_diagram11_unknown_status_calls_verify_with_provider(
    shopper: TestClient, checkout: dict[str, Any], fake_gateway: FakePaymentGateway
) -> None:
    # diagrams/08 "Payment status unknown": the system asks the provider, never re-charges.
    fake_gateway.unreachable = True
    shopper.get(f"/api/orders/{checkout['order_id']}")
    assert fake_gateway.retrieve_calls == [checkout["reference"]]
    assert len(fake_gateway.create_calls) == 1


def test_diagram11_verify_says_declined_keeps_basket_and_allows_retry(
    shopper: TestClient,
    db: Session,
    checkout: dict[str, Any],
    fake_gateway: FakePaymentGateway,
    pos_spy: POSSpy,
) -> None:
    # Verifying --> Declined: no webhook arrived, the provider reports the session expired.
    fake_gateway.sessions[checkout["reference"]]["status"] = "expired"
    body = shopper.get(f"/api/orders/{checkout['order_id']}").json()
    assert body["payment_status"] == "declined"
    assert body["can_retry_payment"] is True
    assert fake_gateway.retrieve_calls == [checkout["reference"]]
    assert order_of(db, checkout).payments[0].status == "declined"
    assert basket_lines(shopper) == 1
    assert pos_spy.submitted == []


def test_diagram11_unresolved_payment_reconciled_to_declined(
    shopper: TestClient,
    db: Session,
    checkout: dict[str, Any],
    fake_gateway: FakePaymentGateway,
    pos_spy: POSSpy,
) -> None:
    fake_gateway.unreachable = True
    shopper.get(f"/api/orders/{checkout['order_id']}")
    fake_gateway.unreachable = False
    fake_gateway.sessions[checkout["reference"]]["status"] = "expired"

    service = PaymentService(db, fake_gateway, pos_spy)
    assert service.reconcile_unresolved() >= 1
    order = order_of(db, checkout)
    assert order.payment_status == "declined"
    assert pos_spy.submitted == []
    assert len(fake_gateway.create_calls) == 1  # reconciliation never charges
    assert shopper.post(f"/api/orders/{checkout['order_id']}/payments").status_code == 201


def test_unresolved_payment_resolved_by_late_webhook(
    shopper: TestClient, db: Session, checkout: dict[str, Any], fake_gateway: FakePaymentGateway
) -> None:
    fake_gateway.unreachable = True
    shopper.get(f"/api/orders/{checkout['order_id']}")
    fake_gateway.unreachable = False
    send_webhook(shopper, fake_gateway, "checkout.session.expired", checkout["reference"])
    order = order_of(db, checkout)
    assert order.payment_status == "declined"
    assert shopper.post(f"/api/orders/{checkout['order_id']}/payments").status_code == 201


def test_closing_previous_attempt_with_provider_down_blocks_new_checkout(
    shopper: TestClient, db: Session, checkout: dict[str, Any], fake_gateway: FakePaymentGateway
) -> None:
    fake_gateway.unreachable = True
    response = shopper.post("/api/orders", json=DETAILS)
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "payment_unresolved"
    assert order_of(db, checkout).payment_status == "unresolved"
    assert len(fake_gateway.create_calls) == 1


# --- provider adapter and settings ----------------------------------------------------------


def test_fr17_amounts_sent_in_exact_pence() -> None:
    assert to_minor_units(Decimal("11.90")) == 1190
    assert to_minor_units(Decimal("0.10") + Decimal("0.20")) == 30
    with pytest.raises(ValueError):
        to_minor_units(Decimal("1.005"))


@pytest.mark.parametrize(
    ("status", "payment_status", "expected"),
    [
        ("complete", "paid", GatewayStatus.APPROVED),
        ("complete", "unpaid", GatewayStatus.PENDING),
        ("open", "unpaid", GatewayStatus.PENDING),
        ("expired", "unpaid", GatewayStatus.DECLINED),
    ],
)
def test_stripe_session_status_mapping(
    status: str, payment_status: str, expected: GatewayStatus
) -> None:
    assert session_status({"status": status, "payment_status": payment_status}) == expected


def test_stripe_unhandled_event_types_are_ignored() -> None:
    event = event_result({"id": "evt_1", "type": "charge.refunded", "data": {"object": {}}})
    assert event.result is None


def test_stripe_gateway_without_key_refuses_to_call_stripe() -> None:
    gateway = StripePaymentGateway("", "")
    with pytest.raises(PaymentNotConfigured):
        gateway.retrieve("cs_test_123")


def test_nfr8_live_stripe_keys_refused_outside_production() -> None:
    with pytest.raises(ValidationError):
        Settings(environment="development", stripe_secret_key="sk_live_abc")
    with pytest.raises(ValidationError):
        Settings(environment="test", stripe_publishable_key="pk_live_abc")
    # Production also needs a strong SECRET_KEY (Phase 9 security pass).
    assert Settings(environment="production", stripe_secret_key="sk_live_abc", secret_key="s" * 32)
    assert Settings(environment="development", stripe_secret_key="sk_test_abc")


def test_deferred_pos_hook_sends_nothing() -> None:
    # Phase 4 leaves POSService.submit_paid_order as a no-op hook (Phase 5 fills it in).
    order = Order(pos_status="pending")
    assert DeferredPOSService().submit_paid_order(order) is None
    assert order.pos_status == "pending"


@pytest.mark.skipif(
    not get_settings().stripe_secret_key.startswith("sk_test_"),
    reason="needs a Stripe TEST key (sk_test_) in backend/.env",
)
def test_fr17_live_stripe_test_mode_checkout_session() -> None:
    settings = get_settings()
    gateway = StripePaymentGateway(settings.stripe_secret_key, settings.stripe_webhook_secret)
    started = gateway.create_checkout(
        amount_minor=680,
        order_id=999999,
        payment_id=999999,
        idempotency_key=f"alfies-test-{datetime.now(UTC).timestamp()}",
        success_url="http://localhost:5173/order/999999?session_id={CHECKOUT_SESSION_ID}",
        cancel_url="http://localhost:5173/basket",
        expires_at=datetime.now(UTC) + timedelta(minutes=31),
    )
    assert started.reference.startswith("cs_test_")
    assert gateway.retrieve(started.reference).status == GatewayStatus.PENDING
    assert gateway.expire(started.reference).status == GatewayStatus.DECLINED


def test_basket_model_unchanged_by_failed_payment(
    shopper: TestClient, db: Session, checkout: dict[str, Any], fake_gateway: FakePaymentGateway
) -> None:
    send_webhook(shopper, fake_gateway, "checkout.session.expired", checkout["reference"])
    basket = db.query(Basket).filter_by(session_id=order_of(db, checkout).session_id).one()
    db.refresh(basket)
    assert basket.total == Decimal("6.80")
