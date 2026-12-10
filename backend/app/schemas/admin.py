"""Admin API schemas (FR18, FR19, NFR7, UC-11 to UC-14).

Shape checks only; the business rules (price >= 0 with two decimal places, a valid
category, non-blank required fields, image URL form) are applied by
``MenuManagementService`` so they hold for every caller.
"""

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from app.models import Manager, MenuCategory, MenuItem
from app.schemas.common import Money, Rating
from app.services.menu import CATEGORY_LABELS


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    username: str = Field(max_length=100)
    # Never echoed back or logged.
    password: str = Field(max_length=1024)


class ManagerOut(BaseModel):
    username: str
    role: str

    @classmethod
    def from_model(cls, manager: Manager) -> "ManagerOut":
        return cls(username=manager.username, role=manager.role)


class LoginResponse(BaseModel):
    manager: ManagerOut
    expires_at: datetime


class AdminMenuItemOut(BaseModel):
    item_id: int
    name: str
    description: str
    price: Money
    image_url: str
    category: str
    category_label: str
    average_rating: Rating
    is_available: bool

    @classmethod
    def from_model(cls, item: MenuItem) -> "AdminMenuItemOut":
        return cls(
            item_id=item.item_id,
            name=item.name,
            description=item.description,
            price=item.price,
            image_url=item.image_url,
            category=item.category,
            category_label=CATEGORY_LABELS[MenuCategory(item.category)],
            average_rating=item.average_rating,
            is_available=item.is_available,
        )


class CategoryOptionOut(BaseModel):
    """One option for the add/edit form's category select (Open question 20)."""

    code: str
    label: str


def category_options() -> list[CategoryOptionOut]:
    return [
        CategoryOptionOut(code=category.value, label=CATEGORY_LABELS[category])
        for category in MenuCategory
    ]


class AdminMenuItemList(BaseModel):
    items: list[AdminMenuItemOut]
    categories: list[CategoryOptionOut]


class MenuItemCreate(BaseModel):
    """UC-12. ``price`` is sent as a string such as ``"3.50"`` (a JSON number also works).
    Leave out ``image_url`` when a photo will be uploaded straight after (``POST
    .../menu-items/{id}/image``): the item gets a placeholder image until then."""

    model_config = ConfigDict(extra="forbid")

    name: str
    description: str
    price: Decimal
    image_url: str | None = None
    category: str
    is_available: bool = True


class MenuItemUpdate(BaseModel):
    """Open question 13: partial update - send only the fields that change."""

    model_config = ConfigDict(extra="forbid")

    name: str | None = None
    description: str | None = None
    price: Decimal | None = None
    image_url: str | None = None
    category: str | None = None
    is_available: bool | None = None


class DeleteRequestOut(BaseModel):
    """Step 1 of UC-13: send ``confirmation_token`` back with the DELETE to confirm."""

    item_id: int
    name: str
    confirmation_token: str
    expires_at: datetime


class DeleteConfirm(BaseModel):
    model_config = ConfigDict(extra="forbid")

    confirmation_token: str | None = None
