"""Menu API schemas (FR3-FR9)."""

from pydantic import BaseModel

from app.models import MenuItem
from app.schemas.common import Money, Rating
from app.services.menu import CategoryGroup, MenuView


class ItemSummary(BaseModel):
    item_id: int
    name: str
    price: Money
    image_url: str
    category: str
    average_rating: Rating
    is_available: bool

    @classmethod
    def from_model(cls, item: MenuItem) -> "ItemSummary":
        return cls(
            item_id=item.item_id,
            name=item.name,
            price=item.price,
            image_url=item.image_url,
            category=item.category,
            average_rating=item.average_rating,
            is_available=item.is_available,
        )


class ItemDetail(ItemSummary):
    description: str

    @classmethod
    def from_model(cls, item: MenuItem) -> "ItemDetail":
        return cls(
            item_id=item.item_id,
            name=item.name,
            description=item.description,
            price=item.price,
            image_url=item.image_url,
            category=item.category,
            average_rating=item.average_rating,
            is_available=item.is_available,
        )


class CategoryOut(BaseModel):
    code: str
    label: str
    items: list[ItemSummary]

    @classmethod
    def from_group(cls, group: CategoryGroup) -> "CategoryOut":
        return cls(
            code=group.category.value,
            label=group.label,
            items=[ItemSummary.from_model(item) for item in group.items],
        )


class MenuOut(BaseModel):
    menu_name: str
    categories: list[CategoryOut]
    result_count: int
    # Friendly text when nothing matches (FR8); null otherwise.
    message: str | None

    @classmethod
    def from_view(cls, view: MenuView) -> "MenuOut":
        return cls(
            menu_name=view.menu_name,
            categories=[CategoryOut.from_group(group) for group in view.categories],
            result_count=view.result_count,
            message=view.message,
        )


class PopularOut(BaseModel):
    items: list[ItemSummary]
