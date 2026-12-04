"""Customer session routes (FR1, FR2, UC-1, UC-2, client Q14)."""

from fastapi import APIRouter, Response, status

from app.api.deps import (
    COOKIE_PATH,
    SESSION_COOKIE,
    CurrentSession,
    DbSession,
    SessionCookie,
)
from app.core.config import get_settings
from app.models import CustomerSession
from app.schemas.common import ErrorResponse
from app.schemas.session import SessionOut, StartSessionRequest
from app.services.qr_table import CustomerSessionService

router = APIRouter(prefix="/api/sessions", tags=["sessions"])


def _session_out(service: CustomerSessionService, session: CustomerSession) -> SessionOut:
    return SessionOut(
        table_number=session.get_table().table_id,
        started_at=session.started_at,
        expires_at=service.expires_at(session),
    )


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=SessionOut,
    responses={
        200: {"model": SessionOut, "description": "Existing session for the same table"},
        404: {"model": ErrorResponse, "description": "invalid_qr"},
    },
)
def start_session(
    body: StartSessionRequest,
    response: Response,
    db: DbSession,
    session_token: SessionCookie = None,
) -> SessionOut:
    """Scan a table's QR code: validate the reference and start (or resume) a session.

    The session token is set as an HttpOnly cookie and never returned in the body.
    """
    service = CustomerSessionService(db)
    session = service.start_session(body.qr_reference, existing_session_id=session_token)
    if session_token and session.session_id == session_token:
        response.status_code = status.HTTP_200_OK
    response.set_cookie(
        key=SESSION_COOKIE,
        value=session.session_id,
        max_age=service.seconds_remaining(session),
        path=COOKIE_PATH,
        httponly=True,
        samesite="lax",
        secure=get_settings().environment != "development",
    )
    return _session_out(service, session)


@router.get(
    "/current",
    response_model=SessionOut,
    responses={401: {"model": ErrorResponse, "description": "session_required / expired"}},
)
def current_session(session: CurrentSession, db: DbSession) -> SessionOut:
    """Restore the session after a reload or lost connection (NFR9, client Q14)."""
    return _session_out(CustomerSessionService(db), session)
