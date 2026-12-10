"""Basket and BasketItem entities (data dictionary #17-24; FR10-FR14)."""

from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, ForeignKey, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.customer_session import CustomerSession
    from app.models.menu import MenuItem


class Basket(Base):
    __tablename__ = "basket"
    __table_args__ = (CheckConstraint("total >= 0", name="total_non_negative"),)

    basket_id: Mapped[int] = mapped_column(primary_key=True)
    # unique=True: one basket per customer session (ERD 1:1).
    session_id: Mapped[str] = mapped_column(
        String(100), ForeignKey("customer_session.session_id"), unique=True
    )
    # Stored per the data dictionary, but always recalculated server-side by the
    # basket service (Step 5) - never accepted from the client (gap G12).
    total: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), default=Decimal("0.00"), server_default="0.00"
    )

    session: Mapped["CustomerSession"] = relationship(back_populates="basket")
    items: Mapped[list["BasketItem"]] = relationship(
        back_populates="basket", cascade="all, delete-orphan"
    )


class BasketItem(Base):
    __tablename__ = "basket_item"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="quantity_positive"),
        CheckConstraint("unit_price >= 0", name="unit_price_non_negative"),
        # Addition: the same menu item appears once per basket; adding it again
        # increases the quantity instead (FR11).
        UniqueConstraint("basket_id", "item_id", name="uq_basket_item_basket_id_item_id"),
    )

    basket_item_id: Mapped[int] = mapped_column(primary_key=True)
    basket_id: Mapped[int] = mapped_column(ForeignKey("basket.basket_id"))
    item_id: Mapped[int] = mapped_column(ForeignKey("menu_item.item_id"))
    quantity: Mapped[int]
    unit_price: Mapped[Decimal] = mapped_column(Numeric(10, 2))

    basket: Mapped["Basket"] = relationship(back_populates="items")
    menu_item: Mapped["MenuItem"] = relationship()
