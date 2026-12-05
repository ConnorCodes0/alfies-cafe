"""Phase 5: receipt email after POS confirmation (client Q9, NFR8, NFR12, diagrams/03, 08)."""

import logging
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.integrations.email import (
    ConsoleEmailService,
    EmailError,
    EmailMessage,
    FakeEmailService,
    SMTPEmailService,
)
from app.integrations.factory import build_email_service
from app.integrations.payment import FakePaymentGateway
from app.integrations.pos import FakePOSClient
from app.models import MenuItem, Order
from app.services.notifications import ReceiptService
from tests.integration.conftest import DETAILS
from tests.integration.factories import first_or_new_menu, make_item
from tests.integration.test_phase5_pos import order_of, pay, start_checkout


@pytest.fixture
def latte(db: Session) -> MenuItem:
    return make_item(db, first_or_new_menu(db), name="Latte", price="3.40")


def test_client_q9_receipt_sent_once_pos_confirms(
    pos_shopper: TestClient,
    db: Session,
    fake_gateway: FakePaymentGateway,
    fake_email: FakeEmailService,
    latte: MenuItem,
) -> None:
    checkout = start_checkout(pos_shopper, db, (latte, 2))
    pay(pos_shopper, fake_gateway, checkout)
    order = order_of(db, checkout["order_id"])

    assert order.receipt_sent_at is not None
    assert len(fake_email.sent) == 1
    message = fake_email.sent[0]
    assert message.to == DETAILS["customer_email"]
    assert str(order.order_id) in message.subject
    for text in (message.text, message.html or ""):
        assert f"{order.order_id}" in text
        assert "Latte" in text
        assert "£6.80" in text  # total from the snapshotted prices
        assert "No nuts please" in text
        assert "Paid by card" in text
    assert f"Table: {order.table_id}" in message.text


def test_nfr8_receipt_contains_no_card_or_provider_data(
    pos_shopper: TestClient,
    db: Session,
    fake_gateway: FakePaymentGateway,
    fake_email: FakeEmailService,
    latte: MenuItem,
) -> None:
    checkout = start_checkout(pos_shopper, db, (latte, 1))
    pay(pos_shopper, fake_gateway, checkout)
    text = fake_email.sent[0].text + (fake_email.sent[0].html or "")
    assert checkout["reference"] not in text
    assert "card number" not in text.lower()
    assert DETAILS["customer_phone"] not in text


def test_client_q9_no_receipt_while_pos_pending(
    pos_shopper: TestClient,
    db: Session,
    fake_gateway: FakePaymentGateway,
    fake_pos: FakePOSClient,
    fake_email: FakeEmailService,
    latte: MenuItem,
) -> None:
    fake_pos.script("fail")
    checkout = start_checkout(pos_shopper, db, (latte, 1))
    pay(pos_shopper, fake_gateway, checkout)
    assert order_of(db, checkout["order_id"]).receipt_sent_at is None
    assert fake_email.sent == []


def test_client_q9_receipt_never_sent_twice(
    pos_shopper: TestClient,
    db: Session,
    fake_gateway: FakePaymentGateway,
    fake_email: FakeEmailService,
    latte: MenuItem,
) -> None:
    checkout = start_checkout(pos_shopper, db, (latte, 1))
    pay(pos_shopper, fake_gateway, checkout)
    order = order_of(db, checkout["order_id"])
    receipts = ReceiptService(db, fake_email)
    assert receipts.send_receipt(order) is False
    assert receipts.send_due_receipts() == 0
    assert len(fake_email.sent) == 1


def test_client_q9_failed_receipt_is_retried_by_job(
    pos_shopper: TestClient,
    db: Session,
    fake_gateway: FakePaymentGateway,
    fake_email: FakeEmailService,
    latte: MenuItem,
) -> None:
    fake_email.fail_next = 1
    checkout = start_checkout(pos_shopper, db, (latte, 1))
    pay(pos_shopper, fake_gateway, checkout)
    order = order_of(db, checkout["order_id"])
    assert order.pos_status == "confirmed"  # the email failure doesn't affect the order
    assert order.receipt_sent_at is None

    assert ReceiptService(db, fake_email).send_due_receipts() == 1
    assert order_of(db, order.order_id).receipt_sent_at is not None
    assert len(fake_email.sent) == 1


def test_nfr12_receipt_failure_log_has_no_email_address(
    pos_shopper: TestClient,
    db: Session,
    fake_gateway: FakePaymentGateway,
    fake_email: FakeEmailService,
    latte: MenuItem,
    caplog: pytest.LogCaptureFixture,
) -> None:
    fake_email.fail_next = 1
    with caplog.at_level(logging.DEBUG):
        pay(pos_shopper, fake_gateway, start_checkout(pos_shopper, db, (latte, 1)))
    assert "receipt" in caplog.text
    assert DETAILS["customer_email"] not in caplog.text
    assert DETAILS["customer_name"] not in caplog.text
    assert DETAILS["customer_phone"] not in caplog.text


def test_nfr12_console_email_logs_subject_only(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.INFO):
        ConsoleEmailService().send(
            EmailMessage(to="sam@example.com", subject="Receipt 1", text="body")
        )
    assert "Receipt 1" in caplog.text
    assert "sam@example.com" not in caplog.text


class _RecordingSMTP:
    instances: list["_RecordingSMTP"] = []

    def __init__(self, host: str, port: int, timeout: float) -> None:
        self.host, self.port = host, port
        self.sent: list[Any] = []
        self.logged_in = False
        _RecordingSMTP.instances.append(self)

    def __enter__(self) -> "_RecordingSMTP":
        return self

    def __exit__(self, *exc: object) -> None:
        return None

    def starttls(self) -> None:
        pass

    def login(self, user: str, password: str) -> None:
        self.logged_in = True

    def send_message(self, message: Any) -> None:
        self.sent.append(message)


def test_client_q9_smtp_adapter_sends_text_and_html(monkeypatch: pytest.MonkeyPatch) -> None:
    _RecordingSMTP.instances.clear()
    monkeypatch.setattr("app.integrations.email.smtp.smtplib.SMTP", _RecordingSMTP)
    service = SMTPEmailService(host="mail.test", port=1025, sender="cafe@test")
    service.send(
        EmailMessage(to="sam@example.com", subject="Receipt", text="plain", html="<p>x</p>")
    )
    smtp = _RecordingSMTP.instances[0]
    assert (smtp.host, smtp.port) == ("mail.test", 1025)
    mime = smtp.sent[0]
    assert mime["To"] == "sam@example.com"
    assert mime["From"] == "cafe@test"
    assert mime.is_multipart()


def test_client_q9_smtp_failure_raises_email_error_without_address(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def refuse(*args: Any, **kwargs: Any) -> Any:
        raise ConnectionRefusedError("sam@example.com refused")

    monkeypatch.setattr("app.integrations.email.smtp.smtplib.SMTP", refuse)
    with pytest.raises(EmailError) as error:
        SMTPEmailService(host="x", port=1, sender="c").send(
            EmailMessage(to="sam@example.com", subject="s", text="t")
        )
    assert "sam@example.com" not in str(error.value)


def test_email_provider_setting_selects_adapter() -> None:
    assert isinstance(build_email_service(Settings(email_provider="console")), ConsoleEmailService)
    assert isinstance(build_email_service(Settings(email_provider="smtp")), SMTPEmailService)
    with pytest.raises(ValueError):
        build_email_service(Settings(email_provider="pigeon"))


def test_client_q9_receipt_uses_snapshot_price_not_current_menu_price(
    pos_shopper: TestClient,
    db: Session,
    fake_gateway: FakePaymentGateway,
    fake_pos: FakePOSClient,
    latte: MenuItem,
) -> None:
    fake_pos.script("fail")  # confirm later, after the price change
    checkout = start_checkout(pos_shopper, db, (latte, 1))
    pay(pos_shopper, fake_gateway, checkout)
    latte.price = latte.price * 2
    db.commit()
    order: Order = order_of(db, checkout["order_id"])
    email = FakeEmailService()
    order.pos_status = "confirmed"
    db.commit()
    assert ReceiptService(db, email).send_receipt(order) is True
    assert "£3.40" in email.sent[0].text
