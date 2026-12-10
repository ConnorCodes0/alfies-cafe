"""ORM models. Importing this package registers every table on Base.metadata."""

from app.models.admin_session import AdminSession
from app.models.base import Base
from app.models.basket import Basket, BasketItem
from app.models.customer_session import CustomerSession
from app.models.enums import (
    AdminAction,
    ManagerRole,
    MenuCategory,
    OrderPaymentStatus,
    PaymentStatus,
    POSStatus,
)
from app.models.manager import Manager
from app.models.menu import Menu, MenuItem
from app.models.order import Order, OrderItem
from app.models.payment import Payment
from app.models.rating import ItemRating
from app.models.table import CafeTable

__all__ = [
    "AdminAction",
    "AdminSession",
    "Base",
    "Basket",
    "BasketItem",
    "CafeTable",
    "CustomerSession",
    "ItemRating",
    "Manager",
    "ManagerRole",
    "Menu",
    "MenuCategory",
    "MenuItem",
    "Order",
    "OrderItem",
    "OrderPaymentStatus",
    "POSStatus",
    "Payment",
    "PaymentStatus",
]
