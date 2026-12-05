"""The payment provider interface (FR17, NFR8, diagrams/08 "Payment Provider").

The service layer only talks to a ``PaymentGateway``. The real adapter is
``StripePaymentGateway`` (Stripe Checkout Sessions, test mode); tests use
``FakePaymentGateway``. No card data ever passes through these classes: the customer
types card details on the provider's hosted page, and we only see the amount, the
status and the provider's reference (NFR8).
"""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Protocol

CURRENCY = "gbp"


class GatewayStatus(StrEnum):
    """What the provider says about one checkout attempt."""

    APPROVED = "approved"  # paid
    DECLINED = "declined"  # failed, expired or cancelled: nothing was charged
    PENDING = "pending"  # still open, or paid by a method that settles later


class PaymentGatewayError(Exception):
    """The provider could not be reached or gave no usable answer (timeout, outage).

    The outcome of the attempt is unknown: callers must verify it, never re-charge."""


class PaymentNotConfigured(PaymentGatewayError):
    """No provider keys are set (e.g. no Stripe test key in ``backend/.env``)."""


class WebhookSignatureError(Exception):
    """A webhook's signature is missing or doesn't match: the request is rejected."""


@dataclass(frozen=True)
class CheckoutStarted:
    """A hosted checkout page was created for one payment attempt."""

    reference: str  # provider reference, e.g. a Stripe Checkout Session id (cs_...)
    checkout_url: str


@dataclass(frozen=True)
class PaymentResult:
    """The provider's view of one attempt (from a webhook or a status check)."""

    reference: str
    status: GatewayStatus
    amount_minor: int | None = None  # pence
    currency: str | None = None


@dataclass(frozen=True)
class WebhookEvent:
    """A verified webhook. ``result`` is None for event types we don't act on."""

    event_id: str
    event_type: str
    result: PaymentResult | None


def to_minor_units(amount: Decimal) -> int:
    """Pounds (Decimal) -> pence (int), exactly. Refuses fractions of a penny."""
    pence = amount * 100
    if pence != pence.to_integral_value():
        raise ValueError("amount has more than two decimal places")
    return int(pence)


class PaymentGateway(Protocol):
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
        """Create a hosted checkout page for one attempt. ``idempotency_key`` is sent to
        the provider so a retried call can never create a second charge."""
        ...

    def retrieve(self, reference: str) -> PaymentResult:
        """Ask the provider for the current status (diagrams/08 "Verify transaction
        status"). Raises ``PaymentGatewayError`` if the provider can't answer."""
        ...

    def expire(self, reference: str) -> PaymentResult:
        """Close an open attempt so it can no longer be paid, then return its status.
        If it was already paid, returns ``APPROVED`` (nothing is closed)."""
        ...

    def parse_webhook(self, payload: bytes, signature: str | None) -> WebhookEvent:
        """Verify the signature on the raw body and map the event. Raises
        ``WebhookSignatureError`` if the signature is bad."""
        ...
