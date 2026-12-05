"""POS delivery of paid orders (FR20, NFR9, UC-15, diagrams/08).

``POSDeliveryService`` is the ``POSService`` from diagrams/06 and 08:

1. Only **paid** orders are sent (FR20). The payload has the table number, items,
   quantities, snapshotted prices and notes; ``order_id`` is the idempotency key, so a
   retry can never create a second POS order. Email and phone are never sent (NFR12).
2. Before the call the order is marked ``sent`` and the attempt is counted, and that is
   committed, so a slow POS never holds a database lock.
3. Acknowledged -> ``confirmed`` + ``pos_reference``, then the receipt email is sent.
   Timeout / outage -> ``pending`` (retried with backoff); rejected, or out of attempts
   -> ``failed`` (staff act on it). The paid order is always kept; POS errors are never
   raised to the caller (diagrams/08 "Payment confirmed, POS processing pending").

``retry_undelivered`` is the background retry job: exponential backoff on
``pos_last_attempt_at``, up to ``POS_MAX_ATTEMPTS``, rows locked with ``SKIP LOCKED``.
"""

import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.data.repositories import OrderRepository
from app.integrations.pos import (
    POSAck,
    POSClient,
    POSError,
    POSOrderLine,
    POSOrderPayload,
    POSRejectedError,
)
from app.models import Order, POSStatus
from app.models.base import utc_now
from app.services.errors import OrderNotFound, OrderNotPaid
from app.services.notifications import ReceiptService

logger = logging.getLogger(__name__)

POS_PENDING_MESSAGE = "Payment succeeded, POS processing pending."
POS_CONFIRMED_MESSAGE = "Payment confirmed. Your order has been sent to the café."


def customer_status_message(order: Order) -> str | None:
    """The confirmation-screen line for a paid order (diagrams/08)."""
    if not order.is_paid():
        return None
    if order.pos_status == POSStatus.CONFIRMED:
        return POS_CONFIRMED_MESSAGE
    return POS_PENDING_MESSAGE


def idempotency_key_for(order: Order) -> str:
    return f"alfies-order-{order.order_id}"


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo is not None else value.replace(tzinfo=UTC)


@dataclass(frozen=True)
class _Outcome:
    status: POSStatus
    ack: POSAck | None = None


class POSDeliveryService:
    def __init__(
        self,
        db: Session,
        client: POSClient,
        receipts: ReceiptService | None = None,
        settings: Settings | None = None,
        clock: Callable[[], datetime] = utc_now,
    ) -> None:
        self.db = db
        self.client = client
        self.receipts = receipts
        self.settings = settings or get_settings()
        self.clock = clock
        self.orders = OrderRepository(db)

    # --- payload ---------------------------------------------------------------------------

    def build_payload(self, order: Order) -> POSOrderPayload:
        return POSOrderPayload(
            order_id=order.order_id,
            idempotency_key=idempotency_key_for(order),
            table_number=order.table_id,
            table_reference=order.table.get_table_reference(),
            created_at=_aware(order.created_at).isoformat() if order.created_at else "",
            items=tuple(
                POSOrderLine(
                    item_name=line.item_name,
                    quantity=line.quantity,
                    unit_price=f"{line.unit_price:.2f}",
                )
                for line in order.items
            ),
            total=f"{order.get_total():.2f}",
            notes=order.notes,
            customer_name=order.customer_name,
        )

    # --- diagrams/08 "submitPaidOrder(order)" ----------------------------------------------

    def submit_paid_order(self, order: Order) -> POSStatus | None:
        """Send one paid order. Commits. Returns the new ``pos_status``, or None if another
        worker is delivering it right now. Raises ``OrderNotPaid`` for an unpaid order
        (FR20); never raises for a POS problem."""
        if not order.is_paid():
            raise OrderNotPaid()
        return self._deliver(order.order_id)

    def retry_order(self, order_id: int) -> Order:
        """Manual retry from the admin area: ignores backoff and the attempt limit."""
        order = self.orders.get(order_id)
        if order is None:
            raise OrderNotFound()
        if not order.is_paid():
            raise OrderNotPaid()
        self._deliver(order_id)
        refreshed = self.orders.get(order_id)
        assert refreshed is not None
        return refreshed

    def _deliver(self, order_id: int) -> POSStatus | None:
        order = self.orders.lock_for_delivery(order_id)
        if order is None:
            self.db.commit()
            logger.info("order %s is already being sent to the POS", order_id)
            return None
        if not order.is_paid():
            self.db.commit()
            raise OrderNotPaid()
        if order.pos_status == POSStatus.CONFIRMED:
            self._send_receipt(order)
            self.db.commit()
            return POSStatus.CONFIRMED

        # Record the attempt before calling out, then release the lock (NFR9).
        payload = self.build_payload(order)
        order.pos_status = POSStatus.SENT.value
        order.pos_attempts = (order.pos_attempts or 0) + 1
        order.pos_last_attempt_at = self.clock()
        attempts = order.pos_attempts
        self.db.commit()

        outcome = self._call_pos(payload, attempts)

        order = self.orders.lock(order_id)
        if order.pos_status == POSStatus.CONFIRMED:
            # Another worker confirmed it meanwhile; never downgrade.
            self.db.commit()
            return POSStatus.CONFIRMED
        order.pos_status = outcome.status.value
        if outcome.ack is not None:
            order.pos_reference = outcome.ack.pos_reference
        self.db.commit()
        if outcome.status == POSStatus.CONFIRMED:
            logger.info("order %s confirmed by the POS", order_id)
            self._send_receipt(order)
            self.db.commit()
        return outcome.status

    def _call_pos(self, payload: POSOrderPayload, attempts: int) -> _Outcome:
        order_id = payload.order_id
        out_of_attempts = attempts >= self.settings.pos_max_attempts
        try:
            ack = self.client.send_order(payload)
        except POSRejectedError:
            logger.warning(
                "POS rejected order %s (attempt %s); staff action needed", order_id, attempts
            )
            return _Outcome(POSStatus.FAILED)
        except POSError as exc:
            status = POSStatus.FAILED if out_of_attempts else POSStatus.PENDING
            logger.warning(
                "POS did not confirm order %s (attempt %s, %s); now %s",
                order_id,
                attempts,
                type(exc).__name__,
                status.value,
            )
            return _Outcome(status)
        except Exception:  # an adapter bug must not lose the paid order either
            logger.exception("unexpected POS adapter error for order %s", order_id)
            return _Outcome(POSStatus.FAILED if out_of_attempts else POSStatus.PENDING)
        return _Outcome(POSStatus.CONFIRMED, ack)

    def _send_receipt(self, order: Order) -> None:
        if self.receipts is not None:
            self.receipts.send_receipt(order)

    # --- retry job (NFR9) ------------------------------------------------------------------

    def backoff_delay(self, attempts: int) -> timedelta:
        if attempts <= 0:
            return timedelta(0)
        seconds = self.settings.pos_backoff_base_seconds * 2 ** min(attempts - 1, 20)
        return timedelta(seconds=min(seconds, self.settings.pos_backoff_max_seconds))

    def is_due(self, order: Order, now: datetime) -> bool:
        if order.pos_last_attempt_at is None or order.pos_attempts == 0:
            return True
        if order.pos_status == POSStatus.SENT:
            return True  # already filtered to stale ones
        return now >= _aware(order.pos_last_attempt_at) + self.backoff_delay(order.pos_attempts)

    def retry_undelivered(self, limit: int = 50) -> int:
        """Retry paid orders the POS hasn't confirmed whose backoff has passed and which
        have attempts left. Returns how many are now confirmed."""
        now = self.clock()
        candidates = self.orders.list_awaiting_pos(
            stale_sent_before=now - timedelta(seconds=self.settings.pos_stale_sent_seconds),
            max_attempts=self.settings.pos_max_attempts,
            limit=limit,
        )
        due = [order.order_id for order in candidates if self.is_due(order, now)]
        self.db.commit()
        confirmed = 0
        for order_id in due:
            try:
                if self._deliver(order_id) == POSStatus.CONFIRMED:
                    confirmed += 1
            except Exception:
                self.db.rollback()
                logger.exception("POS retry for order %s failed", order_id)
        return confirmed
