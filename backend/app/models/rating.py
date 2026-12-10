"""Rating entity - deviation (gap G3).

Objective 4 requires customers to rate items they ordered, but Stage One has no entity
for individual ratings (only MenuItem.average_rating). Linking a rating to an OrderItem
proves the customer actually ordered the item, and unique=True allows one rating each.
"""

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, DateTime, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, utc_now

if TYPE_CHECKING:
    from app.models.order import OrderItem


class Rating(Base):
    __tablename__ = "rating"
    __table_args__ = (CheckConstraint("stars >= 1 AND stars <= 5", name="stars_range"),)

    rating_id: Mapped[int] = mapped_column(primary_key=True)
    order_item_id: Mapped[int] = mapped_column(ForeignKey("order_item.order_item_id"), unique=True)
    stars: Mapped[int]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    order_item: Mapped["OrderItem"] = relationship()
