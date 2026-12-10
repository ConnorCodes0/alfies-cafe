"""Payment entity (data dictionary #41-46; FR17, NFR8-NFR9).

No card details are ever stored - only the amount, status and provider reference (NFR8).
One order can have many payments, so a declined attempt and its retry are both kept.
"""

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Numeric, String, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, allowed_values, identity_key, utc_now
from app.models.enums import PaymentStatus

if TYPE_CHECKING:
    from app.models.order import Order


class Payment(Base):
    __tablename__ = "payment"
    __table_args__ = (
        CheckConstraint("amount >= 0", name="amount_non_negative"),
        CheckConstraint(allowed_values("status", PaymentStatus), name="status_allowed"),
        # Unique when present, so duplicate provider webhooks can be detected.
        Index(
            "uq_payment_provider_reference",
            "provider_reference",
            unique=True,
            postgresql_where=text("provider_reference IS NOT NULL"),
        ),
    )

    payment_id: Mapped[int] = mapped_column(identity_key(), primary_key=True)
    order_id: Mapped[int] = mapped_column(
        ForeignKey("customer_order.order_id", ondelete="RESTRICT")
    )
    amount: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    status: Mapped[str] = mapped_column(
        String(20), default=PaymentStatus.PENDING.value, server_default=PaymentStatus.PENDING.value
    )
    provider_reference: Mapped[str | None] = mapped_column(String(255))
    # Sent with every provider call so a retry can never charge twice (diagrams/08).
    idempotency_key: Mapped[str] = mapped_column(String(255), unique=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, server_default=func.now()
    )

    order: Mapped["Order"] = relationship(back_populates="payments")
