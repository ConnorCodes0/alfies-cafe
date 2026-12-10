"""Stripe adapter: hosted Checkout Sessions in GBP (FR17, NFR8; Open question 2).

The card is typed on Stripe's own page, so card data never reaches this server. No
customer details are sent to Stripe (NFR12): only the amount, the order number and our
payment id as metadata. Only test keys are used during development; ``Settings`` refuses
an ``sk_live_`` key outside production.
"""

import json
from collections.abc import Mapping
from datetime import datetime
from typing import Any

import stripe

from app.integrations.payment.base import (
    CURRENCY,
    CheckoutStarted,
    GatewayStatus,
    PaymentGatewayError,
    PaymentNotConfigured,
    PaymentResult,
    WebhookEvent,
    WebhookSignatureError,
)

# Checkout Session webhook events we act on (build-logs/phase-04/01-readiness.md §4).
HANDLED_EVENTS = frozenset(
    {
        "checkout.session.completed",
        "checkout.session.async_payment_succeeded",
        "checkout.session.async_payment_failed",
        "checkout.session.expired",
    }
)


def session_status(session: Mapping[str, Any]) -> GatewayStatus:
    """Map a Checkout Session's ``status``/``payment_status`` to our status."""
    if session.get("status") == "expired":
        return GatewayStatus.DECLINED
    if session.get("status") == "complete" and session.get("payment_status") in (
        "paid",
        "no_payment_required",
    ):
        return GatewayStatus.APPROVED
    # "open", or "complete" + "unpaid" (a payment method that settles later).
    return GatewayStatus.PENDING


def session_result(
    session: Mapping[str, Any], status: GatewayStatus | None = None
) -> PaymentResult:
    return PaymentResult(
        reference=str(session["id"]),
        status=status or session_status(session),
        amount_minor=session.get("amount_total"),
        currency=session.get("currency"),
    )


def event_result(event: Mapping[str, Any]) -> WebhookEvent:
    """Map a verified Stripe event (already JSON-decoded) to a ``WebhookEvent``."""
    event_type = str(event.get("type", ""))
    result: PaymentResult | None = None
    if event_type in HANDLED_EVENTS:
        session = event["data"]["object"]
        if event_type == "checkout.session.async_payment_succeeded":
            result = session_result(session, GatewayStatus.APPROVED)
        elif event_type in ("checkout.session.async_payment_failed", "checkout.session.expired"):
            result = session_result(session, GatewayStatus.DECLINED)
        else:
            result = session_result(session)
    return WebhookEvent(event_id=str(event.get("id", "")), event_type=event_type, result=result)


def verify_and_parse(payload: bytes, signature: str | None, secret: str) -> WebhookEvent:
    """Check the ``Stripe-Signature`` header against the raw body, then parse it."""
    if not secret:
        raise PaymentNotConfigured("STRIPE_WEBHOOK_SECRET is not set")
    if not signature:
        raise WebhookSignatureError("missing signature")
    try:
        stripe.WebhookSignature.verify_header(payload, signature, secret)
    except stripe.SignatureVerificationError as exc:
        raise WebhookSignatureError("bad signature") from exc
    try:
        event = json.loads(payload)
    except ValueError as exc:
        raise WebhookSignatureError("body is not JSON") from exc
    return event_result(event)


class StripePaymentGateway:
    def __init__(self, secret_key: str, webhook_secret: str) -> None:
        self._secret_key = secret_key
        self._webhook_secret = webhook_secret

    def _client(self) -> stripe.StripeClient:
        if not self._secret_key:
            raise PaymentNotConfigured("STRIPE_SECRET_KEY is not set")
        return stripe.StripeClient(self._secret_key, max_network_retries=2)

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
        params: dict[str, Any] = {
            "mode": "payment",
            "line_items": [
                {
                    "price_data": {
                        "currency": CURRENCY,
                        "unit_amount": amount_minor,
                        "product_data": {"name": f"Alfie's Café order #{order_id}"},
                    },
                    "quantity": 1,
                }
            ],
            "success_url": success_url,
            "cancel_url": cancel_url,
            "expires_at": int(expires_at.timestamp()),
            "client_reference_id": str(order_id),
            "metadata": {"order_id": str(order_id), "payment_id": str(payment_id)},
        }
        try:
            session = self._client().v1.checkout.sessions.create(
                params=params,  # type: ignore[arg-type]
                options={"idempotency_key": idempotency_key},
            )
        except stripe.StripeError as exc:
            raise PaymentGatewayError(type(exc).__name__) from exc
        if not session.url:
            raise PaymentGatewayError("Stripe returned no checkout URL")
        return CheckoutStarted(reference=session.id, checkout_url=session.url)

    def retrieve(self, reference: str) -> PaymentResult:
        try:
            session = self._client().v1.checkout.sessions.retrieve(reference)
        except stripe.StripeError as exc:
            raise PaymentGatewayError(type(exc).__name__) from exc
        return session_result(session.to_dict())

    def expire(self, reference: str) -> PaymentResult:
        try:
            session = self._client().v1.checkout.sessions.expire(reference)
        except stripe.InvalidRequestError:
            # Only open sessions can be expired: it is already complete or expired.
            return self.retrieve(reference)
        except stripe.StripeError as exc:
            raise PaymentGatewayError(type(exc).__name__) from exc
        return session_result(session.to_dict())

    def parse_webhook(self, payload: bytes, signature: str | None) -> WebhookEvent:
        return verify_and_parse(payload, signature, self._webhook_secret)
