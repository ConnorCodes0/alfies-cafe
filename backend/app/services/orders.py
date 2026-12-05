"""Order and payment services (FR14-FR17, NFR8, NFR9, UC-9, UC-10, diagrams/03, 08, 11).

``OrderService.create_order`` is ``Order.createOrder(basket)`` from diagrams/06: it needs
the database, so it lives in the service layer (as ``validateReference`` did in Phase 2).
``PaymentService`` follows diagrams/08 and the state diagram ``diagrams/11``:

- ``process_payment`` opens one hosted checkout attempt = one ``payment`` row, sent to
  the provider with its own idempotency key;
- ``handle_payment_result`` applies a provider result (webhook). Status changes only move
  forward (``pending`` -> ``approved``/``declined``/``unresolved``, ``unresolved`` ->
  ``approved``/``declined``), so duplicate or late events change nothing;
- ``verify_payment`` asks the provider when the result is unknown; if it still can't
  say, the payment becomes ``unresolved`` and is **never charged again automatically**.

Once an order is paid its basket is cleared; after that is committed,
``POSService.submit_paid_order`` sends it to the POS (Phase 5, ``pos_delivery.py``).
A declined payment keeps the basket; the customer retries with a new ``payment`` row.
Locks are always taken basket first, then payment, so the webhook and the customer's
requests can't deadlock.

Customer details are never logged (NFR12); only order/payment ids and statuses are.
"""

import logging
import re
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from email_validator import EmailNotValidError, validate_email
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.data.repositories import (
    BasketRepository,
    OrderLine,
    OrderRepository,
    PaymentRepository,
)
from app.integrations.payment.base import (
    CURRENCY,
    GatewayStatus,
    PaymentGateway,
    PaymentGatewayError,
    PaymentResult,
    to_minor_units,
)
from app.integrations.pos import POSService
from app.models import CustomerSession, Order, OrderPaymentStatus, Payment, PaymentStatus
from app.services.basket_checkout import BasketService, CheckoutService
from app.services.errors import (
    BasketInvalid,
    DomainError,
    InvalidCustomerDetails,
    OrderAlreadyPaid,
    OrderNotFound,
    PaymentInProgress,
    PaymentUnavailable,
    PaymentUnresolved,
)

logger = logging.getLogger(__name__)

ZERO = Decimal("0.00")

NAME_MAX = 100
EMAIL_MAX = 254
PHONE_MAX = 30
NOTES_MAX = 500
PHONE_PATTERN = re.compile(r"^\+?[0-9 ()-]{6,30}$")

# diagrams/11: the only status changes a payment may make. Anything else is ignored.
ALLOWED_PAYMENT_CHANGES: dict[PaymentStatus, frozenset[PaymentStatus]] = {
    PaymentStatus.PENDING: frozenset(
        {PaymentStatus.APPROVED, PaymentStatus.DECLINED, PaymentStatus.UNRESOLVED}
    ),
    PaymentStatus.UNRESOLVED: frozenset({PaymentStatus.APPROVED, PaymentStatus.DECLINED}),
}

GATEWAY_TO_PAYMENT: dict[GatewayStatus, PaymentStatus | None] = {
    GatewayStatus.APPROVED: PaymentStatus.APPROVED,
    GatewayStatus.DECLINED: PaymentStatus.DECLINED,
    GatewayStatus.PENDING: None,  # nothing to record yet
}


@dataclass(frozen=True)
class CustomerDetails:
    """Checkout details (client Q1, FR16). Kept on the order only; never logged."""

    name: str
    email: str
    phone: str | None = None
    notes: str | None = None


def _blank_to_none(value: str | None) -> str | None:
    if value is None:
        return None
    value = value.strip()
    return value or None


def validate_customer_details(details: CustomerDetails) -> CustomerDetails:
    """Name and email required, phone optional (client Q1); notes optional (FR16).
    Returns cleaned values; raises ``InvalidCustomerDetails`` naming the bad fields."""
    bad: list[str] = []
    name = details.name.strip()
    if not name or len(name) > NAME_MAX:
        bad.append("customer_name")
    email = details.email.strip()
    try:
        email = validate_email(email, check_deliverability=False).normalized
        if len(email) > EMAIL_MAX:
            bad.append("customer_email")
    except EmailNotValidError:
        bad.append("customer_email")
    phone = _blank_to_none(details.phone)
    if phone is not None and (len(phone) > PHONE_MAX or not PHONE_PATTERN.match(phone)):
        bad.append("customer_phone")
    notes = _blank_to_none(details.notes)
    if notes is not None and len(notes) > NOTES_MAX:
        bad.append("notes")
    if bad:
        raise InvalidCustomerDetails(bad)
    return CustomerDetails(name=name, email=email, phone=phone, notes=notes)


@dataclass(frozen=True)
class CheckoutAttempt:
    """A payment attempt the customer can now complete on the provider's page."""

    order: Order
    payment: Payment
    checkout_url: str


class PaymentService:
    """``PaymentService`` from diagrams/06 and 08. The provider sits behind
    ``PaymentGateway`` and the POS behind ``POSService``, so both can be faked."""

    def __init__(
        self,
        db: Session,
        gateway: PaymentGateway,
        pos: POSService,
        settings: Settings | None = None,
    ) -> None:
        self.db = db
        self.gateway = gateway
        self.pos = pos
        self.settings = settings or get_settings()
        self.payments = PaymentRepository(db)
        self.baskets = BasketRepository(db)
        self.basket_service = BasketService(db)
        # Orders marked paid in the current transaction, sent to the POS after commit.
        self._awaiting_pos: list[Order] = []

    # --- diagrams/08 "processPayment(order)" -------------------------------------------------

    def process_payment(self, order: Order) -> CheckoutAttempt:
        """Add a ``pending`` payment row and open a hosted checkout page for the order's
        total. Does not commit. Raises ``PaymentGatewayError`` if the provider can't be
        reached (nothing can have been charged: the customer never got the page)."""
        payment = self.payments.add(
            order, amount=order.get_total(), idempotency_key=uuid.uuid4().hex
        )
        base_url = self.settings.public_app_url.rstrip("/")
        started = self.gateway.create_checkout(
            amount_minor=to_minor_units(order.get_total()),
            order_id=order.order_id,
            payment_id=payment.payment_id,
            idempotency_key=payment.idempotency_key,
            # {CHECKOUT_SESSION_ID} is filled in by Stripe.
            success_url=f"{base_url}/order/{order.order_id}?session_id={{CHECKOUT_SESSION_ID}}",
            cancel_url=f"{base_url}/basket?order={order.order_id}",
            expires_at=datetime.now(UTC)
            + timedelta(minutes=self.settings.checkout_session_minutes),
        )
        self.payments.set_provider_reference(payment, started.reference)
        order.update_payment_status(OrderPaymentStatus.PENDING)
        self.db.flush()
        logger.info("payment %s started for order %s", payment.payment_id, order.order_id)
        return CheckoutAttempt(order=order, payment=payment, checkout_url=started.checkout_url)

    # --- diagrams/08 "Transaction result" (webhook) ----------------------------------------

    def handle_payment_result(self, result: PaymentResult) -> Payment | None:
        """Apply a verified provider result. Idempotent: the payment row is locked and its
        status only moves forward, so a repeated or out-of-order event changes nothing.
        Unknown references are ignored (they aren't ours). Commits."""
        payment = self.payments.get_by_provider_reference(result.reference)
        if payment is None:
            logger.info("payment result for an unknown reference ignored")
            return None
        self.basket_service.lock_basket(payment.order.session_id)
        payment = self.payments.lock(payment)
        self._apply_result(payment, result)
        self.db.commit()
        self.deliver_paid_orders()
        return payment

    # --- diagrams/08 "Payment status unknown" -> "Verify transaction status" ---------------

    def verify_payment(self, payment: Payment) -> PaymentStatus:
        """Ask the provider for the status of a ``pending``/``unresolved`` attempt. If it
        can't answer, the payment is ``unresolved``: it is never charged again
        automatically. The caller holds the basket lock and commits."""
        current = PaymentStatus(payment.status)
        if current not in ALLOWED_PAYMENT_CHANGES or payment.provider_reference is None:
            return current
        try:
            result = self.gateway.retrieve(payment.provider_reference)
        except PaymentGatewayError:
            logger.warning("payment %s: provider status check failed", payment.payment_id)
            self._apply(payment, PaymentStatus.UNRESOLVED)
        else:
            self._apply_result(payment, result)
        return PaymentStatus(payment.status)

    def settle_open_attempt(self, payment: Payment) -> PaymentStatus:
        """Close a ``pending`` attempt at the provider before another one is opened, so
        only one can ever be paid. If the provider says it was already paid, it is
        recorded as paid. The caller holds the basket lock and commits."""
        if payment.provider_reference is None:
            self._apply(payment, PaymentStatus.DECLINED)
            return PaymentStatus(payment.status)
        try:
            result = self.gateway.expire(payment.provider_reference)
        except PaymentGatewayError:
            return self.verify_payment(payment)
        self._apply_result(payment, result)
        return PaymentStatus(payment.status)

    def reconcile_unresolved(self) -> int:
        """Re-check every ``unresolved`` payment with the provider (diagrams/11
        reconciliation). Returns how many were resolved. Commits after each one."""
        resolved = 0
        for payment in self.payments.list_unresolved():
            self.basket_service.lock_basket(payment.order.session_id)
            payment = self.payments.lock(payment)
            if self.verify_payment(payment) != PaymentStatus.UNRESOLVED:
                resolved += 1
            self.db.commit()
            self.deliver_paid_orders()
        return resolved

    # --- status changes ------------------------------------------------------------------

    def _apply_result(self, payment: Payment, result: PaymentResult) -> None:
        status = GATEWAY_TO_PAYMENT[result.status]
        if result.amount_minor is not None and (
            result.amount_minor != to_minor_units(payment.amount)
            or (result.currency or "").lower() != CURRENCY
        ):
            logger.warning("payment %s: provider amount/currency mismatch", payment.payment_id)
            status = PaymentStatus.UNRESOLVED
        if status is not None:
            self._apply(payment, status)

    def _apply(self, payment: Payment, new: PaymentStatus) -> bool:
        """``handlePaymentResult`` (diagrams/06): change the payment and summarise it on
        the order. Returns False if the change isn't allowed (already final)."""
        current = PaymentStatus(payment.status)
        if new not in ALLOWED_PAYMENT_CHANGES.get(current, frozenset()):
            return False
        payment.status = new.value
        order = payment.order
        logger.info(
            "payment %s for order %s: %s -> %s",
            payment.payment_id,
            order.order_id,
            current.value,
            new.value,
        )
        if order.is_paid():
            if new == PaymentStatus.APPROVED:
                # Can't happen with one open attempt at a time; flag it for a refund.
                logger.error("order %s paid twice (payment %s)", order.order_id, payment.payment_id)
        elif new == PaymentStatus.APPROVED:
            self._mark_paid(order)
        elif new == PaymentStatus.UNRESOLVED:
            order.update_payment_status(OrderPaymentStatus.UNRESOLVED)
        elif not any(
            other.status == PaymentStatus.UNRESOLVED
            for other in order.payments
            if other is not payment
        ):
            order.update_payment_status(OrderPaymentStatus.DECLINED)
        self.db.flush()
        return True

    def _mark_paid(self, order: Order) -> None:
        """diagrams/08 "Record paid status": the order is paid and the basket is cleared.
        The order is queued for the POS (FR20 only sends paid orders); the caller sends
        it with ``deliver_paid_orders`` **after** committing, so a slow or failing POS
        can't hold locks or roll back a paid order (NFR9)."""
        order.update_payment_status(OrderPaymentStatus.PAID)
        basket = self.baskets.get_for_session(order.session_id)
        if basket is not None:
            self.baskets.clear(basket)
        self.db.flush()
        self._awaiting_pos.append(order)

    def deliver_paid_orders(self) -> None:
        """Hand orders paid in the last committed transaction to the POS. Never raises:
        whatever happens, the paid order is kept and the retry job picks it up."""
        while self._awaiting_pos:
            order = self._awaiting_pos.pop(0)
            try:
                self.pos.submit_paid_order(order)
            except Exception:
                self.db.rollback()
                logger.exception(
                    "order %s: POS hand-over failed; the retry job will send it", order.order_id
                )


class OrderService:
    """Checkout -> order -> payment for one customer session (UC-9, UC-10)."""

    def __init__(
        self,
        db: Session,
        gateway: PaymentGateway,
        pos: POSService,
        settings: Settings | None = None,
    ) -> None:
        self.db = db
        self.orders = OrderRepository(db)
        self.payments = PaymentRepository(db)
        self.checkout = CheckoutService(db)
        self.payment_service = PaymentService(db, gateway, pos, settings)

    def create_order(self, session: CustomerSession, details: CustomerDetails) -> CheckoutAttempt:
        """``Order.createOrder(basket)`` + ``processPayment(order)`` (diagrams/08).

        1. Validate the details (client Q1, FR16).
        2. Lock the basket; refuse if an earlier attempt is unresolved or still settling,
           and close any open attempt so only one can be paid.
        3. Final check (diagrams/03): not empty (FR14), every item still available.
        4. Create the order, snapshotting each item's name and current price into
           ``order_item``, and open the hosted checkout page.
        """
        details = validate_customer_details(details)
        self.checkout.basket_service.lock_basket(session.session_id)
        self._close_open_attempts(session)
        try:
            basket = self.checkout.lock_and_check(session.session_id)
        except DomainError:
            self.db.commit()  # keep any attempt closed above, and the recalculated basket
            raise

        # The price snapshot: later menu changes never alter this order.
        lines = [
            OrderLine(
                item=line.menu_item, quantity=line.quantity, unit_price=line.menu_item.get_price()
            )
            for line in basket.get_items()
        ]
        total = sum((line.unit_price * line.quantity for line in lines), ZERO)

        savepoint = self.db.begin_nested()
        try:
            order = self.orders.add(
                session,
                customer_name=details.name,
                customer_email=details.email,
                customer_phone=details.phone,
                notes=details.notes,
                total=total,
                lines=lines,
            )
            attempt = self.payment_service.process_payment(order)
        except PaymentGatewayError:
            savepoint.rollback()
            self.db.commit()
            logger.warning("checkout for a session failed: payment provider unavailable")
            raise PaymentUnavailable() from None
        savepoint.commit()
        self.db.commit()
        return attempt

    def retry_payment(self, session: CustomerSession, order_id: int) -> CheckoutAttempt:
        """After a decline, pay the same order again with a **new** payment row (the
        declined one is kept). The order's items are checked again first."""
        self.checkout.basket_service.lock_basket(session.session_id)
        order = self._get_own_order(session, order_id)
        if order.is_paid():
            raise OrderAlreadyPaid()
        self._close_open_attempts(session)

        problems: list[dict[str, object]] = [
            {"item_id": line.item_id, "name": line.item_name, "reason": "unavailable"}
            for line in order.items
            if line.menu_item.is_deleted or not line.menu_item.is_available
        ]
        if problems:
            self.db.commit()
            raise BasketInvalid(problems)

        savepoint = self.db.begin_nested()
        try:
            attempt = self.payment_service.process_payment(order)
        except PaymentGatewayError:
            savepoint.rollback()
            self.db.commit()
            logger.warning("retry for order %s failed: payment provider unavailable", order_id)
            raise PaymentUnavailable() from None
        savepoint.commit()
        self.db.commit()
        return attempt

    def get_order(self, session: CustomerSession, order_id: int) -> Order:
        """The order's current status for the confirmation screen (client Q9). If the
        payment result isn't known yet, check with the provider (diagrams/08)."""
        self.checkout.basket_service.lock_basket(session.session_id)
        order = self._get_own_order(session, order_id)
        if not order.is_paid():
            latest = self.payments.latest_for_order(order)
            if latest is not None:
                latest = self.payments.lock(latest)
                self.payment_service.verify_payment(latest)
        self.db.commit()
        self.payment_service.deliver_paid_orders()
        return order

    def _get_own_order(self, session: CustomerSession, order_id: int) -> Order:
        order = self.orders.get(order_id)
        if order is None or order.session_id != session.session_id:
            raise OrderNotFound()
        return order

    def _close_open_attempts(self, session: CustomerSession) -> None:
        """At most one payable attempt per customer session (no double charge).

        Refuses while any order is ``unresolved`` (never charge again automatically).
        Otherwise each ``pending`` attempt is closed at the provider first; if it turns
        out to be paid, or still settling, or unknown, no new attempt is started.
        The basket lock must already be held."""
        if any(
            order.payment_status == OrderPaymentStatus.UNRESOLVED
            for order in self.orders.list_for_session(session.session_id)
        ):
            raise PaymentUnresolved()
        for payment in self.payments.list_pending_for_session(session.session_id):
            payment = self.payments.lock(payment)
            outcome = self.payment_service.settle_open_attempt(payment)
            if outcome == PaymentStatus.DECLINED:
                continue
            self.db.commit()
            self.payment_service.deliver_paid_orders()
            if outcome == PaymentStatus.APPROVED:
                raise OrderAlreadyPaid(order_id=payment.order_id)
            if outcome == PaymentStatus.UNRESOLVED:
                raise PaymentUnresolved()
            raise PaymentInProgress()
