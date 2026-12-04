"""Data access for item_rating (Open question 4)."""

from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import func, select

from app.data.repositories.base import Repository
from app.models import ItemRating, OrderItem


class RatingRepository(Repository):
    def get_for_order_item(self, order_item_id: int) -> ItemRating | None:
        return self.db.scalar(select(ItemRating).where(ItemRating.order_item_id == order_item_id))

    def add(self, order_item: OrderItem, rating: int) -> ItemRating:
        row = ItemRating(order_item=order_item, item_id=order_item.item_id, rating=rating)
        self.db.add(row)
        self.db.flush()
        return row

    def average_for_item(self, item_id: int) -> Decimal | None:
        """Average rating to one decimal place (fits menu_item.average_rating NUMERIC(2,1))."""
        average = self.db.scalar(
            select(func.avg(ItemRating.rating)).where(ItemRating.item_id == item_id)
        )
        if average is None:
            return None
        return Decimal(average).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
