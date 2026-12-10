"""Basket and checkout services (FR6, FR10-FR15, UC-6 to UC-9, diagrams/03, 07, 08).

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
from app.services.errors import (
    BasketEmpty,
    BasketInvalid,
    InvalidQuantity,
    ItemNotFound,
    ItemNotInBasket,
    ItemUnavailable,
)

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
        basket = self.lock_basket(session.session_id)
        self.recalculate(basket)
        self.db.commit()
        return basket

    def add_item(self, session: CustomerSession, item_id: int, quantity: int = 1) -> Basket:
        """``Basket.addItem`` (FR10, UC-6). Adding an item already in the basket adds to
        that line's quantity, capped at ``MAX_QUANTITY``."""
        check_quantity(quantity)
        basket = self.lock_basket(session.session_id)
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
        basket = self.lock_basket(session.session_id)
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
        basket = self.lock_basket(session.session_id)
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

    def lock_basket(self, session_id: str) -> Basket:
        """The session's basket, row-locked until the transaction ends (NFR2). Every
        checkout/payment path locks the basket *before* any payment row, so the two
        locks are always taken in the same order."""
        basket = self.baskets.get_for_session(session_id, for_update=True)
        if basket is None:
            basket = self.baskets.add(session_id)
        return basket


# --- Checkout (Phase 4: FR14, FR15, UC-9, diagrams/03, 08) --------------------------------


def basket_problems(basket: Basket) -> list[dict[str, object]]:
    """Reasons the basket can't be paid for (diagrams/03 final check). Deleted items are
    already dropped by ``recalculate``; unavailable ones stay in the basket, marked."""
    return [
        {"item_id": line.item_id, "name": line.menu_item.name, "reason": "unavailable"}
        for line in basket.get_items()
        if not line.menu_item.is_available
    ]


def can_checkout(basket: Basket) -> bool:
    """FR14 + diagrams/03: the basket can go to checkout only if it isn't empty and every
    line is still available. Exposed as ``BasketOut.can_checkout`` so the UI never decides."""
    return not basket.is_empty() and not basket_problems(basket)


class CheckoutService:
    """The checkout summary and the final check just before payment."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.basket_service = BasketService(db)

    def get_summary(self, session: CustomerSession) -> tuple[Basket, list[dict[str, object]]]:
        """FR15: the items, quantities, prices and final total, recalculated now (FR13),
        plus any problems that would stop payment. FR14: an empty basket is refused."""
        basket = self.basket_service.lock_basket(session.session_id)
        self.basket_service.recalculate(basket)
        self.db.commit()
        if basket.is_empty():
            raise BasketEmpty()
        return basket, basket_problems(basket)

    def lock_and_check(self, session_id: str) -> Basket:
        """diagrams/03 "Check basket and availability" just before payment: lock and
        recalculate the basket, then refuse it if it's empty (FR14) or has an item that
        can't be ordered (``BasketInvalid`` with the reasons). The lock is kept so the
        basket can't change while the order is created."""
        basket = self.basket_service.lock_basket(session_id)
        self.basket_service.recalculate(basket)
        if basket.is_empty():
            raise BasketEmpty()
        problems = basket_problems(basket)
        if problems:
            raise BasketInvalid(problems)
        return basket
