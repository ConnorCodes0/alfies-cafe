"""Small helpers that build valid rows for data-layer tests."""

import secrets
from decimal import Decimal

from sqlalchemy.orm import Session

from app.data.repositories import (
    MenuRepository,
    OrderLine,
    OrderRepository,
    SessionRepository,
    TableRepository,
)
from app.models import CafeTable, CustomerSession, Menu, MenuCategory, MenuItem, Order


def make_menu(db: Session) -> Menu:
    return MenuRepository(db).add_menu("Test menu")


def first_or_new_menu(db: Session) -> Menu:
    """The menu the customer API serves (the first one), creating it if needed."""
    return MenuRepository(db).get_first_menu() or make_menu(db)


def make_table(db: Session, qr_reference: str | None = None) -> CafeTable:
    return TableRepository(db).add(qr_reference or f"test-{secrets.token_hex(6)}")


def make_item(
    db: Session,
    menu: Menu,
    *,
    name: str = "Flat White",
    price: str = "3.20",
    category: MenuCategory = MenuCategory.DRINKS,
    is_available: bool = True,
    description: str = "Double espresso with steamed milk.",
) -> MenuItem:
    return MenuRepository(db).add_item(
        menu,
        name=name,
        description=description,
        price=Decimal(price),
        image_url="/images/menu/test.jpg",
        category=category,
        is_available=is_available,
    )


def make_session(db: Session) -> CustomerSession:
    table = TableRepository(db).add(f"test-{secrets.token_hex(6)}")
    return SessionRepository(db).create(table)


def make_order(db: Session, item: MenuItem, *, quantity: int = 1) -> Order:
    session = make_session(db)
    return OrderRepository(db).add(
        session,
        customer_name="Test Customer",
        customer_email="customer@example.com",
        customer_phone=None,
        notes=None,
        total=item.price * quantity,
        lines=[OrderLine(item=item, quantity=quantity, unit_price=item.price)],
    )
