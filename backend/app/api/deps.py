"""Shared FastAPI dependencies for the customer API."""

from typing import Annotated

from fastapi import Cookie, Depends
from sqlalchemy.orm import Session

from app.data.database import get_db
from app.models import CustomerSession
from app.services.errors import SessionRequired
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

__all__ = [
    "COOKIE_PATH",
    "SESSION_COOKIE",
    "CurrentSession",
    "DbSession",
    "SessionCookie",
    "get_current_session",
    "get_db",
]
