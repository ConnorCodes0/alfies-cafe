"""ItemRating entity - not in the Stage One ERD (Open question 4).

Ratings are a project objective. Linking a rating to an order item proves the customer
ordered the item, and the UNIQUE order_item_id allows one rating per order line. The
service layer only allows paid orders to be rated and refreshes menu_item.average_rating.
"""

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, SmallInteger, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, identity_key, utc_now

if TYPE_CHECKING:
    from app.models.menu import MenuItem
    from app.models.order import OrderItem


class ItemRating(Base):
    __tablename__ = "item_rating"
    __table_args__ = (CheckConstraint("rating >= 1 AND rating <= 5", name="rating_range"),)

    rating_id: Mapped[int] = mapped_column(identity_key(), primary_key=True)
    order_item_id: Mapped[int] = mapped_column(
        ForeignKey("order_item.order_item_id", ondelete="CASCADE"), unique=True
    )
    item_id: Mapped[int] = mapped_column(
        ForeignKey("menu_item.item_id", ondelete="RESTRICT"), index=True
    )
    rating: Mapped[int] = mapped_column(SmallInteger)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, server_default=func.now()
    )

    order_item: Mapped["OrderItem"] = relationship()
    menu_item: Mapped["MenuItem"] = relationship()
