"""Customer session API schemas (FR1, FR2)."""

from datetime import datetime

from pydantic import BaseModel, Field


class StartSessionRequest(BaseModel):
    qr_reference: str = Field(min_length=1, max_length=100)


class SessionOut(BaseModel):
    """The session token itself is never in the body: it is only in an HttpOnly cookie."""

    table_number: int
    started_at: datetime
    expires_at: datetime
