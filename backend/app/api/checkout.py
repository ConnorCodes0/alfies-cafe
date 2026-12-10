"""Checkout summary route (FR14, FR15, UC-9). Needs a customer session."""

from fastapi import APIRouter

from app.api.deps import CurrentSession, DbSession
from app.schemas.checkout import CheckoutSummaryOut
from app.schemas.common import ErrorResponse
from app.services.basket_checkout import CheckoutService

router = APIRouter(
    prefix="/api/checkout",
    tags=["checkout"],
    responses={401: {"model": ErrorResponse, "description": "session_required / expired"}},
)


@router.get(
    "/summary",
    response_model=CheckoutSummaryOut,
    responses={409: {"model": ErrorResponse, "description": "basket_empty"}},
)
def get_summary(session: CurrentSession, db: DbSession) -> CheckoutSummaryOut:
    basket, problems = CheckoutService(db).get_summary(session)
    return CheckoutSummaryOut.from_model(basket, problems)
