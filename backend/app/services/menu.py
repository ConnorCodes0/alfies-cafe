"""Menu service: browse, search, filter and item details (FR3-FR9, UC-1, UC-3 to UC-5).

Customer-facing reads only. Menu management (add/update/disable/delete) is Phase 3.
"""

from dataclasses import dataclass, field

from sqlalchemy.orm import Session

from app.data.repositories import MenuRepository
from app.models import MenuCategory, MenuItem
from app.services.errors import InvalidCategory, ItemNotFound

# Open question 1: categories are stored as codes; these are the labels customers see.
CATEGORY_LABELS: dict[MenuCategory, str] = {
    MenuCategory.BREAKFAST: "Breakfast",
    MenuCategory.LUNCH: "Lunch",
    MenuCategory.LIGHT_BITES: "Light bites",
    MenuCategory.DRINKS: "Drinks",
    MenuCategory.CAKES_PASTRIES: "Cakes & Pastries",
    MenuCategory.MERCHANDISE: "Merchandise",
}

NO_MATCHES_MESSAGE = "No items match your search."
EMPTY_MENU_MESSAGE = "There are no items on the menu yet."
MAX_POPULAR_LIMIT = 20


@dataclass
class CategoryGroup:
    category: MenuCategory
    label: str
    items: list[MenuItem] = field(default_factory=list)


@dataclass
class MenuView:
    """The menu as the customer sees it: items grouped by category (FR3)."""

    menu_name: str
    categories: list[CategoryGroup]
    message: str | None = None

    @property
    def result_count(self) -> int:
        return sum(len(group.items) for group in self.categories)


def parse_category(category: str | None) -> MenuCategory | None:
    """Turn a category code from the request into a ``MenuCategory`` (blank means all)."""
    if category is None or not category.strip():
        return None
    try:
        return MenuCategory(category.strip())
    except ValueError as exc:
        raise InvalidCategory() from exc


class MenuService:
    def __init__(self, db: Session) -> None:
        self.menus = MenuRepository(db)

    def get_items(self, category: str | MenuCategory | None = None) -> MenuView:
        """``Menu.getItems`` (FR3): every live item with its availability, grouped by
        category. Unavailable items are listed (marked) rather than hidden (FR6)."""
        parsed = parse_category(category)
        menu = self.menus.get_first_menu()
        if menu is None:
            return MenuView(menu_name="", categories=[], message=EMPTY_MENU_MESSAGE)
        items = self.menus.list_items(menu.menu_id, category=parsed)
        message = None
        if not items:
            message = NO_MATCHES_MESSAGE if parsed is not None else EMPTY_MENU_MESSAGE
        return MenuView(menu_name=menu.menu_name, categories=_group(items), message=message)

    def search_items(
        self, keyword: str | None, category: str | MenuCategory | None = None
    ) -> MenuView:
        """``Menu.searchItems`` (FR7): case-insensitive match on name or description,
        optionally within one category. No match gives an empty list and a friendly
        message (FR8). A blank keyword falls back to ``get_items``."""
        keyword = (keyword or "").strip()
        if not keyword:
            return self.get_items(category)
        parsed = parse_category(category)
        menu = self.menus.get_first_menu()
        if menu is None:
            return MenuView(menu_name="", categories=[], message=NO_MATCHES_MESSAGE)
        items = self.menus.search_items(menu.menu_id, keyword, category=parsed)
        return MenuView(
            menu_name=menu.menu_name,
            categories=_group(items),
            message=None if items else NO_MATCHES_MESSAGE,
        )

    def get_item_details(self, item_id: int) -> MenuItem:
        """FR4, FR5: one item's details. Soft-deleted items count as not found."""
        item = self.menus.get_item(item_id)
        if item is None:
            raise ItemNotFound()
        return item

    def get_popular_items(self, limit: int = 5) -> list[MenuItem]:
        """FR9 (Could): available items with the best average rating. Ordering frequency
        can be added once paid orders exist (Phase 4)."""
        limit = max(1, min(limit, MAX_POPULAR_LIMIT))
        menu = self.menus.get_first_menu()
        if menu is None:
            return []
        return self.menus.list_popular(menu.menu_id, limit=limit)


def _group(items: list[MenuItem]) -> list[CategoryGroup]:
    """Group items by category in the menu's category order; empty groups are left out.
    Items keep the order the repository returned (by name)."""
    groups = {
        category: CategoryGroup(category, CATEGORY_LABELS[category]) for category in MenuCategory
    }
    for item in items:
        groups[MenuCategory(item.category)].items.append(item)
    return [group for group in groups.values() if group.items]
