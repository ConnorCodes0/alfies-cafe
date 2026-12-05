"""Fixtures for the Phase 4 checkout/payment tests: a fake payment provider and a POS spy.

No Stripe keys or network are needed: ``FakePaymentGateway`` behaves like Stripe
Checkout Sessions, and its webhooks are signed and checked like Stripe's.
"""

from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.api.deps import (
    get_email_service,
    get_payment_gateway,
    get_pos_client,
    get_pos_service,
)
from app.integrations.email import FakeEmailService
from app.integrations.payment import FakePaymentGateway
from app.integrations.pos import FakePOSClient
from app.main import app
from app.models import Order
from tests.integration.factories import make_table


class POSSpy:
    """Records ``submit_paid_order`` calls; contacts nothing (the POS is Phase 5)."""

    def __init__(self) -> None:
        self.submitted: list[int] = []

    def submit_paid_order(self, order: Order) -> None:
        assert order.is_paid(), "FR20: only paid orders may go to the POS"
        self.submitted.append(order.order_id)


@pytest.fixture
def fake_gateway() -> FakePaymentGateway:
    return FakePaymentGateway()


@pytest.fixture
def pos_spy() -> POSSpy:
    return POSSpy()


@pytest.fixture
def checkout_api(
    api: TestClient, fake_gateway: FakePaymentGateway, pos_spy: POSSpy
) -> Iterator[TestClient]:
    """The rolled-back API client wired to the fake provider and the POS spy."""
    app.dependency_overrides[get_payment_gateway] = lambda: fake_gateway
    app.dependency_overrides[get_pos_service] = lambda: pos_spy
    yield api


@pytest.fixture
def shopper(checkout_api: TestClient, db: Session) -> TestClient:
    """A customer who has scanned a table QR code."""
    table = make_table(db)
    response = checkout_api.post("/api/sessions", json={"qr_reference": table.qr_reference})
    assert response.status_code == 201
    return checkout_api


DETAILS: dict[str, Any] = {
    "customer_name": "Sam Customer",
    "customer_email": "sam@example.com",
    "customer_phone": "07700 900123",
    "notes": "No nuts please",
}


# --- Phase 5: the real POSDeliveryService with a scriptable POS and an in-memory mailbox ---


@pytest.fixture
def fake_pos() -> FakePOSClient:
    return FakePOSClient()


@pytest.fixture
def fake_email() -> FakeEmailService:
    return FakeEmailService()


@pytest.fixture
def pos_api(
    api: TestClient,
    fake_gateway: FakePaymentGateway,
    fake_pos: FakePOSClient,
    fake_email: FakeEmailService,
) -> Iterator[TestClient]:
    """Like ``checkout_api`` but with the real POS delivery service (Phase 5): only the
    POS vendor adapter and the mail server are faked."""
    app.dependency_overrides[get_payment_gateway] = lambda: fake_gateway
    app.dependency_overrides[get_pos_client] = lambda: fake_pos
    app.dependency_overrides[get_email_service] = lambda: fake_email
    yield api


@pytest.fixture
def pos_shopper(pos_api: TestClient, db: Session) -> TestClient:
    table = make_table(db)
    response = pos_api.post("/api/sessions", json={"qr_reference": table.qr_reference})
    assert response.status_code == 201
    return pos_api


def send_webhook(
    client: TestClient, gateway: FakePaymentGateway, event_type: str, reference: str, **over: Any
) -> Any:
    body = gateway.event(event_type, reference, **over)
    return client.post(
        "/api/payments/webhook",
        content=body,
        headers={"Stripe-Signature": gateway.sign(body), "Content-Type": "application/json"},
    )
