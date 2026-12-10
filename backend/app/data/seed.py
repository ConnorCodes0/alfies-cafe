"""Seed the development database with sample data.

Run from backend/ after ``alembic upgrade head``::

    python -m app.data.seed

Creates one menu with at least two items per category (some unavailable), ten tables
with QR references, and one manager account whose password comes from the
``SEED_MANAGER_PASSWORD`` environment variable (or .env) and is stored only as an Argon2
hash (NFR7). Safe to run more than once: existing rows are left alone.
"""

import sys
from dataclasses import dataclass
from decimal import Decimal

from argon2 import PasswordHasher
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.data.repositories import ManagerRepository, MenuRepository, TableRepository
from app.models import Menu, MenuCategory, MenuItem

MENU_NAME = "Alfie's Café Menu"
TABLE_COUNT = 10


@dataclass(frozen=True)
class SeedItem:
    name: str
    description: str
    price: str
    category: MenuCategory
    is_available: bool = True


SEED_ITEMS: tuple[SeedItem, ...] = (
    SeedItem(
        "Full English Breakfast",
        "Bacon, sausage, egg, beans, mushrooms, tomato and toast.",
        "9.50",
        MenuCategory.BREAKFAST,
    ),
    SeedItem(
        "Avocado Toast",
        "Smashed avocado on sourdough with chilli flakes and a poached egg.",
        "7.25",
        MenuCategory.BREAKFAST,
    ),
    SeedItem(
        "Porridge with Berries",
        "Oat porridge topped with mixed berries and honey.",
        "4.95",
        MenuCategory.BREAKFAST,
        is_available=False,
    ),
    SeedItem(
        "Chicken Caesar Wrap",
        "Grilled chicken, romaine, parmesan and Caesar dressing in a flour wrap.",
        "8.50",
        MenuCategory.LUNCH,
    ),
    SeedItem(
        "Tomato and Basil Soup",
        "Homemade soup served with crusty bread. Vegan.",
        "5.75",
        MenuCategory.LUNCH,
    ),
    SeedItem(
        "Halloumi Salad",
        "Grilled halloumi, quinoa, roasted peppers and pomegranate.",
        "8.95",
        MenuCategory.LUNCH,
        is_available=False,
    ),
    SeedItem(
        "Cheese Toastie",
        "Mature cheddar and red onion chutney on toasted bloomer.",
        "4.50",
        MenuCategory.LIGHT_BITES,
    ),
    SeedItem(
        "Sausage Roll",
        "Flaky pastry with a seasoned pork sausage filling.",
        "3.25",
        MenuCategory.LIGHT_BITES,
    ),
    SeedItem("Flat White", "Double espresso with steamed milk.", "3.20", MenuCategory.DRINKS),
    SeedItem("Fresh Orange Juice", "Freshly squeezed orange juice.", "2.95", MenuCategory.DRINKS),
    SeedItem(
        "Iced Matcha Latte",
        "Ceremonial matcha with milk over ice.",
        "3.80",
        MenuCategory.DRINKS,
        is_available=False,
    ),
    SeedItem(
        "Victoria Sponge",
        "Classic sponge with strawberry jam and buttercream.",
        "3.50",
        MenuCategory.CAKES_PASTRIES,
    ),
    SeedItem(
        "Almond Croissant",
        "Butter croissant filled with frangipane and topped with flaked almonds.",
        "2.95",
        MenuCategory.CAKES_PASTRIES,
    ),
    SeedItem(
        "Alfie's Branded Mug",
        "Ceramic mug with the Alfie's Café logo.",
        "8.00",
        MenuCategory.MERCHANDISE,
    ),
    SeedItem(
        "House Blend Coffee Beans (250g)",
        "Our house espresso blend, whole beans.",
        "7.50",
        MenuCategory.MERCHANDISE,
    ),
)


def qr_reference_for(table_number: int) -> str:
    """Development QR references. Real printable codes are generated in Phase 10."""
    return f"alfies-table-{table_number:02d}"


def image_slug(name: str) -> str:
    slug = "".join(c if c.isalnum() else "-" for c in name.lower()).strip("-")
    while "--" in slug:
        slug = slug.replace("--", "-")
    return slug


def image_url_for(name: str) -> str:
    """The item's illustration, shipped in ``frontend/public/images/menu/``."""
    return f"/images/menu/{image_slug(name)}.svg"


def legacy_image_url_for(name: str) -> str:
    """What earlier seeds stored: a ``.jpg`` path that never existed."""
    return f"/images/menu/{image_slug(name)}.jpg"


@dataclass
class SeedResult:
    menus_created: int = 0
    items_created: int = 0
    tables_created: int = 0
    managers_created: int = 0
    images_updated: int = 0


def seed(db: Session, *, manager_username: str, manager_password: str) -> SeedResult:
    """Insert any missing seed rows. Flushes but does not commit."""
    if not manager_password:
        raise ValueError("A manager password is required to seed the manager account.")

    result = SeedResult()
    menus = MenuRepository(db)
    tables = TableRepository(db)
    managers = ManagerRepository(db)

    menu = db.scalar(select(Menu).where(Menu.menu_name == MENU_NAME))
    if menu is None:
        menu = menus.add_menu(MENU_NAME)
        result.menus_created += 1

    existing = {
        row.name: row
        for row in db.scalars(select(MenuItem).where(MenuItem.menu_id == menu.menu_id))
    }
    for item in SEED_ITEMS:
        if item.name in existing:
            # Point items from an older seed at their illustration; an image the manager
            # has since set (URL or upload) is left alone.
            row = existing[item.name]
            if row.image_url == legacy_image_url_for(item.name):
                row.image_url = image_url_for(item.name)
                result.images_updated += 1
            continue
        menus.add_item(
            menu,
            name=item.name,
            description=item.description,
            price=Decimal(item.price),
            image_url=image_url_for(item.name),
            category=item.category,
            is_available=item.is_available,
        )
        result.items_created += 1

    for number in range(1, TABLE_COUNT + 1):
        reference = qr_reference_for(number)
        if tables.get_by_qr_reference(reference) is None:
            tables.add(reference)
            result.tables_created += 1

    if managers.get_by_username(manager_username) is None:
        managers.add(manager_username, PasswordHasher().hash(manager_password))
        result.managers_created += 1

    return result


def main() -> int:
    from app.core.config import get_settings
    from app.data.database import SessionLocal

    settings = get_settings()
    if (
        settings.seed_manager_password is None
        or not settings.seed_manager_password.get_secret_value()
    ):
        print(
            "SEED_MANAGER_PASSWORD is not set. Add it to backend/.env (see .env.example).",
            file=sys.stderr,
        )
        return 1

    with SessionLocal() as db:
        result = seed(
            db,
            manager_username=settings.seed_manager_username,
            manager_password=settings.seed_manager_password.get_secret_value(),
        )
        db.commit()

    images = f" {result.images_updated} item images updated." if result.images_updated else ""
    print(
        f"Seed complete: {result.menus_created} menu, {result.items_created} items, "
        f"{result.tables_created} tables, {result.managers_created} manager created.{images}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
