"""Order and OrderItem entities (data dictionary #25-36; FR15-FR17, FR20).

``Order`` is mapped to the ``customer_order`` table (``order`` is an SQL keyword).
Customer details are kept here, not on the session, and only collected at checkout
(Open question 9, NFR12). Never log them.
"""

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, allowed_values, identity_key, utc_now
from app.models.enums import OrderPaymentStatus, POSStatus

if TYPE_CHECKING:
    from app.models.menu import MenuItem
    from app.models.payment import Payment
    from app.models.table import CafeTable

ZERO = Decimal("0.00")

# Written over customer details by the retention job (NFR12). The ".invalid" domain is
# reserved (RFC 2606), so no email can ever be delivered to it.
ANONYMISED_NAME = "Anonymised"
ANONYMISED_EMAIL = "anonymised@example.invalid"


class Order(Base):
    __tablename__ = "customer_order"
    __table_args__ = (
        CheckConstraint("total >= 0", name="total_non_negative"),
        CheckConstraint(
            allowed_values("payment_status", OrderPaymentStatus), name="payment_status_allowed"
        ),
        CheckConstraint(allowed_values("pos_status", POSStatus), name="pos_status_allowed"),
        CheckConstraint("pos_attempts >= 0", name="pos_attempts_non_negative"),
        # For the POS retry and reconciliation jobs (NFR9).
        Index("ix_customer_order_payment_status_pos_status", "payment_status", "pos_status"),
    )

    # Also the customer-facing order number.
    order_id: Mapped[int] = mapped_column(identity_key(), primary_key=True)
    session_id: Mapped[str] = mapped_column(
        String(100), ForeignKey("customer_session.session_id", ondelete="RESTRICT")
    )
    # Deliberately denormalised (the session has a table too) so order history stands alone.
    table_id: Mapped[int] = mapped_column(ForeignKey("cafe_table.table_id", ondelete="RESTRICT"))
    customer_name: Mapped[str] = mapped_column(String(100))
    customer_email: Mapped[str] = mapped_column(String(254))
    customer_phone: Mapped[str | None] = mapped_column(String(30))
    total: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    notes: Mapped[str | None] = mapped_column(Text)
    payment_status: Mapped[str] = mapped_column(
        String(20),
        default=OrderPaymentStatus.PENDING.value,
        server_default=OrderPaymentStatus.PENDING.value,
    )
    pos_status: Mapped[str] = mapped_column(
        String(20), default=POSStatus.PENDING.value, server_default=POSStatus.PENDING.value
    )
    pos_reference: Mapped[str | None] = mapped_column(String(255))
    pos_attempts: Mapped[int] = mapped_column(default=0, server_default="0")
    pos_last_attempt_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Set once the receipt email is sent, so it is never sent twice (diagrams/08).
    receipt_sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, server_default=func.now()
    )

    table: Mapped["CafeTable"] = relationship()
    items: Mapped[list["OrderItem"]] = relationship(
        back_populates="order",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="OrderItem.order_item_id",
    )
    payments: Mapped[list["Payment"]] = relationship(
        back_populates="order", order_by="Payment.payment_id"
    )

    def add_notes(self, notes: str | None) -> None:
        self.notes = notes

    def get_total(self) -> Decimal:
        return self.total

    def calculate_total(self) -> Decimal:
        """Sum of the snapshotted line subtotals."""
        return sum((line.calculate_subtotal() for line in self.items), ZERO)

    def update_payment_status(self, status: OrderPaymentStatus) -> None:
        self.payment_status = OrderPaymentStatus(status).value

    def is_paid(self) -> bool:
        return self.payment_status == OrderPaymentStatus.PAID


class OrderItem(Base):
    __tablename__ = "order_item"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="quantity_positive"),
        CheckConstraint("unit_price >= 0", name="unit_price_non_negative"),
    )

    order_item_id: Mapped[int] = mapped_column(identity_key(), primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("customer_order.order_id", ondelete="CASCADE"))
    item_id: Mapped[int] = mapped_column(ForeignKey("menu_item.item_id", ondelete="RESTRICT"))
    # Snapshots taken when the order is created: later menu changes never alter past orders.
    item_name: Mapped[str] = mapped_column(String(100))
    quantity: Mapped[int]
    unit_price: Mapped[Decimal] = mapped_column(Numeric(10, 2))

    order: Mapped["Order"] = relationship(back_populates="items")
    menu_item: Mapped["MenuItem"] = relationship()

    def calculate_subtotal(self) -> Decimal:
        return self.unit_price * self.quantity
