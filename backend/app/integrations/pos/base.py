"""POS interfaces (FR20, UC-15, diagrams/06 and 08 ``POSService.submitPaidOrder``).

Two layers, so the café's real POS can be plugged in later (Open question 5):

- ``POSClient.send_order(payload) -> POSAck`` is the low-level adapter for one POS
  vendor. It raises a ``POSError`` subclass when the POS doesn't acknowledge the order.
- ``POSService.submit_paid_order(order) -> POSStatus`` is the business side
  (``app/services/pos_delivery.py``): it only sends **paid** orders, records the result
  in the ``pos_*`` columns and never raises for a POS outage (diagrams/08: keep the paid
  order, mark POS delivery pending).

Every payload carries ``order_id`` as its idempotency key, so a retry after a timeout
can't create a second order in the POS.
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from app.models import Order, POSStatus


class POSError(Exception):
    """The POS did not acknowledge the order."""


class POSUnavailableError(POSError):
    """Connection refused / 5xx: worth retrying."""


class POSTimeoutError(POSError):
    """No acknowledgement within ``POS_TIMEOUT_SECONDS``: the order may or may not have
    arrived, so it is retried with the same idempotency key."""


class POSRejectedError(POSError):
    """The POS refused the order (4xx / validation): staff need to look at it."""


@dataclass(frozen=True)
class POSOrderLine:
    item_name: str
    quantity: int
    unit_price: str  # two-decimal string, the snapshotted price


@dataclass(frozen=True)
class POSOrderPayload:
    """What the POS receives. Email and phone are never sent (NFR12)."""

    order_id: int
    idempotency_key: str
    table_number: int
    table_reference: str
    created_at: str
    items: tuple[POSOrderLine, ...]
    total: str
    notes: str | None
    customer_name: str

    def to_dict(self) -> dict[str, object]:
        return {
            "order_id": self.order_id,
            "idempotency_key": self.idempotency_key,
            "table_number": self.table_number,
            "table_reference": self.table_reference,
            "created_at": self.created_at,
            "items": [
                {"item_name": i.item_name, "quantity": i.quantity, "unit_price": i.unit_price}
                for i in self.items
            ],
            "total": self.total,
            "notes": self.notes,
            "customer_name": self.customer_name,
        }


@dataclass(frozen=True)
class POSAck:
    """The POS's acknowledgement of one order."""

    pos_reference: str
    received_at: datetime


class POSClient(Protocol):
    def send_order(self, payload: POSOrderPayload) -> POSAck:
        """Send one order. Must be idempotent on ``payload.idempotency_key``. Raises
        ``POSUnavailableError``, ``POSTimeoutError`` or ``POSRejectedError``."""
        ...


class POSService(Protocol):
    def submit_paid_order(self, order: Order) -> POSStatus | None:
        """Send a **paid** order to the café POS. Must never raise for a POS outage: keep
        the paid order and leave ``pos_status`` pending/failed instead (diagrams/08)."""
        ...


class DeferredPOSService:
    """Used when ``POS_PROVIDER=none``: nothing is sent; orders wait at ``pending``."""

    def submit_paid_order(self, order: Order) -> None:
        return None
