"""Phase 5: POS delivery, retries and reconciliation (FR20, NFR9, UC-15, diagrams/08).

The real ``POSDeliveryService`` runs; only the POS vendor adapter (``FakePOSClient``),
the payment provider and the mail server are faked.
"""

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from argon2 import PasswordHasher
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.data.repositories import ManagerRepository, PaymentRepository
from app.integrations.email import FakeEmailService
from app.integrations.payment import FakePaymentGateway
from app.integrations.pos import (
    FakePOSClient,
    POSOrderPayload,
    POSRejectedError,
    POSTimeoutError,
    POSUnavailableError,
    StubPOSClient,
)
from app.jobs.reconcile import build_report, run_once
from app.models import MenuItem, Order, Payment, PaymentStatus
from app.services.errors import OrderNotPaid
from app.services.notifications import ReceiptService
from app.services.pos_delivery import (
    POS_PENDING_MESSAGE,
    POSDeliveryService,
    idempotency_key_for,
)
from tests.integration.conftest import DETAILS, send_webhook
from tests.integration.factories import first_or_new_menu, make_item

PASSWORD = "correct horse battery staple"


@pytest.fixture
def latte(db: Session) -> MenuItem:
    return make_item(db, first_or_new_menu(db), name="Latte", price="3.40")


@pytest.fixture
def scone(db: Session) -> MenuItem:
    return make_item(db, first_or_new_menu(db), name="Scone", price="2.25")


def start_checkout(client: TestClient, db: Session, *items: tuple[MenuItem, int]) -> dict[str, Any]:
    for item, quantity in items:
        response = client.post(
            "/api/basket/items", json={"item_id": item.item_id, "quantity": quantity}
        )
        assert response.status_code == 200, response.text
    body = client.post("/api/orders", json=DETAILS).json()
    payment = db.get(Payment, body["payment_id"])
    assert payment is not None
    body["reference"] = payment.provider_reference
    return body


def pay(client: TestClient, gateway: FakePaymentGateway, checkout: dict[str, Any]) -> None:
    gateway.pay(checkout["reference"])
    response = send_webhook(client, gateway, "checkout.session.completed", checkout["reference"])
    assert response.status_code == 200


def order_of(db: Session, order_id: int) -> Order:
    order = db.get(Order, order_id)
    assert order is not None
    db.refresh(order)
    return order


def settings(**over: Any) -> Settings:
    base: dict[str, Any] = {
        "pos_max_attempts": 3,
        "pos_backoff_base_seconds": 30,
        "pos_backoff_max_seconds": 600,
        "pos_stale_sent_seconds": 120,
    }
    base.update(over)
    return Settings(**base)


class Clock:
    def __init__(self) -> None:
        self.now = datetime.now(UTC)

    def __call__(self) -> datetime:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += timedelta(seconds=seconds)


def delivery(
    db: Session,
    pos: Any,
    email: FakeEmailService | None = None,
    clock: Clock | None = None,
    **over: Any,
) -> POSDeliveryService:
    s = settings(**over)
    receipts = ReceiptService(db, email or FakeEmailService(), s)
    return POSDeliveryService(db, pos, receipts, s, clock=clock or Clock())


@pytest.fixture
def paid_order(
    pos_shopper: TestClient,
    db: Session,
    fake_gateway: FakePaymentGateway,
    fake_pos: FakePOSClient,
    latte: MenuItem,
) -> Order:
    """A paid order whose first POS attempt failed (outage): paid, POS pending."""
    fake_pos.script("fail")
    checkout = start_checkout(pos_shopper, db, (latte, 2))
    pay(pos_shopper, fake_gateway, checkout)
    return order_of(db, checkout["order_id"])


# --- FR20: paid orders go to the POS with table, items, quantities and notes ---------------


def test_fr20_paid_order_sent_to_pos_with_table_items_and_notes(
    pos_shopper: TestClient,
    db: Session,
    fake_gateway: FakePaymentGateway,
    fake_pos: FakePOSClient,
    latte: MenuItem,
    scone: MenuItem,
) -> None:
    checkout = start_checkout(pos_shopper, db, (latte, 2), (scone, 1))
    assert fake_pos.calls == []  # nothing goes to the POS before payment
    pay(pos_shopper, fake_gateway, checkout)

    order = order_of(db, checkout["order_id"])
    assert order.payment_status == "paid"
    assert order.pos_status == "confirmed"
    assert order.pos_reference == f"FAKE-{order.order_id}"
    assert order.pos_attempts == 1

    assert len(fake_pos.calls) == 1
    payload = fake_pos.calls[0]
    assert payload.order_id == order.order_id
    assert payload.idempotency_key == idempotency_key_for(order)
    assert payload.table_number == order.table_id
    assert payload.notes == "No nuts please"
    assert [(i.item_name, i.quantity, i.unit_price) for i in payload.items] == [
        ("Latte", 2, "3.40"),
        ("Scone", 1, "2.25"),
    ]
    assert payload.total == "9.05"


def test_nfr12_pos_payload_has_no_email_or_phone(
    pos_shopper: TestClient,
    db: Session,
    fake_gateway: FakePaymentGateway,
    fake_pos: FakePOSClient,
    latte: MenuItem,
) -> None:
    pay(pos_shopper, fake_gateway, start_checkout(pos_shopper, db, (latte, 1)))
    sent = repr(fake_pos.calls[0].to_dict())
    assert DETAILS["customer_email"] not in sent
    assert DETAILS["customer_phone"] not in sent


def test_fr20_unpaid_order_is_never_sent_to_pos(
    pos_shopper: TestClient, db: Session, fake_pos: FakePOSClient, latte: MenuItem
) -> None:
    checkout = start_checkout(pos_shopper, db, (latte, 1))
    order = order_of(db, checkout["order_id"])
    service = delivery(db, fake_pos)
    with pytest.raises(OrderNotPaid):
        service.submit_paid_order(order)
    assert service.retry_undelivered() == 0
    assert fake_pos.calls == []
    assert order_of(db, order.order_id).pos_attempts == 0


def test_fr20_declined_payment_never_reaches_pos(
    pos_shopper: TestClient,
    db: Session,
    fake_gateway: FakePaymentGateway,
    fake_pos: FakePOSClient,
    latte: MenuItem,
) -> None:
    checkout = start_checkout(pos_shopper, db, (latte, 1))
    send_webhook(pos_shopper, fake_gateway, "checkout.session.expired", checkout["reference"])
    assert order_of(db, checkout["order_id"]).payment_status == "declined"
    assert fake_pos.calls == []


# --- diagrams/08: POS error / timeout keeps the paid order -------------------------------


@pytest.mark.parametrize(
    ("outcome", "expected"), [("fail", "pending"), ("timeout", "pending"), ("reject", "failed")]
)
def test_fr20_pos_error_keeps_paid_order_and_tells_customer_pending(
    pos_shopper: TestClient,
    db: Session,
    fake_gateway: FakePaymentGateway,
    fake_pos: FakePOSClient,
    latte: MenuItem,
    fake_email: FakeEmailService,
    outcome: str,
    expected: str,
) -> None:
    fake_pos.script(outcome)
    checkout = start_checkout(pos_shopper, db, (latte, 1))
    pay(pos_shopper, fake_gateway, checkout)  # the webhook still succeeds

    order = order_of(db, checkout["order_id"])
    assert order.payment_status == "paid"  # the paid order is kept
    assert order.pos_status == expected
    assert order.pos_attempts == 1
    assert order.pos_last_attempt_at is not None
    assert fake_email.sent == []  # no receipt until the POS confirms

    body = pos_shopper.get(f"/api/orders/{order.order_id}").json()
    assert body["payment_status"] == "paid"
    assert body["pos_status"] == expected
    assert body["status_message"] == POS_PENDING_MESSAGE


def test_nfr9_unexpected_pos_adapter_error_does_not_lose_paid_order(
    pos_shopper: TestClient,
    db: Session,
    fake_gateway: FakePaymentGateway,
    fake_pos: FakePOSClient,
    latte: MenuItem,
) -> None:
    def broken(payload: POSOrderPayload) -> Any:
        raise RuntimeError("adapter bug")

    fake_pos.send_order = broken  # type: ignore[method-assign]
    checkout = start_checkout(pos_shopper, db, (latte, 1))
    pay(pos_shopper, fake_gateway, checkout)
    order = order_of(db, checkout["order_id"])
    assert order.payment_status == "paid"
    assert order.pos_status == "pending"


def test_fr20_confirmed_order_shows_confirmed_message(
    pos_shopper: TestClient, db: Session, fake_gateway: FakePaymentGateway, latte: MenuItem
) -> None:
    checkout = start_checkout(pos_shopper, db, (latte, 1))
    pay(pos_shopper, fake_gateway, checkout)
    body = pos_shopper.get(f"/api/orders/{checkout['order_id']}").json()
    assert body["pos_status"] == "confirmed"
    assert body["status_message"] != POS_PENDING_MESSAGE


# --- NFR9: retry job with backoff, max attempts, no duplicates ---------------------------


def test_nfr9_retry_job_delivers_order_after_pos_outage(
    db: Session, paid_order: Order, fake_pos: FakePOSClient
) -> None:
    clock = Clock()
    email = FakeEmailService()
    service = delivery(db, fake_pos, email, clock)

    clock.advance(31)  # past the first backoff step (30 s)
    assert service.retry_undelivered() == 1
    order = order_of(db, paid_order.order_id)
    assert order.pos_status == "confirmed"
    assert order.pos_attempts == 2
    assert len(email.sent) == 1  # receipt after POS confirmation


def test_nfr9_retry_waits_for_exponential_backoff(
    db: Session, paid_order: Order, fake_pos: FakePOSClient
) -> None:
    clock = Clock()
    service = delivery(db, fake_pos, clock=clock)
    calls = len(fake_pos.calls)

    assert service.retry_undelivered() == 0  # just failed: not due yet
    assert len(fake_pos.calls) == calls

    fake_pos.script("fail")
    clock.advance(31)
    service.retry_undelivered()  # attempt 2 fails
    assert len(fake_pos.calls) == calls + 1

    clock.advance(31)  # attempt 2 -> wait 60 s, only 31 passed
    service.retry_undelivered()
    assert len(fake_pos.calls) == calls + 1
    clock.advance(30)
    assert service.retry_undelivered() == 1
    assert len(fake_pos.calls) == calls + 2


def test_nfr9_backoff_is_capped() -> None:
    service = POSDeliveryService(None, FakePOSClient(), settings=settings())  # type: ignore[arg-type]
    assert service.backoff_delay(1) == timedelta(seconds=30)
    assert service.backoff_delay(2) == timedelta(seconds=60)
    assert service.backoff_delay(50) == timedelta(seconds=600)


def test_nfr9_max_attempts_marks_failed_and_stops_retrying(
    db: Session, paid_order: Order, fake_pos: FakePOSClient
) -> None:
    clock = Clock()
    service = delivery(db, fake_pos, clock=clock, pos_max_attempts=3)
    fake_pos.default = "fail"
    for _ in range(5):
        clock.advance(10_000)
        service.retry_undelivered()
    order = order_of(db, paid_order.order_id)
    assert order.pos_attempts == 3
    assert order.pos_status == "failed"
    assert order.payment_status == "paid"
    assert len(fake_pos.calls) == 3


def test_nfr9_retry_job_run_twice_with_recovered_stub_pos_sends_once(
    db: Session, paid_order: Order
) -> None:
    stub = StubPOSClient("fail")
    sent: list[POSOrderPayload] = []
    real_send = stub.send_order

    def counting_send(payload: POSOrderPayload) -> Any:
        sent.append(payload)
        return real_send(payload)

    stub.send_order = counting_send  # type: ignore[method-assign]
    email = FakeEmailService()
    gateway = FakePaymentGateway()
    s = settings(pos_provider="stub")

    def backdate() -> None:
        order = order_of(db, paid_order.order_id)
        order.pos_last_attempt_at = datetime.now(UTC) - timedelta(hours=1)
        db.commit()

    backdate()
    run_once(db, gateway=gateway, pos_client=stub, email=email, settings=s)
    assert order_of(db, paid_order.order_id).pos_status == "pending"  # stub still down
    assert email.sent == []

    stub.mode = StubPOSClient("succeed").mode  # the POS recovers
    backdate()
    first = run_once(db, gateway=gateway, pos_client=stub, email=email, settings=s)
    second = run_once(db, gateway=gateway, pos_client=stub, email=email, settings=s)

    assert first.pos_confirmed == 1
    assert second.pos_confirmed == 0
    assert order_of(db, paid_order.order_id).pos_status == "confirmed"
    assert len(sent) == 2  # one failed attempt, one successful; the second run sends nothing
    assert len(stub.orders) == 1
    assert len(email.sent) == 1  # exactly one receipt


def test_nfr9_max_retries_flags_order_on_reconciliation_report(
    db: Session, paid_order: Order, fake_pos: FakePOSClient, admin: TestClient
) -> None:
    clock = Clock()
    service = delivery(db, fake_pos, clock=clock, pos_max_attempts=3)
    fake_pos.default = "fail"
    for _ in range(3):
        clock.advance(10_000)
        service.retry_undelivered()
    assert order_of(db, paid_order.order_id).pos_status == "failed"

    rows = [
        o
        for o in build_report(db, settings()).undelivered_orders
        if o.order_id == paid_order.order_id
    ]
    assert len(rows) == 1
    assert rows[0].needs_staff is True

    body = admin.get("/api/admin/reconciliation").json()
    flagged = [o for o in body["undelivered_orders"] if o["order_id"] == paid_order.order_id]
    assert len(flagged) == 1
    assert flagged[0]["needs_staff"] is True


def test_nfr9_retry_after_lost_acknowledgement_creates_no_duplicate_pos_order(
    pos_shopper: TestClient,
    db: Session,
    fake_gateway: FakePaymentGateway,
    fake_pos: FakePOSClient,
    latte: MenuItem,
) -> None:
    # The POS stores the order but the acknowledgement times out; the retry resends it.
    fake_pos.script("timeout_after_receive")
    checkout = start_checkout(pos_shopper, db, (latte, 1))
    pay(pos_shopper, fake_gateway, checkout)
    assert order_of(db, checkout["order_id"]).pos_status == "pending"

    clock = Clock()
    clock.advance(31)
    assert delivery(db, fake_pos, clock=clock).retry_undelivered() == 1
    assert len(fake_pos.calls) == 2
    assert fake_pos.calls[0].idempotency_key == fake_pos.calls[1].idempotency_key
    assert fake_pos.created == 1  # one POS order, not two


def test_nfr9_duplicate_webhook_sends_order_to_pos_once(
    pos_shopper: TestClient,
    db: Session,
    fake_gateway: FakePaymentGateway,
    fake_pos: FakePOSClient,
    latte: MenuItem,
) -> None:
    checkout = start_checkout(pos_shopper, db, (latte, 1))
    pay(pos_shopper, fake_gateway, checkout)
    send_webhook(pos_shopper, fake_gateway, "checkout.session.completed", checkout["reference"])
    assert len(fake_pos.calls) == 1
    assert fake_pos.created == 1


def test_nfr9_confirmed_orders_are_not_retried(
    pos_shopper: TestClient,
    db: Session,
    fake_gateway: FakePaymentGateway,
    fake_pos: FakePOSClient,
    latte: MenuItem,
) -> None:
    pay(pos_shopper, fake_gateway, start_checkout(pos_shopper, db, (latte, 1)))
    clock = Clock()
    clock.advance(10_000)
    delivery(db, fake_pos, clock=clock).retry_undelivered()
    assert len(fake_pos.calls) == 1


def test_nfr9_order_stuck_at_sent_is_retried_only_when_stale(
    db: Session, paid_order: Order, fake_pos: FakePOSClient
) -> None:
    clock = Clock()
    paid_order.pos_status = "sent"  # e.g. the process crashed mid-request
    paid_order.pos_last_attempt_at = clock.now
    db.commit()
    service = delivery(db, fake_pos, clock=clock)
    calls = len(fake_pos.calls)

    clock.advance(60)  # still within pos_stale_sent_seconds (120): maybe in flight
    service.retry_undelivered()
    assert len(fake_pos.calls) == calls

    clock.advance(61)
    assert service.retry_undelivered() == 1
    assert order_of(db, paid_order.order_id).pos_status == "confirmed"


# --- stub POS (development) ---------------------------------------------------------------


def _payload(order_id: int = 7) -> POSOrderPayload:
    return POSOrderPayload(
        order_id=order_id,
        idempotency_key=f"alfies-order-{order_id}",
        table_number=3,
        table_reference="alfies-table-03",
        created_at="2026-12-05T10:00:00+00:00",
        items=(),
        total="0.00",
        notes=None,
        customer_name="Sam",
    )


def test_fr20_stub_pos_is_idempotent_on_order_reference() -> None:
    stub = StubPOSClient("succeed")
    first = stub.send_order(_payload())
    second = stub.send_order(_payload())
    assert first == second
    assert len(stub.orders) == 1


@pytest.mark.parametrize(
    ("mode", "error"),
    [("fail", POSUnavailableError), ("timeout", POSTimeoutError), ("reject", POSRejectedError)],
)
def test_fr20_stub_pos_can_fail_time_out_or_reject(mode: str, error: type[Exception]) -> None:
    with pytest.raises(error):
        StubPOSClient(mode).send_order(_payload())


# --- reconciliation job and admin report (UC-15, NFR7) -------------------------------------


def test_nfr9_job_reconciles_unresolved_payment_then_sends_to_pos(
    pos_shopper: TestClient,
    db: Session,
    fake_gateway: FakePaymentGateway,
    fake_pos: FakePOSClient,
    latte: MenuItem,
) -> None:
    checkout = start_checkout(pos_shopper, db, (latte, 1))
    fake_gateway.unreachable = True
    assert (
        pos_shopper.get(f"/api/orders/{checkout['order_id']}").json()["payment_status"]
        == "unresolved"
    )
    report = build_report(db, settings())
    assert [p.order_id for p in report.unresolved_payments] == [checkout["order_id"]]

    fake_gateway.unreachable = False
    fake_gateway.pay(checkout["reference"])
    email = FakeEmailService()
    result = run_once(
        db, gateway=fake_gateway, pos_client=fake_pos, email=email, settings=settings()
    )

    assert result.payments_resolved == 1
    order = order_of(db, checkout["order_id"])
    assert order.payment_status == "paid"
    assert order.pos_status == "confirmed"
    assert len(fake_pos.calls) == 1
    assert len(email.sent) == 1
    assert build_report(db, settings()).unresolved_payments == []


def test_nfr9_reconciliation_report_lists_undelivered_orders(
    db: Session, paid_order: Order
) -> None:
    report = build_report(db, settings())
    rows = [o for o in report.undelivered_orders if o.order_id == paid_order.order_id]
    assert len(rows) == 1
    assert rows[0].pos_status == "pending"
    assert rows[0].table_number == paid_order.table_id
    assert rows[0].needs_staff is False


@pytest.fixture
def admin(pos_api: TestClient, db: Session) -> TestClient:
    ManagerRepository(db).add("phase5-manager", PasswordHasher().hash(PASSWORD))
    response = pos_api.post(
        "/api/admin/login", json={"username": "phase5-manager", "password": PASSWORD}
    )
    assert response.status_code == 200, response.text
    return pos_api


def test_uc15_admin_lists_undelivered_orders_without_contact_details(
    paid_order: Order, admin: TestClient
) -> None:
    response = admin.get("/api/admin/orders/undelivered")
    assert response.status_code == 200
    rows = [o for o in response.json()["orders"] if o["order_id"] == paid_order.order_id]
    assert len(rows) == 1
    row = rows[0]
    assert row["table_number"] == paid_order.table_id
    assert row["pos_status"] == "pending"
    assert row["pos_attempts"] == 1
    assert row["notes"] == "No nuts please"
    assert row["items"] == [{"name": "Latte", "quantity": 2, "unit_price": "3.40"}]
    assert DETAILS["customer_email"] not in response.text
    assert DETAILS["customer_phone"] not in response.text


def test_uc15_admin_manual_pos_retry_confirms_order(
    db: Session, paid_order: Order, admin: TestClient, fake_pos: FakePOSClient
) -> None:
    response = admin.post(f"/api/admin/orders/{paid_order.order_id}/pos-retry", json={})
    assert response.status_code == 200, response.text
    assert response.json()["pos_status"] == "confirmed"
    assert order_of(db, paid_order.order_id).pos_status == "confirmed"
    assert fake_pos.created == 1
    listed = admin.get("/api/admin/orders/undelivered").json()["orders"]
    assert paid_order.order_id not in [o["order_id"] for o in listed]


def test_fr20_admin_retry_unknown_order_is_404(admin: TestClient, fake_pos: FakePOSClient) -> None:
    assert admin.post("/api/admin/orders/999999999/pos-retry", json={}).status_code == 404
    assert fake_pos.calls == []


def test_fr20_admin_retry_refuses_unpaid_order(
    pos_shopper: TestClient, db: Session, latte: MenuItem, fake_pos: FakePOSClient
) -> None:
    checkout = start_checkout(pos_shopper, db, (latte, 1))
    ManagerRepository(db).add("phase5-manager-2", PasswordHasher().hash(PASSWORD))
    login = pos_shopper.post(
        "/api/admin/login", json={"username": "phase5-manager-2", "password": PASSWORD}
    )
    assert login.status_code == 200
    response = pos_shopper.post(f"/api/admin/orders/{checkout['order_id']}/pos-retry", json={})
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "order_not_paid"
    assert fake_pos.calls == []


def test_uc15_admin_reconciliation_report(paid_order: Order, admin: TestClient) -> None:
    response = admin.get("/api/admin/reconciliation")
    assert response.status_code == 200
    body = response.json()
    assert "unresolved_payments" in body
    assert paid_order.order_id in [o["order_id"] for o in body["undelivered_orders"]]


def test_uc15_reconciliation_unresolved_payment_shows_table_number(
    paid_order: Order, admin: TestClient, db: Session
) -> None:
    """Phase 8: the "Orders needing attention" page shows the table for each payment."""
    unresolved = PaymentRepository(db).add(
        paid_order, amount=paid_order.total, idempotency_key="phase8-unresolved"
    )
    unresolved.status = PaymentStatus.UNRESOLVED.value
    db.flush()

    body = admin.get("/api/admin/reconciliation").json()
    row = next(p for p in body["unresolved_payments"] if p["payment_id"] == unresolved.payment_id)
    assert row["order_id"] == paid_order.order_id
    assert row["table_number"] == paid_order.table_id
    assert "customer_email" not in row  # NFR12


def test_nfr7_pos_admin_routes_need_login(pos_api: TestClient) -> None:
    assert pos_api.get("/api/admin/orders/undelivered").status_code == 401
    assert pos_api.get("/api/admin/reconciliation").status_code == 401
    assert pos_api.post("/api/admin/orders/1/pos-retry", json={}).status_code == 401
