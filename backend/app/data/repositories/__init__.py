"""Repositories: one per aggregate. They flush but never commit (see base.py)."""

from app.data.repositories.admin_session_repository import AdminSessionRepository
from app.data.repositories.basket_repository import BasketRepository
from app.data.repositories.manager_repository import ManagerRepository
from app.data.repositories.menu_repository import MenuRepository
from app.data.repositories.order_repository import OrderLine, OrderRepository, PaymentRepository
from app.data.repositories.rating_repository import RatingRepository
from app.data.repositories.table_repository import SessionRepository, TableRepository

__all__ = [
    "AdminSessionRepository",
    "BasketRepository",
    "ManagerRepository",
    "MenuRepository",
    "OrderLine",
    "OrderRepository",
    "PaymentRepository",
    "RatingRepository",
    "SessionRepository",
    "TableRepository",
]
