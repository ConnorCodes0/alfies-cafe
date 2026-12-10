"""Menu services.

``MenuService``: customer browse, search, filter and item details (FR3-FR9, UC-1,
UC-3 to UC-5). ``MenuManagementService``: manager add/update/disable/delete (FR18, FR19,
UC-11 to UC-14).
"""

import logging
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation

from sqlalchemy.orm import Session

from app.data.repositories import MenuRepository
from app.integrations.storage import ImageStorage
from app.models import MenuCategory, MenuItem
from app.services.basket_checkout import BasketService
from app.services.errors import (
    InvalidCategory,
    InvalidMenuItem,
    InvalidPrice,
    ItemNotFound,
)

logger = logging.getLogger(__name__)

TWO_PLACES = Decimal("0.01")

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


MAX_PRICE = Decimal("99999999.99")  # NUMERIC(10,2)
NAME_MAX_LENGTH = 100
IMAGE_URL_MAX_LENGTH = 255
# Stored when an item is added without an image URL because a photo is uploaded straight
# after (the admin Add page: create, then POST .../image). Shipped with the frontend
# (frontend/public), so it always exists; never deleted, as it isn't one of our uploads.
PLACEHOLDER_IMAGE_URL = "/images/menu/placeholder.svg"
EDITABLE_FIELDS = frozenset(
    {"name", "description", "price", "image_url", "category", "is_available"}
)


def validate_price(price: Decimal | int | str) -> Decimal:
    """Data dictionary #7: price >= 0, at most two decimal places, fits NUMERIC(10,2).
    Always a ``Decimal`` - never a float."""
    if isinstance(price, float | bool):
        raise InvalidPrice()
    try:
        value = Decimal(str(price).strip())
    except (InvalidOperation, ValueError) as exc:
        raise InvalidPrice() from exc
    if not value.is_finite() or value < 0 or value > MAX_PRICE:
        raise InvalidPrice()
    if value != value.quantize(TWO_PLACES):
        raise InvalidPrice("Price can have at most two decimal places (pounds and pence).")
    return value.quantize(TWO_PLACES)


def _required_text(value: object, field_name: str, max_length: int | None = None) -> str:
    if not isinstance(value, str) or not value.strip():
        raise InvalidMenuItem(f"The item's {field_name} is required.")
    text = value.strip()
    if max_length is not None and len(text) > max_length:
        raise InvalidMenuItem(f"The item's {field_name} must be {max_length} characters or fewer.")
    return text


def _validate_image_url(value: object) -> str:
    """An image URL typed by the manager: an absolute http(s) URL or a site path such as
    ``/images/menu/latte.jpg``. Uploaded files get theirs from ``MenuImageService``."""
    url = _required_text(value, "image URL", IMAGE_URL_MAX_LENGTH)
    if not (
        url.startswith(("https://", "http://"))
        or (url.startswith("/") and not url.startswith("//"))
    ):
        raise InvalidMenuItem("The image URL must start with https://, http:// or /.")
    if any(char.isspace() for char in url):
        raise InvalidMenuItem("The image URL can't contain spaces.")
    return url


def _validate_category(value: object) -> MenuCategory:
    if not isinstance(value, str):
        raise InvalidCategory()
    category = parse_category(value)
    if category is None:
        raise InvalidMenuItem("The item's category is required.")
    return category


def _validate_field(field_name: str, value: object) -> object:
    if field_name == "name":
        return _required_text(value, "name", NAME_MAX_LENGTH)
    if field_name == "description":
        return _required_text(value, "description")
    if field_name == "price":
        if value is None:
            raise InvalidPrice()
        return validate_price(value)  # type: ignore[arg-type]
    if field_name == "image_url":
        return _validate_image_url(value)
    if field_name == "category":
        return _validate_category(value).value
    if field_name == "is_available":
        if not isinstance(value, bool):
            raise InvalidMenuItem("Availability must be true or false.")
        return value
    raise InvalidMenuItem(f"'{field_name}' can't be changed.")


class MenuManagementService:
    """Manager-only menu management (FR18, FR19, UC-11 to UC-14, client Q11, Q13).

    ``Menu.addItem`` / ``updateItem`` / ``disableItem`` / ``removeItem`` in diagrams/06
    and 09. Authorisation is checked by ``AuthService`` before these are called; this
    class owns the business rules and the transaction."""

    def __init__(self, db: Session, images: ImageStorage | None = None) -> None:
        self.db = db
        self.menus = MenuRepository(db)
        # Only needed by ``update_item``, to delete an uploaded image the edit replaced.
        self.images = images

    def list_items(self) -> list[MenuItem]:
        """Every item that isn't deleted, including disabled ones (UC-11)."""
        menu = self.menus.get_first_menu()
        return [] if menu is None else self.menus.list_items(menu.menu_id)

    def get_item(self, item_id: int) -> MenuItem:
        item = self.menus.get_item(item_id)
        if item is None:
            raise ItemNotFound()
        return item

    def add_item(
        self,
        *,
        name: object,
        description: object,
        price: object,
        category: object,
        image_url: object = None,
        is_available: object = True,
    ) -> MenuItem:
        """``Menu.addItem(item)`` (UC-12): validate, then add to the café's menu. Without
        an image URL the item gets ``PLACEHOLDER_IMAGE_URL`` until a photo is uploaded."""
        if image_url is None:
            image_url = PLACEHOLDER_IMAGE_URL
        values = {
            field_name: _validate_field(field_name, value)
            for field_name, value in {
                "name": name,
                "description": description,
                "price": price,
                "image_url": image_url,
                "category": category,
                "is_available": is_available,
            }.items()
        }
        menu = self.menus.get_first_menu() or self.menus.add_menu("Alfie's Café")
        item = self.menus.add_item(menu, **values)  # type: ignore[arg-type]
        self.db.commit()
        return item

    def update_item(self, item_id: int, changes: dict[str, object]) -> MenuItem:
        """``Menu.updateItem(itemID, changes)`` (Open question 13): partial update,
        including price. Past orders keep their own ``unit_price`` snapshot; open baskets
        pick up the new price on their next recalculation (FR13)."""
        if not changes:
            raise InvalidMenuItem("Nothing to update: send at least one field.")
        unknown = set(changes) - EDITABLE_FIELDS
        if unknown:
            raise InvalidMenuItem(f"'{sorted(unknown)[0]}' can't be changed.")
        validated = {name: _validate_field(name, value) for name, value in changes.items()}
        item = self.get_item(item_id)
        old_image_url = item.image_url
        self.menus.update_item(item, **validated)
        self.db.commit()
        if self.images is not None and item.image_url != old_image_url:
            release_image_if_unused(self.db, self.images, old_image_url)
        return item

    def set_availability(self, item_id: int, available: bool) -> MenuItem:
        """``Menu.disableItem(itemID)`` -> ``MenuItem.setAvailability(false)`` (UC-14,
        client Q11). Disabled items stay visible to customers but can't be added (FR6).
        Safe to repeat."""
        item = self.get_item(item_id)
        item.set_availability(available)
        self.db.flush()
        self.db.commit()
        return item

    def remove_item(self, item_id: int) -> None:
        """``Menu.removeItem(itemID)`` (UC-13, FR19), after the confirmation step has been
        checked. A soft delete (Open question 12): hidden from every customer query and
        removed from open baskets (whose totals are recalculated, FR13) in the same
        transaction; past orders keep their snapshot of the name and price."""
        item = self.get_item(item_id)
        self.menus.soft_delete_item(item)
        baskets = BasketService(self.db)
        for basket in baskets.baskets.list_containing_item(item.item_id):
            baskets.recalculate(basket)
        self.db.commit()


def release_image_if_unused(db: Session, storage: ImageStorage, image_url: str) -> None:
    """After an item's image has changed (and been committed): delete the old file if it
    was one of our uploads and no item still uses it. External URLs and the placeholder
    are never touched. A failed delete only leaves a harmless orphan file, so it is
    logged rather than raised (the new image is already saved)."""
    if not storage.owns(image_url):
        return
    if MenuRepository(db).count_items_with_image(image_url) > 0:
        return
    try:
        storage.delete(image_url)
    except OSError:
        logger.warning("Could not delete replaced menu image %s", image_url, exc_info=True)


def _group(items: list[MenuItem]) -> list[CategoryGroup]:
    """Group items by category in the menu's category order; empty groups are left out.
    Items keep the order the repository returned (by name)."""
    groups = {
        category: CategoryGroup(category, CATEGORY_LABELS[category]) for category in MenuCategory
    }
    for item in items:
        groups[MenuCategory(item.category)].items.append(item)
    return [group for group in groups.values() if group.items]
