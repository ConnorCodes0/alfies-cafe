"""Payment entity (data dictionary #41-46; FR17, NFR8-NFR9).

No card details are stored - only the provider's reference and the outcome (NFR8 / PCI DSS).
"""

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, allowed_values, utc_now
from app.models.enums import PaymentStatus

if TYPE_CHECKING:
    from app.models.order import CustomerOrder


class Payment(Base):
    __tablename__ = "payment"
    __table_args__ = (
        CheckConstraint("amount >= 0", name="amount_non_negative"),
        CheckConstraint(allowed_values("status", PaymentStatus), name="status_allowed"),
    )

    payment_id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("customer_order.order_id"))
    amount: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    status: Mapped[str] = mapped_column(String(20), default=PaymentStatus.PENDING.value)
    # unique=True (addition): lets the webhook handler (Step 9) detect duplicate notifications.
    provider_reference: Mapped[str | None] = mapped_column(String(255), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    order: Mapped["CustomerOrder"] = relationship(back_populates="payments")
