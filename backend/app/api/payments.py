"""Payment provider webhook (FR17, NFR8, NFR9, diagrams/08 "Transaction result").

Public (Stripe calls it), so it is protected by the signature on the raw request body.
Idempotent: a repeated event returns 200 and changes nothing.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, Header, Request

from app.api.deps import Gateway, PaymentServiceDep
from app.integrations.payment import PaymentNotConfigured, WebhookSignatureError
from app.schemas.common import ErrorResponse
from app.services.errors import InvalidWebhookSignature, PaymentUnavailable

router = APIRouter(prefix="/api/payments", tags=["payments"])


async def raw_body(request: Request) -> bytes:
    """The exact bytes Stripe signed (re-encoded JSON would fail the signature check)."""
    return await request.body()


@router.post(
    "/webhook",
    responses={
        400: {"model": ErrorResponse, "description": "invalid_signature"},
        503: {"model": ErrorResponse, "description": "payment_unavailable (not configured)"},
    },
)
def payment_webhook(
    payload: Annotated[bytes, Depends(raw_body)],
    gateway: Gateway,
    payments: PaymentServiceDep,
    stripe_signature: Annotated[str | None, Header(alias="Stripe-Signature")] = None,
) -> dict[str, bool]:
    try:
        event = gateway.parse_webhook(payload, stripe_signature)
    except PaymentNotConfigured:
        raise PaymentUnavailable() from None
    except WebhookSignatureError:
        raise InvalidWebhookSignature() from None
    if event.result is not None:
        payments.handle_payment_result(event.result)
    return {"received": True}
