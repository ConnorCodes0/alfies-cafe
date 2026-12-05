"""Data access for basket and basket_item (FR10-FR13).

The rules (unavailable items rejected - FR6, totals recalculated - FR13) are applied by
the basket service; this class only stores rows.
"""

from decimal import Decimal

from sqlalchemy import select

from app.data.repositories.base import Repository
from app.models import Basket, BasketItem, MenuItem


class BasketRepository(Repository):
    def get(self, basket_id: int) -> Basket | None:
        return self.db.get(Basket, basket_id)

    def get_for_session(self, session_id: str, *, for_update: bool = False) -> Basket | None:
        """The session's basket. ``for_update=True`` locks the basket row
        (``SELECT ... FOR UPDATE``) until the transaction ends, so two requests changing
        the same basket at once are applied one after the other (NFR2)."""
        query = select(Basket).where(Basket.session_id == session_id)
        if for_update:
            query = query.with_for_update().execution_options(populate_existing=True)
        return self.db.scalar(query)

    def add(self, session_id: str) -> Basket:
        """Create an empty basket for a session that has none (normally made with the
        session by ``SessionRepository.create``)."""
        basket = Basket(session_id=session_id)
        self.db.add(basket)
        self.db.flush()
        return basket

    def get_line(self, basket: Basket, item_id: int) -> BasketItem | None:
        return self.db.scalar(
            select(BasketItem).where(
                BasketItem.basket_id == basket.basket_id, BasketItem.item_id == item_id
            )
        )

    def add_line(
        self, basket: Basket, item: MenuItem, quantity: int, unit_price: Decimal
    ) -> BasketItem:
        line = BasketItem(menu_item=item, quantity=quantity, unit_price=unit_price)
        basket.items.append(line)
        self.db.flush()
        return line

    def remove_line(self, basket: Basket, line: BasketItem) -> None:
        basket.items.remove(line)
        self.db.flush()

    def list_containing_item(self, item_id: int) -> list[Basket]:
        """Baskets with a line for ``item_id``, locked (``FOR UPDATE``) so a menu-item delete
        and a customer's basket change don't interleave (FR19, NFR2)."""
        query = (
            select(Basket)
            .where(
                Basket.basket_id.in_(
                    select(BasketItem.basket_id).where(BasketItem.item_id == item_id)
                )
            )
            .order_by(Basket.basket_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        return list(self.db.scalars(query))

    def clear(self, basket: Basket) -> None:
        """Remove every line (used once the basket's order is paid)."""
        basket.items.clear()
        basket.total = Decimal("0.00")
        self.db.flush()

    def save_total(self, basket: Basket, total: Decimal) -> None:
        basket.total = total
        self.db.flush()
