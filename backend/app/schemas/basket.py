"""Basket API schemas (FR10-FR13). All amounts are calculated by the service layer."""

from pydantic import BaseModel

from app.models import Basket
from app.schemas.common import Money
from app.services.basket_checkout import can_checkout


class AddItemRequest(BaseModel):
    item_id: int
    # The 1-99 range is a business rule checked in BasketService (422 quantity_out_of_range).
    quantity: int = 1


class UpdateQuantityRequest(BaseModel):
    quantity: int


class BasketLineOut(BaseModel):
    item_id: int
    name: str
    unit_price: Money
    quantity: int
    subtotal: Money
    is_available: bool


class BasketOut(BaseModel):
    basket_id: int
    items: list[BasketLineOut]
    total: Money
    item_count: int
    is_empty: bool
    # FR14 + diagrams/03: not empty and every line still available. Decided by the
    # service layer (``can_checkout``); the UI only reads it.
    can_checkout: bool

    @classmethod
    def from_model(cls, basket: Basket) -> "BasketOut":

        lines = basket.get_items()
        return cls(
            basket_id=basket.basket_id,
            items=[
                BasketLineOut(
                    item_id=line.item_id,
                    name=line.menu_item.name,
                    unit_price=line.unit_price,
                    quantity=line.quantity,
                    subtotal=line.calculate_subtotal(),
                    is_available=line.menu_item.is_available,
                )
                for line in lines
            ],
            total=basket.total,
            item_count=sum(line.quantity for line in lines),
            is_empty=basket.is_empty(),
            can_checkout=can_checkout(basket),
        )
