"""Manager entity (data dictionary #37-40; FR18-FR19, NFR7)."""

from collections.abc import Collection, Mapping

from sqlalchemy import CheckConstraint, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, allowed_values, identity_key
from app.models.enums import ManagerRole


class Manager(Base):
    __tablename__ = "manager"
    __table_args__ = (CheckConstraint(allowed_values("role", ManagerRole), name="role_allowed"),)

    manager_id: Mapped[int] = mapped_column(identity_key(), primary_key=True)
    username: Mapped[str] = mapped_column(String(100), unique=True)
    # Only an Argon2 hash is ever stored - never the plaintext password (NFR7).
    credential_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(
        String(50), default=ManagerRole.MANAGER.value, server_default=ManagerRole.MANAGER.value
    )

    def is_authorised(self, action: str, policy: Mapping[str, Collection[str]]) -> bool:
        """``Manager.isAuthorised(action)`` (diagrams/06, 09): is this manager's role allowed
        to perform ``action`` under the given policy? Unknown actions are never allowed."""
        return self.role in policy.get(str(action), ())

    def __repr__(self) -> str:
        # Keep the hash out of logs and tracebacks.
        return f"Manager(manager_id={self.manager_id!r}, username={self.username!r})"
