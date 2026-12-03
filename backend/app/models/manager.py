"""Manager entity (data dictionary #37-40; FR18-FR19, NFR7)."""

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class Manager(Base):
    __tablename__ = "manager"

    manager_id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(100), unique=True)
    # Only an Argon2 hash is ever stored - never the plaintext password (Step 7).
    credential_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(50), default="manager")
