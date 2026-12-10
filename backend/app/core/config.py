"""Application configuration.

Values are read from environment variables or a local `.env` file (never committed).
Defaults are safe for local development only.
"""

from functools import lru_cache

from pydantic import SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Placeholder values from this file and .env.example: never acceptable in production.
DEFAULT_SECRET_KEYS = frozenset({"change-me-in-env-file", "replace-me"})


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    environment: str = "development"

    # Data layer: SQLite for quick local work/tests, PostgreSQL for the real database.
    database_url: str = "sqlite:///./alfies_dev.db"

    # Used by pytest only (the db-test service in docker-compose.yml).
    test_database_url: str = (
        "postgresql+psycopg://alfies:alfies_test_password@localhost:5433/alfies_cafe_test"
    )

    # Security
    secret_key: str = "change-me-in-env-file"
    session_expiry_minutes: int = 180

    # Admin sessions (NFR7, Open question 16): absolute and idle limits.
    admin_session_hours: int = 8
    admin_idle_minutes: int = 30
    # Login rate limit: this many failures per username+IP within the window -> 429.
    admin_login_max_failures: int = 5
    admin_login_window_minutes: int = 15
    # Lifetime of the delete confirmation token (FR19, UC-13).
    admin_delete_confirmation_seconds: int = 300

    # Seed script (python -m app.data.seed): the manager account it creates. The password
    # is only ever stored as an Argon2 hash; the seed refuses to run without one.
    seed_manager_username: str = "manager"
    seed_manager_password: SecretStr | None = None

    # Presentation layer origin(s) allowed to call the API (React dev server by default).
    cors_origins: list[str] = ["http://localhost:5173"]

    # External payment provider (Stripe test mode, Phase 4). Hosted Checkout Sessions.
    # "stripe" (default) or "fake" (in-memory FakePaymentGateway, for the Phase 9 load test
    # only; refused when ENVIRONMENT=production).
    payment_provider: str = "stripe"
    stripe_secret_key: str = ""
    stripe_publishable_key: str = ""
    stripe_webhook_secret: str = ""
    # How long a Stripe Checkout page stays payable. Stripe's minimum is 30 minutes; the
    # extra minute keeps us clear of it when clocks differ slightly.
    checkout_session_minutes: int = 31

    # Customer frontend address, used for the Stripe return URLs.
    public_app_url: str = "http://localhost:5173"

    # Café POS (Phase 5, FR20, Open question 5). The vendor/API is unknown, so only the
    # in-memory stub exists: "stub" (default) or "none" (nothing sent, orders wait).
    pos_provider: str = "stub"
    # Stub behaviour for local testing: "succeed", "fail" (outage), "timeout" or "reject".
    pos_stub_mode: str = "succeed"
    # How long to wait for the POS to acknowledge an order (real adapters' request timeout).
    pos_timeout_seconds: float = 5.0
    # After this many attempts the order is marked "failed" and left for staff.
    pos_max_attempts: int = 10
    # Exponential backoff between automatic retries: base * 2^(attempts-1), capped.
    pos_backoff_base_seconds: int = 30
    pos_backoff_max_seconds: int = 1800
    # An order stuck at "sent" this long (e.g. a crash mid-request) is retried; the
    # order_id idempotency key stops a duplicate POS order.
    pos_stale_sent_seconds: int = 120

    # Background retry / reconciliation job (APScheduler in the FastAPI lifespan).
    scheduler_enabled: bool = True
    pos_retry_seconds: int = 60

    # Receipt email (client Q9, Open question 6): "console" (log only, default) or "smtp"
    # (e.g. Mailpit from docker-compose in development: localhost:1025).
    email_provider: str = "console"
    smtp_host: str = "localhost"
    smtp_port: int = 1025
    smtp_user: str = ""
    smtp_password: SecretStr | None = None
    smtp_use_tls: bool = False
    smtp_timeout_seconds: float = 10.0
    email_from: str = "Alfie's Café <orders@alfies-cafe.local>"
    cafe_name: str = "Alfie's Café"

    # Menu item image upload (FR18, UC-12/13). Files are re-encoded by Pillow and stored
    # under UPLOAD_DIR (relative to backend/) with random names; MEDIA_URL_PREFIX is where
    # the API serves them and the start of every stored upload's image_url.
    upload_dir: str = "uploads"
    max_upload_mb: int = 5
    media_url_prefix: str = "/media"
    image_max_width: int = 1200

    # Security headers (Phase 9). HSTS is only sent when the app is served over HTTPS
    # (production, Phase 10); sending it from http://localhost would be ignored anyway.
    hsts_enabled: bool = False
    hsts_max_age_seconds: int = 31_536_000

    # UK GDPR storage limitation (NFR12, Open question 24): customer name, email, phone
    # and notes on orders older than this are anonymised by the daily retention job.
    # 12 months is an assumption for the café to confirm.
    customer_data_retention_days: int = 365
    retention_job_hours: int = 24

    @model_validator(mode="after")
    def _no_live_keys_outside_production(self) -> "Settings":
        """Never use live Stripe keys while developing or testing (NFR8)."""
        live = self.stripe_secret_key.startswith(("sk_live_", "rk_live_"))
        live = live or self.stripe_publishable_key.startswith("pk_live_")
        if live and self.environment != "production":
            raise ValueError("Live Stripe keys are only allowed when ENVIRONMENT=production")
        if self.payment_provider not in ("stripe", "fake"):
            raise ValueError("PAYMENT_PROVIDER must be 'stripe' or 'fake'")
        if self.payment_provider == "fake" and self.environment == "production":
            raise ValueError("PAYMENT_PROVIDER=fake is not allowed when ENVIRONMENT=production")
        weak_secret = self.secret_key in DEFAULT_SECRET_KEYS or len(self.secret_key) < 32
        if weak_secret and self.environment == "production":
            raise ValueError("Set a random SECRET_KEY of at least 32 characters in production")
        if self.customer_data_retention_days < 1:
            raise ValueError("CUSTOMER_DATA_RETENTION_DAYS must be at least 1")
        if self.max_upload_mb < 1 or self.image_max_width < 1:
            raise ValueError("MAX_UPLOAD_MB and IMAGE_MAX_WIDTH must be at least 1")
        prefix = self.media_url_prefix
        if not prefix.startswith("/") or prefix.endswith("/") or prefix.startswith("/api"):
            raise ValueError("MEDIA_URL_PREFIX must look like /media (no trailing /, not /api)")
        return self


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance so the .env file is read once."""
    return Settings()
