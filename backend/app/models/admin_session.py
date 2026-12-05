"""AdminSession entity: a logged-in manager's server-side session (NFR7, UC-11).

Only a SHA-256 hash of the session token is stored; the token itself lives only in the
manager's HttpOnly ``alfies_admin`` cookie. Logout deletes the row (BUILD_PLAN Open
question 16).
"""

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, utc_now

if TYPE_CHECKING:
    from app.models.manager import Manager


class AdminSession(Base):
    __tablename__ = "admin_session"

    # hashlib.sha256(token).hexdigest() - 64 hex characters.
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    manager_id: Mapped[int] = mapped_column(
        ForeignKey("manager.manager_id", ondelete="CASCADE"), index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, server_default=func.now()
    )
    # Updated on every authenticated request; used for the idle timeout.
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, server_default=func.now()
    )
    # Absolute expiry (created_at + ADMIN_SESSION_HOURS).
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    manager: Mapped["Manager"] = relationship()

    def __repr__(self) -> str:
        # Never print the token hash.
        return f"AdminSession(manager_id={self.manager_id!r}, expires_at={self.expires_at!r})"
