"""Basket and BasketItem entities (data dictionary #17-24; FR10-FR14)."""

from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, ForeignKey, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, identity_key

if TYPE_CHECKING:
    from app.models.customer_session import CustomerSession
    from app.models.menu import MenuItem

ZERO = Decimal("0.00")


class Basket(Base):
    __tablename__ = "basket"
    __table_args__ = (CheckConstraint("total >= 0", name="total_non_negative"),)

    basket_id: Mapped[int] = mapped_column(identity_key(), primary_key=True)
    # unique=True: one basket per customer session (ERD 1:1).
    session_id: Mapped[str] = mapped_column(
        String(100),
        ForeignKey("customer_session.session_id", ondelete="CASCADE"),
        unique=True,
    )
    # Stored as in the ERD, but always recalculated server-side on every change (FR13).
    total: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=ZERO, server_default="0.00")

    session: Mapped["CustomerSession"] = relationship(back_populates="basket")
    items: Mapped[list["BasketItem"]] = relationship(
        back_populates="basket",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="BasketItem.basket_item_id",
    )

    def get_items(self) -> list["BasketItem"]:
        return list(self.items)

    def is_empty(self) -> bool:
        return not self.items

    def calculate_total(self) -> Decimal:
        """Sum of line subtotals (FR13). Does not store the result."""
        return sum((line.calculate_subtotal() for line in self.items), ZERO)


class BasketItem(Base):
    __tablename__ = "basket_item"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="quantity_positive"),
        CheckConstraint("unit_price >= 0", name="unit_price_non_negative"),
        # The same menu item appears once per basket; adding it again increases the quantity.
        UniqueConstraint("basket_id", "item_id"),
    )

    basket_item_id: Mapped[int] = mapped_column(identity_key(), primary_key=True)
    basket_id: Mapped[int] = mapped_column(ForeignKey("basket.basket_id", ondelete="CASCADE"))
    item_id: Mapped[int] = mapped_column(ForeignKey("menu_item.item_id", ondelete="CASCADE"))
    quantity: Mapped[int]
    # Display cache refreshed from menu_item.price when the basket is recalculated.
    # Only order_item.unit_price is the price snapshot that counts.
    unit_price: Mapped[Decimal] = mapped_column(Numeric(10, 2))

    basket: Mapped["Basket"] = relationship(back_populates="items")
    menu_item: Mapped["MenuItem"] = relationship()

    def update_quantity(self, quantity: int) -> None:
        self.quantity = quantity

    def calculate_subtotal(self) -> Decimal:
        return self.unit_price * self.quantity
