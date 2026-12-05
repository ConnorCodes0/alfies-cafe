"""Receipt email (client Q9, diagrams/03 and 08 "Send confirmation email with receipt").

Sent only once the POS has confirmed the order, and at most once (``receipt_sent_at``).
If sending fails, it is logged with the order id only (never the address, NFR12) and
the retry job tries again. Contains no card data (NFR8): just "paid by card".
"""

import html
import logging
from collections.abc import Callable
from datetime import datetime

from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.data.repositories import OrderRepository
from app.integrations.email import EmailError, EmailMessage, EmailService
from app.models import Order, POSStatus
from app.models.base import utc_now

logger = logging.getLogger(__name__)


def _money(value: object) -> str:
    return f"£{value:.2f}" if value is not None else ""


class ReceiptService:
    def __init__(
        self,
        db: Session,
        email: EmailService,
        settings: Settings | None = None,
        clock: Callable[[], datetime] = utc_now,
    ) -> None:
        self.db = db
        self.email = email
        self.settings = settings or get_settings()
        self.clock = clock
        self.orders = OrderRepository(db)

    def build_receipt(self, order: Order) -> EmailMessage:
        cafe = self.settings.cafe_name
        when = order.created_at.strftime("%d/%m/%Y %H:%M") if order.created_at else ""
        lines = [
            (line.item_name, line.quantity, line.unit_price, line.calculate_subtotal())
            for line in order.items
        ]
        text_rows = [
            f"  {name} x {qty} @ {_money(price)} = {_money(sub)}" for name, qty, price, sub in lines
        ]
        notes = order.notes or ""
        text = "\n".join(
            [
                f"Thank you for your order at {cafe}!",
                "",
                f"Order number: {order.order_id}",
                f"Table: {order.table_id}",
                f"Date: {when}",
                "",
                *text_rows,
                "",
                f"Total: {_money(order.get_total())}",
                *([f"Notes: {notes}"] if notes else []),
                "Paid by card.",
                "",
                "We only use your details to process this order (UK GDPR).",
            ]
        )
        e = html.escape
        html_rows = "".join(
            f"<tr><td>{e(name)}</td><td>{qty}</td><td>{_money(price)}</td><td>{_money(sub)}</td></tr>"
            for name, qty, price, sub in lines
        )
        html_body = (
            f"<h1>{e(cafe)}</h1><p>Thank you for your order!</p>"
            f"<p>Order number: <strong>{order.order_id}</strong><br>"
            f"Table: {order.table_id}<br>Date: {e(when)}</p>"
            "<table><tr><th>Item</th><th>Qty</th><th>Price</th><th>Subtotal</th></tr>"
            f"{html_rows}</table>"
            f"<p><strong>Total: {_money(order.get_total())}</strong></p>"
            + (f"<p>Notes: {e(notes)}</p>" if notes else "")
            + "<p>Paid by card.</p>"
            "<p><small>We only use your details to process this order (UK GDPR).</small></p>"
        )
        return EmailMessage(
            to=order.customer_email,
            subject=f"{cafe} receipt - order {order.order_id}",
            text=text,
            html=html_body,
        )

    def send_receipt(self, order: Order) -> bool:
        """Send the receipt for a POS-confirmed order, once. Returns True if sent now.
        Flushes; the caller commits."""
        if (
            not order.is_paid()
            or order.pos_status != POSStatus.CONFIRMED
            or order.receipt_sent_at is not None
        ):
            return False
        try:
            self.email.send(self.build_receipt(order))
        except EmailError:
            logger.warning("receipt for order %s could not be sent; will retry", order.order_id)
            return False
        order.receipt_sent_at = self.clock()
        self.db.flush()
        logger.info("receipt sent for order %s", order.order_id)
        return True

    def send_due_receipts(self, limit: int = 50) -> int:
        """Retry job: send receipts that failed earlier. Commits after each one."""
        sent = 0
        for order in self.orders.list_receipts_due(limit):
            locked = self.orders.lock_for_delivery(order.order_id)
            if locked is not None and self.send_receipt(locked):
                sent += 1
            self.db.commit()
        return sent
