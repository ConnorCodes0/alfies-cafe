"""Allowed values for constrained text columns.

Each enum is enforced in the database by a CHECK constraint (not a Postgres ENUM type),
because a CHECK is easier to change in a later migration. See BUILD_PLAN.md Open
questions 1, 3 and 10 for the decisions behind these values.
"""

from enum import StrEnum


class MenuCategory(StrEnum):
    """Open question 1: the client's six categories, stored as codes. The UI maps codes to
    labels (e.g. ``cakes_pastries`` -> "Cakes & Pastries")."""

    BREAKFAST = "breakfast"
    LUNCH = "lunch"
    LIGHT_BITES = "light_bites"
    DRINKS = "drinks"
    CAKES_PASTRIES = "cakes_pastries"
    MERCHANDISE = "merchandise"


class PaymentStatus(StrEnum):
    """Open question 3: ``payment.status`` - the outcome of one attempt with the provider.

    ``unresolved`` means the provider could not confirm the outcome; it is reconciled with
    the provider and never charged again automatically (diagrams/08).
    """

    PENDING = "pending"
    APPROVED = "approved"
    DECLINED = "declined"
    UNRESOLVED = "unresolved"


class OrderPaymentStatus(StrEnum):
    """Open question 3: ``customer_order.payment_status`` - a summary of the order's payments,
    written only by the service layer. ``Order.is_paid()`` means ``paid``."""

    PENDING = "pending"
    PAID = "paid"
    DECLINED = "declined"
    UNRESOLVED = "unresolved"


class POSStatus(StrEnum):
    """Open question 10: delivery of a paid order to the café's POS (FR20, diagrams/03, 08)."""

    PENDING = "pending"
    SENT = "sent"
    CONFIRMED = "confirmed"
    FAILED = "failed"


class ManagerRole(StrEnum):
    """Allowed values for ``manager.role`` (NFR7)."""

    MANAGER = "manager"
    ADMIN = "admin"


class AdminAction(StrEnum):
    """Admin actions checked one by one after login (diagrams/09 "Verify permission for
    selected action"). The role -> action policy lives in ``app/services/auth.py``."""

    MENU_VIEW = "menu.view"
    MENU_ADD = "menu.add"
    MENU_UPDATE = "menu.update"
    MENU_DISABLE = "menu.disable"
    MENU_DELETE = "menu.delete"
    # Phase 5: POS delivery / reconciliation report and manual POS retry (UC-15, NFR9).
    ORDERS_VIEW = "orders.view"
    ORDERS_RETRY = "orders.retry"
