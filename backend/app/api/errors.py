"""Turns service-layer domain errors into HTTP responses.

Every error body has the shape ``{"detail": {"code": "<snake_case>", "message": "..."}}``.
"""

from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.services.errors import (
    AlreadyRated,
    AuthRequired,
    BasketEmpty,
    BasketInvalid,
    ConfirmationInvalid,
    ConfirmationRequired,
    DomainError,
    Forbidden,
    ImageTooLarge,
    InvalidCategory,
    InvalidCredentials,
    InvalidCustomerDetails,
    InvalidImage,
    InvalidMenuItem,
    InvalidPrice,
    InvalidQuantity,
    InvalidRating,
    InvalidTableReference,
    InvalidWebhookSignature,
    ItemNotFound,
    ItemNotInBasket,
    ItemNotInOrder,
    ItemUnavailable,
    JsonRequired,
    OrderAlreadyPaid,
    OrderNotFound,
    OrderNotPaid,
    OriginNotAllowed,
    PaymentInProgress,
    PaymentUnavailable,
    PaymentUnresolved,
    RatingNotAllowed,
    SessionExpired,
    SessionNotFound,
    SessionRequired,
    TooManyAttempts,
    UnsupportedImageType,
    UploadRequired,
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
    # Admin area (Phase 3): 401 = not logged in, 403 = logged in without permission.
    AuthRequired: status.HTTP_401_UNAUTHORIZED,
    InvalidCredentials: status.HTTP_401_UNAUTHORIZED,
    TooManyAttempts: status.HTTP_429_TOO_MANY_REQUESTS,
    Forbidden: status.HTTP_403_FORBIDDEN,
    OriginNotAllowed: status.HTTP_403_FORBIDDEN,
    JsonRequired: status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
    UploadRequired: status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
    InvalidMenuItem: status.HTTP_422_UNPROCESSABLE_CONTENT,
    InvalidPrice: status.HTTP_422_UNPROCESSABLE_CONTENT,
    ConfirmationRequired: status.HTTP_428_PRECONDITION_REQUIRED,
    ConfirmationInvalid: status.HTTP_409_CONFLICT,
    # Checkout and payment (Phase 4).
    BasketEmpty: status.HTTP_409_CONFLICT,
    BasketInvalid: status.HTTP_409_CONFLICT,
    InvalidCustomerDetails: status.HTTP_422_UNPROCESSABLE_CONTENT,
    OrderNotFound: status.HTTP_404_NOT_FOUND,
    OrderAlreadyPaid: status.HTTP_409_CONFLICT,
    OrderNotPaid: status.HTTP_409_CONFLICT,
    PaymentInProgress: status.HTTP_409_CONFLICT,
    PaymentUnresolved: status.HTTP_409_CONFLICT,
    PaymentUnavailable: status.HTTP_503_SERVICE_UNAVAILABLE,
    InvalidWebhookSignature: status.HTTP_400_BAD_REQUEST,
    # Ratings (Phase 7).
    InvalidRating: status.HTTP_422_UNPROCESSABLE_CONTENT,
    ItemNotInOrder: status.HTTP_404_NOT_FOUND,
    RatingNotAllowed: status.HTTP_409_CONFLICT,
    AlreadyRated: status.HTTP_409_CONFLICT,
    # Menu item images.
    ImageTooLarge: status.HTTP_413_CONTENT_TOO_LARGE,
    UnsupportedImageType: status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
    InvalidImage: status.HTTP_400_BAD_REQUEST,
}


def error_body(code: str, message: str, **extra: Any) -> dict[str, Any]:
    return {"detail": {"code": code, "message": message, **extra}}


async def domain_error_handler(_request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, DomainError)
    status_code = next(
        (code for cls, code in STATUS_FOR_ERROR.items() if isinstance(exc, cls)),
        status.HTTP_400_BAD_REQUEST,
    )
    headers = {"Retry-After": str(exc.retry_after)} if isinstance(exc, TooManyAttempts) else None
    return JSONResponse(
        status_code=status_code,
        content=jsonable_encoder(error_body(exc.code, exc.message, **exc.extra())),
        headers=headers,
    )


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
