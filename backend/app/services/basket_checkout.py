"""Basket service (FR6, FR10-FR13, UC-6 to UC-8, diagrams/07). Checkout is Phase 4.

Business rules enforced here, not in the routes:
- an unavailable item can't be added (FR6; diagrams/07 ``addItem`` -> ``isAvailable``);
- quantities are whole numbers from 1 to ``MAX_QUANTITY``;
- every read or change recalculates line subtotals and the total server-side with
  ``Decimal`` and saves the total (FR13).

Each public method runs in one transaction that first locks the basket row, so two
requests changing the same basket are applied one after the other (NFR2) and a failed
request leaves the basket exactly as it was (NFR9).
"""

from decimal import Decimal

from sqlalchemy.orm import Session

from app.data.repositories import BasketRepository, MenuRepository
from app.models import Basket, CustomerSession
from app.services.errors import InvalidQuantity, ItemNotFound, ItemNotInBasket, ItemUnavailable

MIN_QUANTITY = 1
MAX_QUANTITY = 99


def check_quantity(quantity: int) -> None:
    # bool is a subclass of int; True/False are not quantities.
    if isinstance(quantity, bool) or not MIN_QUANTITY <= quantity <= MAX_QUANTITY:
        raise InvalidQuantity()


class BasketService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.baskets = BasketRepository(db)
        self.menus = MenuRepository(db)

    def get_basket(self, session: CustomerSession) -> Basket:
        """The session's basket, freshly recalculated (FR12, FR13)."""
        basket = self._lock_basket(session)
        self.recalculate(basket)
        self.db.commit()
        return basket

    def add_item(self, session: CustomerSession, item_id: int, quantity: int = 1) -> Basket:
        """``Basket.addItem`` (FR10, UC-6). Adding an item already in the basket adds to
        that line's quantity, capped at ``MAX_QUANTITY``."""
        check_quantity(quantity)
        basket = self._lock_basket(session)
        item = self.menus.get_item(item_id)
        if item is None:
            raise ItemNotFound()
        if not item.is_available:  # FR6: MenuItem.isAvailable() (diagrams/07)
            raise ItemUnavailable()

        line = self.baskets.get_line(basket, item_id)
        if line is None:
            self.baskets.add_line(basket, item, quantity, item.get_price())
        else:
            line.update_quantity(min(line.quantity + quantity, MAX_QUANTITY))
        self.recalculate(basket)
        self.db.commit()
        return basket

    def update_quantity(self, session: CustomerSession, item_id: int, quantity: int) -> Basket:
        """``Basket.updateQuantity`` (FR11, UC-8). Use ``remove_item`` to remove a line;
        quantity 0 is rejected. An unavailable item's quantity can go down but not up."""
        check_quantity(quantity)
        basket = self._lock_basket(session)
        line = self.baskets.get_line(basket, item_id)
        if line is None or line.menu_item.is_deleted:
            raise ItemNotInBasket()
        if quantity > line.quantity and not line.menu_item.is_available:
            raise ItemUnavailable()
        line.update_quantity(quantity)
        self.recalculate(basket)
        self.db.commit()
        return basket

    def remove_item(self, session: CustomerSession, item_id: int) -> Basket:
        """``Basket.removeItem`` (FR10, UC-7)."""
        basket = self._lock_basket(session)
        line = self.baskets.get_line(basket, item_id)
        if line is None:
            raise ItemNotInBasket()
        self.baskets.remove_line(basket, line)
        self.recalculate(basket)
        self.db.commit()
        return basket

    def recalculate(self, basket: Basket) -> Decimal:
        """FR13: refresh each line's display price from the current menu price, drop lines
        whose item has been deleted, then recalculate and save the total."""
        for line in list(basket.items):
            if line.menu_item.is_deleted:
                self.baskets.remove_line(basket, line)
            else:
                line.unit_price = line.menu_item.get_price()
        total = basket.calculate_total()
        self.baskets.save_total(basket, total)
        return total

    def _lock_basket(self, session: CustomerSession) -> Basket:
        basket = self.baskets.get_for_session(session.session_id, for_update=True)
        if basket is None:
            basket = self.baskets.add(session.session_id)
        return basket
