"""Turns service-layer domain errors into HTTP responses.

Every error body has the shape ``{"detail": {"code": "<snake_case>", "message": "..."}}``.
"""

from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.services.errors import (
    DomainError,
    InvalidCategory,
    InvalidQuantity,
    InvalidTableReference,
    ItemNotFound,
    ItemNotInBasket,
    ItemUnavailable,
    SessionExpired,
    SessionNotFound,
    SessionRequired,
)

STATUS_FOR_ERROR: dict[type[DomainError], int] = {
    InvalidTableReference: status.HTTP_404_NOT_FOUND,
    SessionRequired: status.HTTP_401_UNAUTHORIZED,
    SessionNotFound: status.HTTP_401_UNAUTHORIZED,
    SessionExpired: status.HTTP_401_UNAUTHORIZED,
    InvalidCategory: status.HTTP_422_UNPROCESSABLE_CONTENT,
    ItemNotFound: status.HTTP_404_NOT_FOUND,
    ItemUnavailable: status.HTTP_409_CONFLICT,
    ItemNotInBasket: status.HTTP_404_NOT_FOUND,
    InvalidQuantity: status.HTTP_422_UNPROCESSABLE_CONTENT,
}


def error_body(code: str, message: str, **extra: Any) -> dict[str, Any]:
    return {"detail": {"code": code, "message": message, **extra}}


async def domain_error_handler(_request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, DomainError)
    status_code = next(
        (code for cls, code in STATUS_FOR_ERROR.items() if isinstance(exc, cls)),
        status.HTTP_400_BAD_REQUEST,
    )
    return JSONResponse(status_code=status_code, content=error_body(exc.code, exc.message))


async def validation_error_handler(_request: Request, exc: Exception) -> JSONResponse:
    """Request validation errors use the same body shape. Only the field location and
    message are returned, never the submitted value (it may hold personal data, NFR12)."""
    assert isinstance(exc, RequestValidationError)
    fields = [
        {"loc": list(error.get("loc", ())), "msg": error.get("msg", "")} for error in exc.errors()
    ]
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        content=jsonable_encoder(
            error_body(
                "validation_error", "Some of the details sent were not valid.", fields=fields
            )
        ),
    )


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(DomainError, domain_error_handler)
    app.add_exception_handler(RequestValidationError, validation_error_handler)
