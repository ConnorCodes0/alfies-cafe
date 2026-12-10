"""Item ratings (project objective; Open questions 4 and 19; FR5 display).

Rules (service layer, not the UI):
- only the customer session that placed the order can rate it (others get 404);
- only **paid** orders can be rated;
- one rating per order line (UNIQUE ``item_rating.order_item_id``);
- a rating is a whole number of stars from 1 to 5;
- after each rating ``menu_item.average_rating`` is recalculated (cached, NUMERIC(2,1)).
"""

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.data.repositories import OrderRepository, RatingRepository
from app.models import CustomerSession, ItemRating, MenuItem, Order, OrderItem
from app.services.errors import (
    AlreadyRated,
    InvalidRating,
    ItemNotInOrder,
    OrderNotFound,
    RatingNotAllowed,
)

RATING_MIN = 1
RATING_MAX = 5


class RatingService:
    """``RatingService`` in diagrams/06."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.orders = OrderRepository(db)
        self.ratings = RatingRepository(db)

    def rate_order_item(
        self, session: CustomerSession, order_id: int, item_id: int, rating: int
    ) -> ItemRating:
        """Rate one line of the session's own paid order, then refresh the item's average."""
        if isinstance(rating, bool) or not RATING_MIN <= rating <= RATING_MAX:
            raise InvalidRating()
        order = self.orders.get(order_id)
        if order is None or order.session_id != session.session_id:
            raise OrderNotFound()
        if not order.is_paid():
            raise RatingNotAllowed()
        line = self._line_for_item(order, item_id)
        if self.ratings.get_for_order_item(line.order_item_id) is not None:
            raise AlreadyRated()

        savepoint = self.db.begin_nested()
        try:
            row = self.ratings.add(line, rating)
        except IntegrityError:
            # A concurrent request rated the same line first.
            savepoint.rollback()
            raise AlreadyRated() from None
        savepoint.commit()

        # Lock the menu item so concurrent ratings can't overwrite each other's average.
        item = self.db.scalar(
            select(MenuItem).where(MenuItem.item_id == line.item_id).with_for_update()
        )
        if item is not None:
            item.average_rating = self.ratings.average_for_item(line.item_id)
        self.db.commit()
        return row

    def rated_item_ids(self, order: Order) -> set[int]:
        """Menu item ids of the order's lines that already have a rating (``is_rated``)."""
        line_ids = [line.order_item_id for line in order.items]
        if not line_ids:
            return set()
        rated_lines = set(
            self.db.scalars(
                select(ItemRating.order_item_id).where(ItemRating.order_item_id.in_(line_ids))
            )
        )
        return {line.item_id for line in order.items if line.order_item_id in rated_lines}

    @staticmethod
    def _line_for_item(order: Order, item_id: int) -> OrderItem:
        for line in order.items:
            if line.item_id == item_id:
                return line
        raise ItemNotInOrder()
