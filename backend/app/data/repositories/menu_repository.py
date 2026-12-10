"""Data access for menu and menu_item (FR3-FR8, FR18-FR19).

Customer-facing queries never return soft-deleted items (Open question 12).
"""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import Select, func, or_, select

from app.data.repositories.base import Repository
from app.models import Menu, MenuCategory, MenuItem
from app.models.base import utc_now


def _escape_like(term: str) -> str:
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


class MenuRepository(Repository):
    def get_menu(self, menu_id: int) -> Menu | None:
        return self.db.get(Menu, menu_id)

    def get_first_menu(self) -> Menu | None:
        """There is one café and one menu."""
        return self.db.scalar(select(Menu).order_by(Menu.menu_id).limit(1))

    def add_menu(self, menu_name: str) -> Menu:
        menu = Menu(menu_name=menu_name)
        self.db.add(menu)
        self.db.flush()
        return menu

    def _live_items(self, menu_id: int) -> Select[tuple[MenuItem]]:
        return select(MenuItem).where(MenuItem.menu_id == menu_id, MenuItem.is_deleted.is_(False))

    def get_item(self, item_id: int, *, include_deleted: bool = False) -> MenuItem | None:
        item = self.db.get(MenuItem, item_id)
        if item is None or (item.is_deleted and not include_deleted):
            return None
        return item

    def list_items(
        self,
        menu_id: int,
        *,
        category: MenuCategory | None = None,
        available_only: bool = False,
    ) -> list[MenuItem]:
        query = self._live_items(menu_id)
        if category is not None:
            query = query.where(MenuItem.category == MenuCategory(category).value)
        if available_only:
            query = query.where(MenuItem.is_available.is_(True))
        return list(self.db.scalars(query.order_by(MenuItem.category, MenuItem.name)))

    def search_items(
        self, menu_id: int, keyword: str, *, category: MenuCategory | None = None
    ) -> list[MenuItem]:
        """Case-insensitive match on name or description (FR7)."""
        pattern = f"%{_escape_like(keyword.strip())}%"
        query = self._live_items(menu_id).where(
            or_(
                MenuItem.name.ilike(pattern, escape="\\"),
                MenuItem.description.ilike(pattern, escape="\\"),
            )
        )
        if category is not None:
            query = query.where(MenuItem.category == MenuCategory(category).value)
        return list(self.db.scalars(query.order_by(MenuItem.name)))

    def list_popular(self, menu_id: int, *, limit: int) -> list[MenuItem]:
        """Available items, highest average rating first, unrated items last (FR9)."""
        query = (
            self._live_items(menu_id)
            .where(MenuItem.is_available.is_(True))
            .order_by(MenuItem.average_rating.desc().nulls_last(), MenuItem.name)
            .limit(limit)
        )
        return list(self.db.scalars(query))

    def add_item(
        self,
        menu: Menu,
        *,
        name: str,
        description: str,
        price: Decimal,
        image_url: str,
        category: MenuCategory,
        is_available: bool = True,
    ) -> MenuItem:
        item = MenuItem(
            menu=menu,
            name=name,
            description=description,
            price=price,
            image_url=image_url,
            category=MenuCategory(category).value,
            is_available=is_available,
        )
        self.db.add(item)
        self.db.flush()
        return item

    def update_item(self, item: MenuItem, **changes: object) -> MenuItem:
        """Apply already-validated field changes (the service validates them)."""
        for field_name, value in changes.items():
            setattr(item, field_name, value)
        self.db.flush()
        return item

    def count_items_with_image(self, image_url: str) -> int:
        """How many items (deleted ones included) still point at this image URL, so a
        shared uploaded file is never deleted from under another item."""
        query = select(func.count()).select_from(MenuItem).where(MenuItem.image_url == image_url)
        return self.db.scalar(query) or 0

    def soft_delete_item(self, item: MenuItem, *, when: datetime | None = None) -> None:
        """Hide an item everywhere without breaking order history. The service layer
        confirms the delete first (FR19) and removes the item from open baskets."""
        item.is_deleted = True
        item.deleted_at = when or utc_now()
        self.db.flush()
