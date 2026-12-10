"""Customer data retention job (NFR12, UK GDPR storage limitation, Open question 24).

Orders keep the customer's name, email, optional phone and notes only as long as the
café needs them (receipts, queries, refunds). After ``CUSTOMER_DATA_RETENTION_DAYS``
(default 365, an assumption for the café to confirm) those fields are overwritten;
order totals, items and payment/POS status are kept for the accounts.

Run once from ``backend/`` with ``python -m app.jobs.retention``. The FastAPI app runs
it every ``RETENTION_JOB_HOURS`` (``app/jobs/scheduler.py``). Logs counts only.
"""

import logging
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.data.repositories import OrderRepository
from app.models.base import utc_now

logger = logging.getLogger(__name__)


def anonymise_expired_customer_data(
    db: Session, *, now: datetime | None = None, settings: Settings | None = None
) -> int:
    """Anonymise customer details on orders older than the retention period. Commits."""
    settings = settings or get_settings()
    cutoff = (now or utc_now()) - timedelta(days=settings.customer_data_retention_days)
    changed = OrderRepository(db).anonymise_customer_details_before(cutoff)
    db.commit()
    return changed


def run_scheduled(settings: Settings | None = None) -> int | None:
    """One scheduled pass with its own database session. Never raises."""
    from app.data.database import SessionLocal

    settings = settings or get_settings()
    try:
        with SessionLocal() as db:
            changed = anonymise_expired_customer_data(db, settings=settings)
    except Exception:
        logger.exception("retention job failed")
        return None
    if changed:
        logger.info("retention job: anonymised customer details on %s orders", changed)
    return changed


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    print(f"Orders anonymised: {run_scheduled()}")


if __name__ == "__main__":
    main()
