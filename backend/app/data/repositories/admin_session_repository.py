"""Data access for admin sessions (NFR7). Stores token hashes only - never raw tokens."""

from datetime import datetime

from sqlalchemy import delete

from app.data.repositories.base import Repository
from app.models import AdminSession, Manager


class AdminSessionRepository(Repository):
    def add(self, manager: Manager, token_hash: str, *, expires_at: datetime) -> AdminSession:
        session = AdminSession(
            token_hash=token_hash, manager_id=manager.manager_id, expires_at=expires_at
        )
        self.db.add(session)
        self.db.flush()
        return session

    def get(self, token_hash: str) -> AdminSession | None:
        return self.db.get(AdminSession, token_hash)

    def delete(self, session: AdminSession) -> None:
        self.db.delete(session)
        self.db.flush()

    def delete_expired(self, now: datetime) -> int:
        """Housekeeping: remove sessions past their absolute expiry."""
        result = self.db.execute(delete(AdminSession).where(AdminSession.expires_at <= now))
        self.db.flush()
        return int(getattr(result, "rowcount", 0) or 0)
