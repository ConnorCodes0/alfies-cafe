"""CustomerOrder and OrderItem entities (data dictionary #25-36; FR15-FR17, FR20)."""

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, allowed_values, utc_now
from app.models.enums import OrderStatus, PaymentStatus

if TYPE_CHECKING:
    from app.models.menu import MenuItem
    from app.models.payment import Payment
    from app.models.table import CafeTable


class CustomerOrder(Base):
    __tablename__ = "customer_order"
    __table_args__ = (
        CheckConstraint("total >= 0", name="total_non_negative"),
        CheckConstraint(
            allowed_values("payment_status", PaymentStatus), name="payment_status_allowed"
        ),
        CheckConstraint(allowed_values("status", OrderStatus), name="status_allowed"),
    )

    order_id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[str] = mapped_column(String(100), ForeignKey("customer_session.session_id"))
    table_id: Mapped[int] = mapped_column(ForeignKey("cafe_table.table_id"))
    # Deviation (gap G5): customer details from client answer Q1 - name and email required,
    # phone optional. Missing from the original ERD/data dictionary.
    customer_name: Mapped[str] = mapped_column(String(100))
    customer_email: Mapped[str] = mapped_column(String(255))
    customer_phone: Mapped[str | None] = mapped_column(String(30))
    total: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    notes: Mapped[str | None] = mapped_column(Text)
    payment_status: Mapped[str] = mapped_column(String(20), default=PaymentStatus.PENDING.value)
    # Deviation (gap G10): order lifecycle including POS hand-off.
    status: Mapped[str] = mapped_column(String(20), default=OrderStatus.PENDING_PAYMENT.value)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    table: Mapped["CafeTable"] = relationship()
    items: Mapped[list["OrderItem"]] = relationship(
        back_populates="order", cascade="all, delete-orphan"
    )
    payments: Mapped[list["Payment"]] = relationship(back_populates="order")


class OrderItem(Base):
    __tablename__ = "order_item"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="quantity_positive"),
        CheckConstraint("unit_price >= 0", name="unit_price_non_negative"),
    )

    order_item_id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("customer_order.order_id"))
    item_id: Mapped[int] = mapped_column(ForeignKey("menu_item.item_id"))
    quantity: Mapped[int]
    # Price captured at ordering time, so later menu price changes don't alter past orders.
    unit_price: Mapped[Decimal] = mapped_column(Numeric(10, 2))

    order: Mapped["CustomerOrder"] = relationship(back_populates="items")
    menu_item: Mapped["MenuItem"] = relationship()
