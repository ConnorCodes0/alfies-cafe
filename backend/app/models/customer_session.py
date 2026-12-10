"""CustomerSession entity (data dictionary #14-16; FR1-FR2, client answer Q14)."""

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, utc_now

if TYPE_CHECKING:
    from app.models.basket import Basket
    from app.models.table import CafeTable


class CustomerSession(Base):
    __tablename__ = "customer_session"

    # Random, unguessable token generated on the server (secrets.token_urlsafe(32)).
    session_id: Mapped[str] = mapped_column(String(100), primary_key=True)
    table_id: Mapped[int] = mapped_column(ForeignKey("cafe_table.table_id", ondelete="RESTRICT"))
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, server_default=func.now()
    )

    table: Mapped["CafeTable"] = relationship()
    basket: Mapped["Basket | None"] = relationship(
        back_populates="session", uselist=False, passive_deletes=True
    )

    def get_table(self) -> "CafeTable":
        return self.table

    def get_basket(self) -> "Basket | None":
        return self.basket
