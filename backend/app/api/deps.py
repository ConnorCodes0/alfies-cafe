"""Shared FastAPI dependencies for the customer and admin APIs."""

from collections.abc import Callable
from functools import lru_cache
from typing import Annotated

from fastapi import Cookie, Depends, Request
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.data.database import get_db
from app.integrations.email import EmailService
from app.integrations.factory import (
    build_email_service,
    build_image_storage,
    build_pos_client,
)
from app.integrations.payment import (
    FakePaymentGateway,
    PaymentGateway,
    StripePaymentGateway,
)
from app.integrations.pos import DeferredPOSService, POSClient, POSService
from app.integrations.storage import ImageStorage
from app.models import AdminAction, CustomerSession, Manager
from app.services.auth import (
    DEFAULT_POLICY,
    AuthService,
    LoginRateLimiter,
    PermissionPolicy,
    get_login_rate_limiter,
)
from app.services.errors import (
    ImageTooLarge,
    JsonRequired,
    OriginNotAllowed,
    SessionRequired,
    UploadRequired,
)
from app.services.menu_images import MenuImageService, too_large_message
from app.services.notifications import ReceiptService
from app.services.orders import OrderService, PaymentService
from app.services.pos_delivery import POSDeliveryService
from app.services.qr_table import CustomerSessionService

SESSION_COOKIE = "alfies_session"
COOKIE_PATH = "/api"

DbSession = Annotated[Session, Depends(get_db)]
SessionCookie = Annotated[str | None, Cookie(alias=SESSION_COOKIE)]


def get_current_session(db: DbSession, session_token: SessionCookie = None) -> CustomerSession:
    """The customer's session from the HttpOnly cookie.

    401 ``session_required`` without a cookie; 401 ``session_expired`` for an unknown or
    expired session.
    """
    if not session_token:
        raise SessionRequired()
    return CustomerSessionService(db).get_session(session_token)


CurrentSession = Annotated[CustomerSession, Depends(get_current_session)]


# --- Payment provider and POS (Phase 4). Tests override these with fakes. ---


@lru_cache
def _fake_gateway() -> FakePaymentGateway:
    """One in-memory gateway per process (PAYMENT_PROVIDER=fake, load testing only)."""
    return FakePaymentGateway()


def get_payment_gateway() -> PaymentGateway:
    settings = get_settings()
    if settings.payment_provider == "fake":
        return _fake_gateway()
    return StripePaymentGateway(settings.stripe_secret_key, settings.stripe_webhook_secret)


def get_pos_client() -> POSClient:
    """The POS adapter chosen by ``POS_PROVIDER`` (only the stub exists until the café's
    POS API is known, Open question 5). One instance per process."""
    return build_pos_client(get_settings())


def get_email_service() -> EmailService:
    return build_email_service(get_settings())


PosClientDep = Annotated[POSClient, Depends(get_pos_client)]
EmailDep = Annotated[EmailService, Depends(get_email_service)]


def get_pos_service(db: DbSession, client: PosClientDep, email: EmailDep) -> POSService:
    if get_settings().pos_provider == "none":
        return DeferredPOSService()
    return POSDeliveryService(db, client, ReceiptService(db, email))


def get_pos_delivery_service(
    db: DbSession, client: PosClientDep, email: EmailDep
) -> POSDeliveryService:
    """The concrete delivery service, for the admin retry/reconciliation routes."""
    return POSDeliveryService(db, client, ReceiptService(db, email))


Gateway = Annotated[PaymentGateway, Depends(get_payment_gateway)]
POS = Annotated[POSService, Depends(get_pos_service)]
POSDeliveryDep = Annotated[POSDeliveryService, Depends(get_pos_delivery_service)]


def get_order_service(db: DbSession, gateway: Gateway, pos: POS) -> OrderService:
    return OrderService(db, gateway, pos)


def get_payment_service(db: DbSession, gateway: Gateway, pos: POS) -> PaymentService:
    return PaymentService(db, gateway, pos)


OrderServiceDep = Annotated[OrderService, Depends(get_order_service)]
PaymentServiceDep = Annotated[PaymentService, Depends(get_payment_service)]


# --- Admin area (NFR7). All auth logic is in AuthService; these only wire it up. ---

ADMIN_COOKIE = "alfies_admin"
ADMIN_COOKIE_PATH = "/api/admin"
SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})

AdminCookie = Annotated[str | None, Cookie(alias=ADMIN_COOKIE)]


def get_permission_policy() -> PermissionPolicy:
    """The role -> action policy. Tests override this to prove the 403 path."""
    return DEFAULT_POLICY


def get_auth_service(
    db: DbSession,
    policy: Annotated[PermissionPolicy, Depends(get_permission_policy)],
    rate_limiter: Annotated[LoginRateLimiter, Depends(get_login_rate_limiter)],
) -> AuthService:
    return AuthService(db, policy=policy, rate_limiter=rate_limiter)


AuthServiceDep = Annotated[AuthService, Depends(get_auth_service)]


def require_json_write(request: Request) -> None:
    """CSRF protection for every admin write (with the SameSite=Strict cookie): the body
    must be JSON, and a browser ``Origin`` header, when sent, must be an allowed origin."""
    if request.method in SAFE_METHODS:
        return
    origin = request.headers.get("origin")
    if origin is not None and origin not in get_settings().cors_origins:
        raise OriginNotAllowed()
    content_type = request.headers.get("content-type", "")
    if content_type.split(";", 1)[0].strip().lower() != "application/json":
        raise JsonRequired()


# --- Menu item image upload (FR18). Tests override get_image_storage with a temp folder. ---

UPLOAD_HEADER = "x-requested-with"
UPLOAD_HEADER_VALUE = "XMLHttpRequest"
# Room for the multipart boundaries and part headers around the file itself.
MULTIPART_OVERHEAD_BYTES = 64 * 1024


def get_image_storage() -> ImageStorage:
    return build_image_storage(get_settings())


ImageStorageDep = Annotated[ImageStorage, Depends(get_image_storage)]


def get_menu_image_service(db: DbSession, storage: ImageStorageDep) -> MenuImageService:
    settings = get_settings()
    return MenuImageService(
        db,
        storage,
        max_bytes=settings.max_upload_mb * 1024 * 1024,
        max_width=settings.image_max_width,
    )


MenuImageServiceDep = Annotated[MenuImageService, Depends(get_menu_image_service)]


def require_image_upload(request: Request) -> None:
    """CSRF protection for the one non-JSON admin write (with the SameSite=Strict
    cookie): an allowed ``Origin`` if one is sent, ``multipart/form-data``, and the
    ``X-Requested-With`` header, which a cross-site HTML form can't add. Also refuses a
    declared ``Content-Length`` over the limit before any of the body is read (413)."""
    origin = request.headers.get("origin")
    if origin is not None and origin not in get_settings().cors_origins:
        raise OriginNotAllowed()
    content_type = request.headers.get("content-type", "")
    if content_type.split(";", 1)[0].strip().lower() != "multipart/form-data":
        raise UploadRequired()
    if request.headers.get(UPLOAD_HEADER) != UPLOAD_HEADER_VALUE:
        raise UploadRequired()
    max_bytes = get_settings().max_upload_mb * 1024 * 1024
    declared = request.headers.get("content-length", "")
    if declared.isdigit() and int(declared) > max_bytes + MULTIPART_OVERHEAD_BYTES:
        raise ImageTooLarge(too_large_message(max_bytes))


def get_current_manager(auth: AuthServiceDep, admin_token: AdminCookie = None) -> Manager:
    """Check 1 (diagrams/09): a valid admin session, otherwise 401 ``auth_required``."""
    return auth.get_manager_for_token(admin_token)


CurrentManager = Annotated[Manager, Depends(get_current_manager)]


def require_permission(action: AdminAction) -> Callable[..., Manager]:
    """Check 2 (diagrams/09) for one action: authenticate first (401), then authorise
    (403). Use as ``manager: Annotated[Manager, Depends(require_permission(...))]``."""

    def dependency(manager: CurrentManager, auth: AuthServiceDep) -> Manager:
        auth.authorise(manager, action)
        return manager

    return dependency


__all__ = [
    "ADMIN_COOKIE",
    "ADMIN_COOKIE_PATH",
    "COOKIE_PATH",
    "SESSION_COOKIE",
    "AdminCookie",
    "AuthServiceDep",
    "CurrentManager",
    "CurrentSession",
    "DbSession",
    "OrderServiceDep",
    "PaymentServiceDep",
    "SessionCookie",
    "get_auth_service",
    "get_current_manager",
    "get_current_session",
    "get_db",
    "get_email_service",
    "get_image_storage",
    "get_menu_image_service",
    "get_payment_gateway",
    "get_pos_client",
    "get_pos_delivery_service",
    "get_pos_service",
    "get_permission_policy",
    "require_image_upload",
    "require_json_write",
    "require_permission",
]
