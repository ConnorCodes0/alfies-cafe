"""Build the external-system adapters from settings (shared by the API and the jobs)."""

from functools import lru_cache

from app.core.config import Settings
from app.integrations.email import ConsoleEmailService, EmailService, SMTPEmailService
from app.integrations.pos import POSClient, StubPOSClient


@lru_cache
def _stub_pos(mode: str) -> StubPOSClient:
    # One in-memory stub per process, so its idempotency memory lasts between requests.
    return StubPOSClient(mode)


def build_pos_client(settings: Settings) -> POSClient:
    provider = settings.pos_provider.lower()
    if provider in ("stub", "none"):
        return _stub_pos(settings.pos_stub_mode.lower())
    raise ValueError(f"Unknown POS_PROVIDER {settings.pos_provider!r} (only 'stub' exists yet)")


def build_email_service(settings: Settings) -> EmailService:
    provider = settings.email_provider.lower()
    if provider == "console":
        return ConsoleEmailService()
    if provider == "smtp":
        return SMTPEmailService(
            host=settings.smtp_host,
            port=settings.smtp_port,
            sender=settings.email_from,
            user=settings.smtp_user,
            password=settings.smtp_password.get_secret_value() if settings.smtp_password else "",
            use_tls=settings.smtp_use_tls,
            timeout=settings.smtp_timeout_seconds,
        )
    raise ValueError(f"Unknown EMAIL_PROVIDER {settings.email_provider!r}")
