"""Menu and MenuItem entities (data dictionary #1-11; FR3-FR8, FR18-FR19)."""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    false,
    text,
    true,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, allowed_values, identity_key
from app.models.enums import MenuCategory


class Menu(Base):
    __tablename__ = "menu"

    menu_id: Mapped[int] = mapped_column(identity_key(), primary_key=True)
    menu_name: Mapped[str] = mapped_column(String(100))

    items: Mapped[list["MenuItem"]] = relationship(back_populates="menu")

    def get_items(self) -> list["MenuItem"]:
        """Items customers can see: soft-deleted items are excluded (Open question 12)."""
        return [item for item in self.items if not item.is_deleted]


class MenuItem(Base):
    __tablename__ = "menu_item"
    __table_args__ = (
        CheckConstraint("price >= 0", name="price_non_negative"),
        CheckConstraint(
            "average_rating IS NULL OR (average_rating >= 1 AND average_rating <= 5)",
            name="average_rating_range",
        ),
        CheckConstraint(allowed_values("category", MenuCategory), name="category_allowed"),
        # A deleted item must have a deletion time, and a live one must not.
        CheckConstraint(
            "(is_deleted AND deleted_at IS NOT NULL) OR (NOT is_deleted AND deleted_at IS NULL)",
            name="deleted_at_matches_is_deleted",
        ),
        Index(
            "ix_menu_item_menu_id_category_live",
            "menu_id",
            "category",
            postgresql_where=text("NOT is_deleted"),
        ),
    )

    item_id: Mapped[int] = mapped_column(identity_key(), primary_key=True)
    menu_id: Mapped[int] = mapped_column(ForeignKey("menu.menu_id", ondelete="RESTRICT"))
    name: Mapped[str] = mapped_column(String(100))
    description: Mapped[str] = mapped_column(Text)
    price: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    image_url: Mapped[str] = mapped_column(String(255))
    # Cached average of item_rating rows, recalculated by the service layer.
    average_rating: Mapped[Decimal | None] = mapped_column(Numeric(2, 1))
    category: Mapped[str] = mapped_column(String(30))
    is_available: Mapped[bool] = mapped_column(default=True, server_default=true())
    # Open question 12: soft delete, so past orders keep their order history.
    is_deleted: Mapped[bool] = mapped_column(default=False, server_default=false())
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    menu: Mapped["Menu"] = relationship(back_populates="items")

    # diagrams/06 also lists isAvailable(); here that is the ``is_available`` column itself.

    def get_details(self) -> str:
        return f"{self.name} - £{self.price:.2f}: {self.description}"

    def get_price(self) -> Decimal:
        return self.price

    def set_availability(self, status: bool) -> None:
        self.is_available = status
