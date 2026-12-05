"""Checkout, order and payment API schemas (FR14-FR17, client Q1, Q9).

All amounts come from the service layer. Business validation of the customer details
(required name/email, phone format, notes length) is in ``app/services/orders.py``.
"""

from datetime import datetime

from pydantic import BaseModel

from app.models import Basket, Order, OrderPaymentStatus
from app.schemas.basket import BasketLineOut
from app.schemas.common import Money
from app.services.orders import CheckoutAttempt
from app.services.pos_delivery import customer_status_message


class BasketProblemOut(BaseModel):
    item_id: int
    name: str
    reason: str


class CheckoutSummaryOut(BaseModel):
    """FR15: items, quantities, prices and the final total."""

    items: list[BasketLineOut]
    total: Money
    item_count: int
    can_checkout: bool
    problems: list[BasketProblemOut]

    @classmethod
    def from_model(cls, basket: Basket, problems: list[dict[str, object]]) -> "CheckoutSummaryOut":
        lines = basket.get_items()
        return cls(
            items=[
                BasketLineOut(
                    item_id=line.item_id,
                    name=line.menu_item.name,
                    unit_price=line.unit_price,
                    quantity=line.quantity,
                    subtotal=line.calculate_subtotal(),
                    is_available=line.menu_item.is_available,
                )
                for line in lines
            ],
            total=basket.total,
            item_count=sum(line.quantity for line in lines),
            can_checkout=not problems,
            problems=[BasketProblemOut.model_validate(problem) for problem in problems],
        )


class CreateOrderRequest(BaseModel):
    """Client Q1: name and email required, phone optional. FR16: optional notes."""

    customer_name: str
    customer_email: str
    customer_phone: str | None = None
    notes: str | None = None


class CheckoutStartedOut(BaseModel):
    """Send the customer to ``checkout_url`` (the provider's hosted page)."""

    order_id: int
    payment_id: int
    total: Money
    payment_status: str
    checkout_url: str

    @classmethod
    def from_attempt(cls, attempt: CheckoutAttempt) -> "CheckoutStartedOut":
        return cls(
            order_id=attempt.order.order_id,
            payment_id=attempt.payment.payment_id,
            total=attempt.order.get_total(),
            payment_status=attempt.order.payment_status,
            checkout_url=attempt.checkout_url,
        )


class OrderLineOut(BaseModel):
    item_id: int
    name: str
    unit_price: Money
    quantity: int
    subtotal: Money
    # True once this order line has been rated (Phase 7, Open question 19).
    is_rated: bool = False


class RateItemRequest(BaseModel):
    """Rate one line of a paid order. The 1-5 range is checked in RatingService."""

    item_id: int
    rating: int


class OrderOut(BaseModel):
    """Confirmation screen (client Q9): order number and total, plus the payment and POS
    status (diagrams/08 "Payment confirmed, POS processing pending"). Customer contact
    details are not returned (NFR12)."""

    order_id: int
    total: Money
    payment_status: str
    pos_status: str
    # "Payment succeeded, POS processing pending." while the POS hasn't confirmed (Phase 5).
    status_message: str | None
    can_retry_payment: bool
    notes: str | None
    created_at: datetime
    items: list[OrderLineOut]

    @classmethod
    def from_model(cls, order: Order, rated_item_ids: set[int] | None = None) -> "OrderOut":
        rated = rated_item_ids or set()
        return cls(
            order_id=order.order_id,
            total=order.get_total(),
            payment_status=order.payment_status,
            pos_status=order.pos_status,
            status_message=customer_status_message(order),
            can_retry_payment=order.payment_status == OrderPaymentStatus.DECLINED,
            notes=order.notes,
            created_at=order.created_at,
            items=[
                OrderLineOut(
                    item_id=line.item_id,
                    name=line.item_name,
                    unit_price=line.unit_price,
                    quantity=line.quantity,
                    subtotal=line.calculate_subtotal(),
                    is_rated=line.item_id in rated,
                )
                for line in order.items
            ],
        )
