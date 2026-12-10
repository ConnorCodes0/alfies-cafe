"""Menu and MenuItem entities (data dictionary #1-11; FR3-FR8, FR18)."""

from decimal import Decimal

from sqlalchemy import CheckConstraint, ForeignKey, Numeric, String, Text, false, true
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, allowed_values
from app.models.enums import MenuCategory


class Menu(Base):
    __tablename__ = "menu"

    menu_id: Mapped[int] = mapped_column(primary_key=True)
    menu_name: Mapped[str] = mapped_column(String(100))

    items: Mapped[list["MenuItem"]] = relationship(back_populates="menu")


class MenuItem(Base):
    __tablename__ = "menu_item"
    __table_args__ = (
        CheckConstraint("price >= 0", name="price_non_negative"),
        CheckConstraint(
            "average_rating IS NULL OR (average_rating >= 1 AND average_rating <= 5)",
            name="average_rating_range",
        ),
        CheckConstraint(allowed_values("category", MenuCategory), name="category_allowed"),
    )

    item_id: Mapped[int] = mapped_column(primary_key=True)
    menu_id: Mapped[int] = mapped_column(ForeignKey("menu.menu_id"))
    name: Mapped[str] = mapped_column(String(100))
    description: Mapped[str] = mapped_column(Text)
    price: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    image_url: Mapped[str] = mapped_column(String(255))
    average_rating: Mapped[Decimal | None] = mapped_column(Numeric(2, 1))
    category: Mapped[str] = mapped_column(String(20))
    is_available: Mapped[bool] = mapped_column(default=True, server_default=true())
    # Deviation (gap G9): soft delete, so items already ordered keep their order history.
    is_deleted: Mapped[bool] = mapped_column(default=False, server_default=false())

    menu: Mapped["Menu"] = relationship(back_populates="items")
