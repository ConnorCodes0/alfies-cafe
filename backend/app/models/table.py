"""CafeTable entity (data dictionary #12-13; FR1-FR2)."""

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class CafeTable(Base):
    __tablename__ = "cafe_table"

    # table_id doubles as the table number shown to staff (UC15).
    table_id: Mapped[int] = mapped_column(primary_key=True)
    qr_reference: Mapped[str] = mapped_column(String(100), unique=True)
