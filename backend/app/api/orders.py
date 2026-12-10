"""Order and payment-attempt routes (FR14-FR17, UC-9, UC-10, diagrams/08). Need a
customer session; a session can only see its own orders."""

from fastapi import APIRouter, status

from app.api.deps import CurrentSession, DbSession, OrderServiceDep
from app.schemas.checkout import (
    CheckoutStartedOut,
    CreateOrderRequest,
    OrderOut,
    RateItemRequest,
)
from app.schemas.common import ErrorResponse
from app.services.orders import CustomerDetails
from app.services.ratings import RatingService

router = APIRouter(
    prefix="/api/orders",
    tags=["orders"],
    responses={401: {"model": ErrorResponse, "description": "session_required / expired"}},
)

PAYMENT_ERRORS: dict[int | str, dict[str, object]] = {
    409: {
        "model": ErrorResponse,
        "description": "basket_empty / basket_invalid / order_already_paid / "
        "payment_in_progress / payment_unresolved",
    },
    503: {"model": ErrorResponse, "description": "payment_unavailable (nothing charged)"},
}


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=CheckoutStartedOut,
    responses={
        **PAYMENT_ERRORS,
        422: {"model": ErrorResponse, "description": "invalid_customer_details"},
    },
)
def create_order(
    body: CreateOrderRequest, session: CurrentSession, orders: OrderServiceDep
) -> CheckoutStartedOut:
    details = CustomerDetails(
        name=body.customer_name,
        email=body.customer_email,
        phone=body.customer_phone,
        notes=body.notes,
    )
    return CheckoutStartedOut.from_attempt(orders.create_order(session, details))


@router.post(
    "/{order_id}/payments",
    status_code=status.HTTP_201_CREATED,
    response_model=CheckoutStartedOut,
    responses={**PAYMENT_ERRORS, 404: {"model": ErrorResponse, "description": "order_not_found"}},
)
def retry_payment(
    order_id: int, session: CurrentSession, orders: OrderServiceDep
) -> CheckoutStartedOut:
    return CheckoutStartedOut.from_attempt(orders.retry_payment(session, order_id))


@router.get(
    "/{order_id}",
    response_model=OrderOut,
    responses={404: {"model": ErrorResponse, "description": "order_not_found"}},
)
def get_order(
    order_id: int, session: CurrentSession, orders: OrderServiceDep, db: DbSession
) -> OrderOut:
    order = orders.get_order(session, order_id)
    return OrderOut.from_model(order, RatingService(db).rated_item_ids(order))


@router.post(
    "/{order_id}/ratings",
    status_code=status.HTTP_201_CREATED,
    response_model=OrderOut,
    responses={
        404: {"model": ErrorResponse, "description": "order_not_found / item_not_in_order"},
        409: {"model": ErrorResponse, "description": "rating_not_allowed / already_rated"},
        422: {"model": ErrorResponse, "description": "invalid_rating"},
    },
)
def rate_item(
    order_id: int, body: RateItemRequest, session: CurrentSession, db: DbSession
) -> OrderOut:
    """Rate one line of the session's own paid order, 1-5 stars, once (Open question 19).
    Returns the order with ``is_rated`` updated, without re-checking the payment."""
    ratings = RatingService(db)
    rating = ratings.rate_order_item(session, order_id, body.item_id, body.rating)
    order = rating.order_item.order
    return OrderOut.from_model(order, ratings.rated_item_ids(order))
