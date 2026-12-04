"""Shared API schema pieces."""

from decimal import ROUND_HALF_UP, Decimal
from typing import Annotated

from pydantic import BaseModel, PlainSerializer

TWO_PLACES = Decimal("0.01")
ONE_PLACE = Decimal("0.1")


def _money_to_str(value: Decimal) -> str:
    return str(value.quantize(TWO_PLACES, rounding=ROUND_HALF_UP))


def _rating_to_str(value: Decimal | None) -> str | None:
    return None if value is None else str(value.quantize(ONE_PLACE, rounding=ROUND_HALF_UP))


# Money is a Decimal in Python and a two-decimal string in JSON (e.g. "3.50"). Never a float.
Money = Annotated[Decimal, PlainSerializer(_money_to_str, return_type=str, when_used="always")]
Rating = Annotated[
    Decimal | None, PlainSerializer(_rating_to_str, return_type=str | None, when_used="always")
]


class ErrorDetail(BaseModel):
    code: str
    message: str


class ErrorResponse(BaseModel):
    """Every API error uses this body: ``{"detail": {"code": ..., "message": ...}}``."""

    detail: ErrorDetail
