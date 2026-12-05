"""Shared FastAPI dependencies for the customer and admin APIs."""

from collections.abc import Callable
from typing import Annotated

from fastapi import Cookie, Depends, Request
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.data.database import get_db
from app.models import AdminAction, CustomerSession, Manager
from app.services.auth import (
    DEFAULT_POLICY,
    AuthService,
    LoginRateLimiter,
    PermissionPolicy,
    get_login_rate_limiter,
)
from app.services.errors import JsonRequired, OriginNotAllowed, SessionRequired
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
    "SessionCookie",
    "get_auth_service",
    "get_current_manager",
    "get_current_session",
    "get_db",
    "get_permission_policy",
    "require_json_write",
    "require_permission",
]
