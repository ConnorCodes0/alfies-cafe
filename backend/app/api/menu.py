"""Public menu routes (FR3-FR9, UC-1, UC-3 to UC-5). No session needed to browse."""

from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import DbSession
from app.schemas.common import ErrorResponse
from app.schemas.menu import ItemDetail, ItemSummary, MenuOut, PopularOut
from app.services.menu import MAX_POPULAR_LIMIT, MenuService

router = APIRouter(prefix="/api/menu", tags=["menu"])


@router.get(
    "",
    response_model=MenuOut,
    responses={422: {"model": ErrorResponse, "description": "invalid_category"}},
)
def get_menu(
    db: DbSession,
    q: Annotated[str | None, Query(max_length=100)] = None,
    category: Annotated[str | None, Query(max_length=30)] = None,
) -> MenuOut:
    """Items grouped by category with availability (FR3, FR6). ``q`` searches name and
    description (FR7); ``category`` filters. No match: empty list and a message (FR8)."""
    view = MenuService(db).search_items(q, category)
    return MenuOut.from_view(view)


@router.get("/popular", response_model=PopularOut)
def get_popular(
    db: DbSession,
    limit: Annotated[int, Query(ge=1, le=MAX_POPULAR_LIMIT)] = 5,
) -> PopularOut:
    """FR9 (Could): available items with the best average rating."""
    items = MenuService(db).get_popular_items(limit)
    return PopularOut(items=[ItemSummary.from_model(item) for item in items])


@router.get(
    "/items/{item_id}",
    response_model=ItemDetail,
    responses={404: {"model": ErrorResponse, "description": "item_not_found"}},
)
def get_item(item_id: int, db: DbSession) -> ItemDetail:
    """One item's name, image, description, price and average rating (FR4, FR5)."""
    return ItemDetail.from_model(MenuService(db).get_item_details(item_id))
