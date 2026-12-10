"""The seed script loads the sample data described in BUILD_PLAN.md Phase 1."""

from collections import Counter
from pathlib import Path

import pytest
from argon2 import PasswordHasher
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.data.seed import (
    MENU_NAME,
    SEED_ITEMS,
    TABLE_COUNT,
    image_url_for,
    legacy_image_url_for,
    qr_reference_for,
    seed,
)
from app.models import CafeTable, Manager, Menu, MenuCategory, MenuItem
from app.services.menu import PLACEHOLDER_IMAGE_URL

PASSWORD = "test-only-seed-password"


def run_seed(db: Session) -> None:
    seed(db, manager_username="seed-manager", manager_password=PASSWORD)


def test_seed_creates_one_menu_with_two_items_per_category(db: Session) -> None:
    run_seed(db)

    menu = db.scalar(select(Menu).where(Menu.menu_name == MENU_NAME))
    assert menu is not None
    counts = Counter(item.category for item in menu.items)
    assert set(counts) == {category.value for category in MenuCategory}
    assert all(count >= 2 for count in counts.values())


def test_seed_includes_at_least_two_unavailable_items(db: Session) -> None:
    run_seed(db)

    unavailable = db.scalars(select(MenuItem).where(MenuItem.is_available.is_(False))).all()
    assert len(unavailable) >= 2


def test_seed_creates_ten_tables_with_qr_references(db: Session) -> None:
    run_seed(db)

    references = set(db.scalars(select(CafeTable.qr_reference)))
    expected = {qr_reference_for(n) for n in range(1, TABLE_COUNT + 1)}
    assert TABLE_COUNT == 10
    assert expected <= references


def test_nfr7_seed_manager_password_is_stored_as_argon2_hash(db: Session) -> None:
    run_seed(db)

    manager = db.scalar(select(Manager).where(Manager.username == "seed-manager"))
    assert manager is not None
    assert manager.credential_hash != PASSWORD
    assert manager.credential_hash.startswith("$argon2")
    assert PasswordHasher().verify(manager.credential_hash, PASSWORD)


def test_seed_can_run_twice_without_duplicates(db: Session) -> None:
    run_seed(db)
    second = seed(db, manager_username="seed-manager", manager_password=PASSWORD)

    assert second.menus_created == 0
    assert second.items_created == 0
    assert second.tables_created == 0
    assert second.managers_created == 0


def test_seed_refuses_empty_manager_password(db: Session) -> None:
    with pytest.raises(ValueError):
        seed(db, manager_username="seed-manager", manager_password="")


FRONTEND_PUBLIC = Path(__file__).resolve().parents[3] / "frontend" / "public"


def test_fr5_every_seed_item_image_and_the_placeholder_exist() -> None:
    """FR5: each seeded item links to an illustration the frontend actually serves."""
    for url in [image_url_for(item.name) for item in SEED_ITEMS] + [PLACEHOLDER_IMAGE_URL]:
        assert (FRONTEND_PUBLIC / url.lstrip("/")).is_file(), url


def test_fr5_reseed_upgrades_old_image_paths_but_keeps_manager_images(db: Session) -> None:
    run_seed(db)
    menu = db.scalar(select(Menu).where(Menu.menu_name == MENU_NAME))
    rows = {i.name: i for i in db.scalars(select(MenuItem).where(MenuItem.menu_id == menu.menu_id))}
    old, chosen = SEED_ITEMS[0].name, SEED_ITEMS[1].name
    rows[old].image_url = legacy_image_url_for(old)
    rows[chosen].image_url = "https://images.example.com/mine.jpg"
    db.flush()

    result = seed(db, manager_username="seed-manager", manager_password=PASSWORD)
    assert result.images_updated == 1
    assert rows[old].image_url == image_url_for(old)
    assert rows[chosen].image_url == "https://images.example.com/mine.jpg"
