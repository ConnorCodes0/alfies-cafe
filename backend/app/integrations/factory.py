"""Build the external-system adapters from settings (shared by the API and the jobs)."""

from functools import lru_cache
from pathlib import Path

from app.core.config import Settings
from app.integrations.email import ConsoleEmailService, EmailService, SMTPEmailService
from app.integrations.pos import POSClient, StubPOSClient
from app.integrations.storage import ImageStorage, LocalImageStorage

BACKEND_DIR = Path(__file__).resolve().parents[2]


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


def upload_root(settings: Settings) -> Path:
    """``UPLOAD_DIR`` as an absolute path; a relative value is relative to backend/, so
    it doesn't depend on the folder uvicorn was started from."""
    path = Path(settings.upload_dir)
    return path if path.is_absolute() else BACKEND_DIR / path


def build_image_storage(settings: Settings) -> ImageStorage:
    return LocalImageStorage(upload_root(settings), settings.media_url_prefix)
