"""Reconciliation and retry job (FR20, NFR9, diagrams/08 and 11).

One pass does three things, each committing as it goes so nothing is lost on a crash:

1. ``PaymentService.reconcile_unresolved``: re-check ``unresolved`` payments with the
   provider (never charge again); orders found to be paid are sent to the POS.
2. ``POSDeliveryService.retry_undelivered``: retry paid orders the POS hasn't confirmed
   (backoff, max attempts, idempotent on ``order_id``).
3. ``ReceiptService.send_due_receipts``: receipts that failed to send earlier.

``build_report`` lists what still needs a human: unresolved payments and paid orders not
confirmed by the POS. Order/payment ids only - no customer details (NFR12).

Run once from ``backend/`` with ``python -m app.jobs.reconcile`` (prints the report).
The FastAPI app runs it every ``POS_RETRY_SECONDS`` (``app/jobs/scheduler.py``).
"""

import logging
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.data.repositories import OrderRepository, PaymentRepository
from app.integrations.email import EmailService
from app.integrations.factory import build_email_service, build_pos_client
from app.integrations.payment import PaymentGateway, StripePaymentGateway
from app.integrations.pos import DeferredPOSService, POSClient, POSService
from app.models.base import utc_now
from app.services.notifications import ReceiptService
from app.services.orders import PaymentService
from app.services.pos_delivery import POSDeliveryService

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class JobResult:
    payments_resolved: int
    pos_confirmed: int
    receipts_sent: int


@dataclass(frozen=True)
class UnresolvedPaymentRow:
    payment_id: int
    order_id: int
    amount: Decimal
    provider_reference: str | None
    created_at: datetime | None


@dataclass(frozen=True)
class UndeliveredOrderRow:
    order_id: int
    table_number: int
    pos_status: str
    pos_attempts: int
    pos_last_attempt_at: datetime | None
    total: Decimal
    created_at: datetime | None
    needs_staff: bool


@dataclass(frozen=True)
class ReconciliationReport:
    generated_at: datetime
    unresolved_payments: list[UnresolvedPaymentRow]
    undelivered_orders: list[UndeliveredOrderRow]


def build_report(db: Session, settings: Settings | None = None) -> ReconciliationReport:
    settings = settings or get_settings()
    payments = [
        UnresolvedPaymentRow(
            payment_id=p.payment_id,
            order_id=p.order_id,
            amount=p.amount,
            provider_reference=p.provider_reference,
            created_at=p.created_at,
        )
        for p in PaymentRepository(db).list_unresolved()
    ]
    orders = [
        UndeliveredOrderRow(
            order_id=o.order_id,
            table_number=o.table_id,
            pos_status=o.pos_status,
            pos_attempts=o.pos_attempts,
            pos_last_attempt_at=o.pos_last_attempt_at,
            total=o.total,
            created_at=o.created_at,
            needs_staff=o.pos_status == "failed" or o.pos_attempts >= settings.pos_max_attempts,
        )
        for o in OrderRepository(db).list_undelivered()
    ]
    return ReconciliationReport(
        generated_at=utc_now(), unresolved_payments=payments, undelivered_orders=orders
    )


def run_once(
    db: Session,
    *,
    gateway: PaymentGateway,
    pos_client: POSClient,
    email: EmailService,
    settings: Settings | None = None,
) -> JobResult:
    settings = settings or get_settings()
    receipts = ReceiptService(db, email, settings)
    delivery = POSDeliveryService(db, pos_client, receipts, settings)
    pos: POSService = DeferredPOSService() if settings.pos_provider == "none" else delivery

    resolved = 0
    if PaymentRepository(db).list_unresolved():
        try:
            resolved = PaymentService(db, gateway, pos, settings).reconcile_unresolved()
        except Exception:
            db.rollback()
            logger.exception("payment reconciliation failed; will try again next run")
    confirmed = 0 if settings.pos_provider == "none" else delivery.retry_undelivered()
    sent = receipts.send_due_receipts()
    return JobResult(payments_resolved=resolved, pos_confirmed=confirmed, receipts_sent=sent)


def run_scheduled(settings: Settings | None = None) -> JobResult | None:
    """One scheduled pass with its own database session. Never raises."""
    from app.data.database import SessionLocal

    settings = settings or get_settings()
    try:
        with SessionLocal() as db:
            result = run_once(
                db,
                gateway=StripePaymentGateway(
                    settings.stripe_secret_key, settings.stripe_webhook_secret
                ),
                pos_client=build_pos_client(settings),
                email=build_email_service(settings),
                settings=settings,
            )
    except Exception:
        logger.exception("reconciliation job failed")
        return None
    if result.payments_resolved or result.pos_confirmed or result.receipts_sent:
        logger.info("reconciliation job: %s", result)
    return result


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    result = run_scheduled()
    from app.data.database import SessionLocal

    with SessionLocal() as db:
        report = build_report(db)
    print(f"Job result: {result}")
    print(f"Unresolved payments: {len(report.unresolved_payments)}")
    for p in report.unresolved_payments:
        print(f"  payment {p.payment_id} (order {p.order_id}) amount {p.amount}")
    print(f"Paid orders not confirmed by the POS: {len(report.undelivered_orders)}")
    for o in report.undelivered_orders:
        flag = " NEEDS STAFF" if o.needs_staff else ""
        print(
            f"  order {o.order_id} table {o.table_number} pos_status={o.pos_status} "
            f"attempts={o.pos_attempts}{flag}"
        )


if __name__ == "__main__":
    main()
