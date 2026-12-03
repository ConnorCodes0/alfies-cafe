"""Database engine and session setup (data access layer plumbing)."""

from collections.abc import Iterator

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings


def build_engine(database_url: str) -> Engine:
    """Create a SQLAlchemy engine for the given URL.

    SQLite does NOT enforce foreign keys unless told to on every connection,
    so a listener switches them on. PostgreSQL enforces them by default.
    """
    is_sqlite = database_url.startswith("sqlite")
    # Fail fast (5 seconds) if PostgreSQL is down, rather than hanging requests.
    connect_args = {"check_same_thread": False} if is_sqlite else {"connect_timeout": 5}
    engine = create_engine(database_url, connect_args=connect_args)

    if is_sqlite:

        @event.listens_for(engine, "connect")
        def _enable_sqlite_foreign_keys(dbapi_connection, _connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    return engine


engine = build_engine(get_settings().database_url)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    """FastAPI dependency: one database session per request, always closed."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
