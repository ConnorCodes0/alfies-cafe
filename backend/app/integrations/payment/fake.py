"""In-memory payment gateway for tests and offline development.

Behaves like Stripe Checkout Sessions (same statuses, same idempotency-key behaviour)
and verifies webhooks with the real Stripe signature check, using a test secret.
"""

import hashlib
import hmac
import json
import time
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from app.integrations.payment.base import (
    CURRENCY,
    CheckoutStarted,
    PaymentGatewayError,
    PaymentResult,
    WebhookEvent,
)
from app.integrations.payment.stripe_gateway import session_result, verify_and_parse

FAKE_WEBHOOK_SECRET = "whsec_test_fake_gateway_secret"


@dataclass
class FakePaymentGateway:
    webhook_secret: str = FAKE_WEBHOOK_SECRET
    # Switches tests flip to simulate provider trouble.
    fail_create: bool = False
    unreachable: bool = False
    sessions: dict[str, dict[str, Any]] = field(default_factory=dict)
    create_calls: list[dict[str, Any]] = field(default_factory=list)
    expire_calls: list[str] = field(default_factory=list)
    retrieve_calls: list[str] = field(default_factory=list)
    _by_idempotency_key: dict[str, str] = field(default_factory=dict)

    # --- PaymentGateway ------------------------------------------------------------------

    def create_checkout(
        self,
        *,
        amount_minor: int,
        order_id: int,
        payment_id: int,
        idempotency_key: str,
        success_url: str,
        cancel_url: str,
        expires_at: datetime,
    ) -> CheckoutStarted:
        call = {
            "amount_minor": amount_minor,
            "order_id": order_id,
            "payment_id": payment_id,
            "idempotency_key": idempotency_key,
            "success_url": success_url,
            "cancel_url": cancel_url,
            "expires_at": expires_at,
        }
        self.create_calls.append(call)
        if self.fail_create or self.unreachable:
            raise PaymentGatewayError("fake provider unavailable")
        # Same idempotency key -> same session, as Stripe does.
        if idempotency_key in self._by_idempotency_key:
            reference = self._by_idempotency_key[idempotency_key]
        else:
            reference = f"cs_test_fake_{len(self.sessions) + 1}_{payment_id}"
            self._by_idempotency_key[idempotency_key] = reference
            self.sessions[reference] = {
                "id": reference,
                "status": "open",
                "payment_status": "unpaid",
                "amount_total": amount_minor,
                "currency": CURRENCY,
                "metadata": {"order_id": str(order_id), "payment_id": str(payment_id)},
            }
        return CheckoutStarted(reference, f"https://checkout.stripe.test/{reference}")

    def retrieve(self, reference: str) -> PaymentResult:
        self.retrieve_calls.append(reference)
        if self.unreachable:
            raise PaymentGatewayError("fake provider timeout")
        return session_result(self.sessions[reference])

    def expire(self, reference: str) -> PaymentResult:
        self.expire_calls.append(reference)
        if self.unreachable:
            raise PaymentGatewayError("fake provider timeout")
        session = self.sessions[reference]
        if session["status"] == "open":
            session["status"] = "expired"
        return session_result(session)

    def parse_webhook(self, payload: bytes, signature: str | None) -> WebhookEvent:
        return verify_and_parse(payload, signature, self.webhook_secret)

    # --- test helpers ---------------------------------------------------------------------

    def pay(self, reference: str, *, settled: bool = True) -> dict[str, Any]:
        """The customer completes the hosted page. ``settled=False`` = paid by a method
        that settles later (``payment_status`` stays ``unpaid``)."""
        session = self.sessions[reference]
        session["status"] = "complete"
        session["payment_status"] = "paid" if settled else "unpaid"
        return session

    def event(self, event_type: str, reference: str, **overrides: Any) -> bytes:
        """A Stripe-shaped webhook body for the session's current state."""
        body = {
            "id": f"evt_test_{int(time.time() * 1000)}_{len(self.create_calls)}",
            "object": "event",
            "type": event_type,
            "data": {"object": {**self.sessions[reference], **overrides}},
        }
        return json.dumps(body).encode()

    def sign(self, payload: bytes, *, secret: str | None = None) -> str:
        """A valid ``Stripe-Signature`` header for ``payload``."""
        timestamp = int(time.time())
        signed = f"{timestamp}.".encode() + payload
        digest = hmac.new(
            (secret or self.webhook_secret).encode(), signed, hashlib.sha256
        ).hexdigest()
        return f"t={timestamp},v1={digest}"
