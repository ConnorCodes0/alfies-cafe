"""ORM models. Importing this package registers every table on Base.metadata."""

from app.models.base import Base
from app.models.basket import Basket, BasketItem
from app.models.customer_session import CustomerSession
from app.models.enums import MenuCategory, OrderStatus, PaymentStatus
from app.models.manager import Manager
from app.models.menu import Menu, MenuItem
from app.models.order import CustomerOrder, OrderItem
from app.models.payment import Payment
from app.models.rating import Rating
from app.models.table import CafeTable

__all__ = [
    "Base",
    "Basket",
    "BasketItem",
    "CafeTable",
    "CustomerOrder",
    "CustomerSession",
    "Manager",
    "Menu",
    "MenuCategory",
    "MenuItem",
    "OrderItem",
    "OrderStatus",
    "Payment",
    "PaymentStatus",
    "Rating",
]
