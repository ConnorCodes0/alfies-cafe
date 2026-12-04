"""Basket routes (FR6, FR10-FR13, UC-6 to UC-8). All need a customer session."""

from fastapi import APIRouter

from app.api.deps import CurrentSession, DbSession
from app.schemas.basket import AddItemRequest, BasketOut, UpdateQuantityRequest
from app.schemas.common import ErrorResponse
from app.services.basket_checkout import BasketService

router = APIRouter(
    prefix="/api/basket",
    tags=["basket"],
    responses={401: {"model": ErrorResponse, "description": "session_required / expired"}},
)


@router.get("", response_model=BasketOut)
def get_basket(session: CurrentSession, db: DbSession) -> BasketOut:
    return BasketOut.from_model(BasketService(db).get_basket(session))


@router.post(
    "/items",
    response_model=BasketOut,
    responses={
        404: {"model": ErrorResponse, "description": "item_not_found"},
        409: {"model": ErrorResponse, "description": "item_unavailable"},
        422: {"model": ErrorResponse, "description": "quantity_out_of_range"},
    },
)
def add_item(body: AddItemRequest, session: CurrentSession, db: DbSession) -> BasketOut:
    basket = BasketService(db).add_item(session, body.item_id, body.quantity)
    return BasketOut.from_model(basket)


@router.patch(
    "/items/{item_id}",
    response_model=BasketOut,
    responses={
        404: {"model": ErrorResponse, "description": "item_not_in_basket"},
        409: {"model": ErrorResponse, "description": "item_unavailable"},
        422: {"model": ErrorResponse, "description": "quantity_out_of_range"},
    },
)
def update_quantity(
    item_id: int, body: UpdateQuantityRequest, session: CurrentSession, db: DbSession
) -> BasketOut:
    basket = BasketService(db).update_quantity(session, item_id, body.quantity)
    return BasketOut.from_model(basket)


@router.delete(
    "/items/{item_id}",
    response_model=BasketOut,
    responses={404: {"model": ErrorResponse, "description": "item_not_in_basket"}},
)
def remove_item(item_id: int, session: CurrentSession, db: DbSession) -> BasketOut:
    return BasketOut.from_model(BasketService(db).remove_item(session, item_id))
