"""Application configuration.

Values are read from environment variables or a local `.env` file (never committed).
Defaults are safe for local development only.
"""

from functools import lru_cache

from pydantic import SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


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
    stripe_secret_key: str = ""
    stripe_publishable_key: str = ""
    stripe_webhook_secret: str = ""
    # How long a Stripe Checkout page stays payable. Stripe's minimum is 30 minutes; the
    # extra minute keeps us clear of it when clocks differ slightly.
    checkout_session_minutes: int = 31

    # Customer frontend address, used for the Stripe return URLs.
    public_app_url: str = "http://localhost:5173"

    @model_validator(mode="after")
    def _no_live_keys_outside_production(self) -> "Settings":
        """Never use live Stripe keys while developing or testing (NFR8)."""
        live = self.stripe_secret_key.startswith(("sk_live_", "rk_live_"))
        live = live or self.stripe_publishable_key.startswith("pk_live_")
        if live and self.environment != "production":
            raise ValueError("Live Stripe keys are only allowed when ENVIRONMENT=production")
        return self


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance so the .env file is read once."""
    return Settings()
