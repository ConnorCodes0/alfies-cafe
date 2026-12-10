"""POS interface (FR20, diagrams/08 ``POSService.submitPaidOrder``).

Phase 4 only leaves the hook: ``PaymentService`` calls ``submit_paid_order`` once an
order is paid. ``DeferredPOSService`` contacts nothing and leaves ``pos_status`` as
``pending``; Phase 5 adds the real adapter, the stub POS and the retry job.
"""

from typing import Protocol

from app.models import Order


class POSService(Protocol):
    def submit_paid_order(self, order: Order) -> None:
        """Send a **paid** order to the café POS. Must never raise for a POS outage: keep
        the paid order and leave ``pos_status`` pending/failed instead (diagrams/08)."""
        ...


class DeferredPOSService:
    """Phase 4 placeholder: nothing is sent; the order waits with ``pos_status=pending``."""

    def submit_paid_order(self, order: Order) -> None:
        return None
