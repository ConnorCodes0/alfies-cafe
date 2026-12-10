"""Allowed values for constrained text columns (data dictionary #10, #30, #44)."""

from enum import StrEnum


class MenuCategory(StrEnum):
    """Decision D2: the client's six categories were consolidated into three."""

    FOOD = "Food"
    DRINK = "Drink"
    MERCHANDISE = "Merchandise"


class PaymentStatus(StrEnum):
    """Resolves 'allowed values TBD' for CustomerOrder.payment_status and Payment.status."""

    PENDING = "pending"
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class OrderStatus(StrEnum):
    """Order lifecycle, needed to track POS submission (FR20). Not in the original data
    dictionary - added deviation."""

    PENDING_PAYMENT = "pending_payment"
    PAID = "paid"
    SENT_TO_POS = "sent_to_pos"
    POS_FAILED = "pos_failed"
    CANCELLED = "cancelled"
