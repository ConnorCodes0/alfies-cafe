"""QR code and table identification service (FR1, FR2, UC-1, UC-2, diagrams/03, 07).

Follows diagrams/07: ``CustomerSession.startSession(reference)`` asks
``Table.validateReference(reference)`` and only creates a session for a valid table.
"""

from collections.abc import Callable
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.data.repositories import SessionRepository, TableRepository
from app.models import CafeTable, CustomerSession
from app.models.base import utc_now
from app.services.errors import InvalidTableReference, SessionExpired, SessionNotFound


class TableService:
    def __init__(self, db: Session) -> None:
        self.tables = TableRepository(db)

    def validate_reference(self, reference: str) -> CafeTable | None:
        """``Table.validateReference`` (diagrams/06, 07): the table for a QR reference,
        or ``None`` if the reference is blank or unknown."""
        reference = reference.strip()
        if not reference:
            return None
        return self.tables.get_by_qr_reference(reference)


class CustomerSessionService:
    """Starts and looks up customer sessions.

    Sessions expire a fixed ``SESSION_EXPIRY_MINUTES`` after ``started_at``. The basket is
    stored in Postgres against the session, so a reload or lost connection loses nothing
    while the session is valid (client Q14, NFR9).
    """

    def __init__(
        self,
        db: Session,
        *,
        expiry_minutes: int | None = None,
        clock: Callable[[], datetime] = utc_now,
    ) -> None:
        self.db = db
        self.sessions = SessionRepository(db)
        self.table_service = TableService(db)
        self.expiry = timedelta(
            minutes=expiry_minutes
            if expiry_minutes is not None
            else get_settings().session_expiry_minutes
        )
        self.clock = clock

    def start_session(
        self, reference: str, existing_session_id: str | None = None
    ) -> CustomerSession:
        """``CustomerSession.startSession`` (FR1, FR2).

        Raises ``InvalidTableReference`` (and creates nothing) for an unknown reference.
        If ``existing_session_id`` is a valid session for the same table, that session is
        returned so the customer keeps their basket; otherwise a new session (with an
        empty basket) is created.
        """
        table = self.table_service.validate_reference(reference)
        if table is None:
            raise InvalidTableReference()

        if existing_session_id:
            existing = self.sessions.get(existing_session_id)
            if (
                existing is not None
                and not self.is_expired(existing)
                and existing.table_id == table.table_id
            ):
                return existing

        session = self.sessions.create(table)
        self.db.commit()
        return session

    def get_session(self, session_id: str) -> CustomerSession:
        """The session for a cookie value. Raises ``SessionNotFound`` / ``SessionExpired``."""
        session = self.sessions.get(session_id)
        if session is None:
            raise SessionNotFound()
        if self.is_expired(session):
            raise SessionExpired()
        return session

    def expires_at(self, session: CustomerSession) -> datetime:
        return session.started_at + self.expiry

    def is_expired(self, session: CustomerSession) -> bool:
        return self.clock() >= self.expires_at(session)

    def seconds_remaining(self, session: CustomerSession) -> int:
        return max(0, int((self.expires_at(session) - self.clock()).total_seconds()))
