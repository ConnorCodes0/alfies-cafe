"""In-process scheduler for the retry/reconciliation job (Phase 5 readiness decision:
APScheduler in the FastAPI lifespan; all state is in Postgres, so a restart loses
nothing). Disabled with ``SCHEDULER_ENABLED=false`` (tests)."""

import logging

from apscheduler.schedulers.background import BackgroundScheduler

from app.core.config import Settings
from app.jobs.reconcile import run_scheduled
from app.jobs.retention import run_scheduled as run_retention

logger = logging.getLogger(__name__)


def start_scheduler(settings: Settings) -> BackgroundScheduler | None:
    if not settings.scheduler_enabled:
        return None
    scheduler = BackgroundScheduler(timezone="UTC")
    scheduler.add_job(
        run_scheduled,
        "interval",
        seconds=settings.pos_retry_seconds,
        id="pos-retry-and-reconciliation",
        max_instances=1,
        coalesce=True,
    )
    # NFR12: anonymise customer details past the retention period (daily by default).
    scheduler.add_job(
        run_retention,
        "interval",
        hours=settings.retention_job_hours,
        id="customer-data-retention",
        max_instances=1,
        coalesce=True,
    )
    scheduler.start()
    logger.info("retry/reconciliation job every %s s", settings.pos_retry_seconds)
    return scheduler
