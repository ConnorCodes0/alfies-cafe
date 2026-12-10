"""Data access for customer_order, order_item and payment (FR15-FR17, FR20, NFR9)."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from sqlalchemy import and_, or_, select, update
from sqlalchemy.orm import joinedload

from app.data.repositories.base import Repository
from app.models import (
    CustomerSession,
    MenuItem,
    Order,
    OrderItem,
    OrderPaymentStatus,
    Payment,
    PaymentStatus,
    POSStatus,
)
from app.models.order import ANONYMISED_EMAIL, ANONYMISED_NAME


@dataclass(frozen=True)
class OrderLine:
    """One line to snapshot into an order: the menu item, quantity and price at order time."""

    item: MenuItem
    quantity: int
    unit_price: Decimal


class OrderRepository(Repository):
    def get(self, order_id: int) -> Order | None:
        return self.db.get(Order, order_id)

    def add(
        self,
        session: CustomerSession,
        *,
        customer_name: str,
        customer_email: str,
        customer_phone: str | None,
        notes: str | None,
        total: Decimal,
        lines: Iterable[OrderLine],
    ) -> Order:
        """Insert an order and its lines. ``item_name`` and ``unit_price`` are snapshots.

        The checkout service checks the basket isn't empty (FR14) and computes ``total``.
        """
        order = Order(
            session_id=session.session_id,
            table_id=session.table_id,
            customer_name=customer_name,
            customer_email=customer_email,
            customer_phone=customer_phone,
            notes=notes,
            total=total,
        )
        order.items = [
            OrderItem(
                menu_item=line.item,
                item_name=line.item.name,
                quantity=line.quantity,
                unit_price=line.unit_price,
            )
            for line in lines
        ]
        self.db.add(order)
        self.db.flush()
        return order

    def list_for_session(self, session_id: str) -> list[Order]:
        return list(
            self.db.scalars(
                select(Order).where(Order.session_id == session_id).order_by(Order.order_id)
            )
        )

    def list_awaiting_pos(
        self,
        *,
        stale_sent_before: datetime | None = None,
        max_attempts: int | None = None,
        limit: int | None = None,
    ) -> list[Order]:
        """Paid orders the POS hasn't confirmed yet - for the retry job (FR20, NFR9).

        ``stale_sent_before`` also includes orders stuck at ``sent`` since before that
        time (a crash mid-request); ``max_attempts`` leaves out orders that used them up.
        """
        waiting = Order.pos_status.in_([POSStatus.PENDING.value, POSStatus.FAILED.value])
        if stale_sent_before is not None:
            waiting = or_(
                waiting,
                and_(
                    Order.pos_status == POSStatus.SENT.value,
                    or_(
                        Order.pos_last_attempt_at.is_(None),
                        Order.pos_last_attempt_at < stale_sent_before,
                    ),
                ),
            )
        query = (
            select(Order)
            .where(Order.payment_status == OrderPaymentStatus.PAID.value, waiting)
            .order_by(Order.order_id)
        )
        if max_attempts is not None:
            query = query.where(Order.pos_attempts < max_attempts)
        if limit is not None:
            query = query.limit(limit)
        return list(self.db.scalars(query))

    def lock_for_delivery(self, order_id: int) -> Order | None:
        """Lock one order row for a POS attempt. ``SKIP LOCKED``: if another worker
        already holds it, returns None instead of waiting (no double sending)."""
        return self.db.scalar(
            select(Order)
            .where(Order.order_id == order_id)
            .with_for_update(skip_locked=True)
            .execution_options(populate_existing=True)
        )

    def lock(self, order_id: int) -> Order:
        """Re-read one order with a row lock, waiting for any other holder."""
        order = self.db.scalar(
            select(Order)
            .where(Order.order_id == order_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        assert order is not None
        return order

    def list_undelivered(self) -> list[Order]:
        """Paid orders not confirmed by the POS, whatever their attempts (staff report)."""
        return list(
            self.db.scalars(
                select(Order)
                .where(
                    Order.payment_status == OrderPaymentStatus.PAID.value,
                    Order.pos_status != POSStatus.CONFIRMED.value,
                )
                .order_by(Order.order_id)
            )
        )

    def list_receipts_due(self, limit: int | None = None) -> list[Order]:
        """POS-confirmed paid orders whose receipt email hasn't been sent yet."""
        query = (
            select(Order)
            .where(
                Order.payment_status == OrderPaymentStatus.PAID.value,
                Order.pos_status == POSStatus.CONFIRMED.value,
                Order.receipt_sent_at.is_(None),
                # Anonymised orders (NFR12 retention) have no address to send to.
                Order.customer_email != ANONYMISED_EMAIL,
            )
            .order_by(Order.order_id)
        )
        if limit is not None:
            query = query.limit(limit)
        return list(self.db.scalars(query))

    def anonymise_customer_details_before(self, cutoff: datetime) -> int:
        """NFR12 storage limitation: blank the customer's name, email, phone and notes on
        orders created before ``cutoff``. Totals, items and payment/POS status are kept for
        the café's accounts. Returns how many orders were changed (not committed)."""
        result = self.db.execute(
            update(Order)
            .where(Order.created_at < cutoff, Order.customer_email != ANONYMISED_EMAIL)
            .values(
                customer_name=ANONYMISED_NAME,
                customer_email=ANONYMISED_EMAIL,
                customer_phone=None,
                notes=None,
            )
            .execution_options(synchronize_session=False)
        )
        return int(result.rowcount or 0)


class PaymentRepository(Repository):
    def get(self, payment_id: int) -> Payment | None:
        return self.db.get(Payment, payment_id)

    def get_by_provider_reference(
        self, provider_reference: str, *, for_update: bool = False
    ) -> Payment | None:
        """``for_update=True`` locks the row so duplicate webhooks are applied one after
        the other and the second one sees the first one's result."""
        query = select(Payment).where(Payment.provider_reference == provider_reference)
        if for_update:
            query = query.with_for_update().execution_options(populate_existing=True)
        return self.db.scalar(query)

    def lock(self, payment: Payment) -> Payment:
        """Re-read ``payment`` with a row lock (``SELECT ... FOR UPDATE``)."""
        locked = self.db.scalar(
            select(Payment)
            .where(Payment.payment_id == payment.payment_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        assert locked is not None
        return locked

    def latest_for_order(self, order: Order) -> Payment | None:
        return self.db.scalar(
            select(Payment)
            .where(Payment.order_id == order.order_id)
            .order_by(Payment.payment_id.desc())
            .limit(1)
        )

    def list_pending_for_session(self, session_id: str) -> list[Payment]:
        """Open (``pending``) attempts on any of the session's orders."""
        return list(
            self.db.scalars(
                select(Payment)
                .join(Order)
                .where(
                    Order.session_id == session_id,
                    Payment.status == PaymentStatus.PENDING.value,
                )
                .order_by(Payment.payment_id)
            )
        )

    def set_provider_reference(self, payment: Payment, provider_reference: str) -> None:
        payment.provider_reference = provider_reference
        self.db.flush()

    def get_by_idempotency_key(self, idempotency_key: str) -> Payment | None:
        return self.db.scalar(select(Payment).where(Payment.idempotency_key == idempotency_key))

    def add(self, order: Order, *, amount: Decimal, idempotency_key: str) -> Payment:
        payment = Payment(order=order, amount=amount, idempotency_key=idempotency_key)
        self.db.add(payment)
        self.db.flush()
        return payment

    def list_unresolved(self) -> list[Payment]:
        """Payments whose outcome is unknown - for reconciliation, never re-charged."""
        return list(
            self.db.scalars(
                select(Payment)
                .options(joinedload(Payment.order))
                .where(Payment.status == PaymentStatus.UNRESOLVED.value)
                .order_by(Payment.payment_id)
            )
        )
