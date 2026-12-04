"""CafeTable entity (class ``Table`` in diagrams/06; table ``cafe_table`` in diagrams/10).

Data dictionary #12-13; FR1-FR2. Named ``CafeTable`` because ``Table`` clashes with
SQLAlchemy's own ``Table``.
"""

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, identity_key


class CafeTable(Base):
    __tablename__ = "cafe_table"

    # table_id doubles as the table number shown to staff (UC-15).
    table_id: Mapped[int] = mapped_column(identity_key(), primary_key=True)
    qr_reference: Mapped[str] = mapped_column(String(100), unique=True)

    def get_table_reference(self) -> str:
        """The reference encoded in this table's QR code."""
        return self.qr_reference
