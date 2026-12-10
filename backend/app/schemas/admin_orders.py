"""Admin POS delivery / reconciliation responses (FR20, NFR9, UC-15). Customer contact
details are never returned (NFR12)."""

from datetime import datetime

from pydantic import BaseModel

from app.models import Order
from app.schemas.common import Money


class AdminOrderLineOut(BaseModel):
    name: str
    quantity: int
    unit_price: Money


class UndeliveredOrderOut(BaseModel):
    order_id: int
    table_number: int
    total: Money
    notes: str | None
    pos_status: str
    pos_reference: str | None
    pos_attempts: int
    pos_last_attempt_at: datetime | None
    needs_staff: bool
    created_at: datetime
    items: list[AdminOrderLineOut]

    @classmethod
    def from_model(cls, order: Order, max_attempts: int) -> "UndeliveredOrderOut":
        return cls(
            order_id=order.order_id,
            table_number=order.table_id,
            total=order.get_total(),
            notes=order.notes,
            pos_status=order.pos_status,
            pos_reference=order.pos_reference,
            pos_attempts=order.pos_attempts,
            pos_last_attempt_at=order.pos_last_attempt_at,
            needs_staff=order.pos_status == "failed" or order.pos_attempts >= max_attempts,
            created_at=order.created_at,
            items=[
                AdminOrderLineOut(
                    name=line.item_name, quantity=line.quantity, unit_price=line.unit_price
                )
                for line in order.items
            ],
        )


class UndeliveredOrderList(BaseModel):
    orders: list[UndeliveredOrderOut]


class UnresolvedPaymentOut(BaseModel):
    payment_id: int
    order_id: int
    # Phase 8: shown on the "Orders needing attention" page (ui-design.md §7.5).
    table_number: int
    amount: Money
    provider_reference: str | None
    created_at: datetime | None


class ReconciliationOut(BaseModel):
    generated_at: datetime
    unresolved_payments: list[UnresolvedPaymentOut]
    undelivered_orders: list[UndeliveredOrderOut]
