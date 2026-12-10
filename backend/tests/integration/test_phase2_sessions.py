"""Phase 2: QR table identification and customer sessions (FR1, FR2, UC-1, UC-2, NFR9)."""

from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import SESSION_COOKIE
from app.models import CustomerSession
from app.models.base import utc_now
from app.services.errors import InvalidTableReference, SessionExpired, SessionNotFound
from app.services.qr_table import CustomerSessionService, TableService
from tests.integration.factories import make_table


def session_count(db: Session) -> int:
    return db.scalar(select(func.count()).select_from(CustomerSession)) or 0


# --- service layer -----------------------------------------------------------------------


def test_fr1_validate_reference_finds_table(db: Session) -> None:
    table = make_table(db, "alfies-test-07")
    assert TableService(db).validate_reference("  alfies-test-07 ") is table
    assert TableService(db).validate_reference("nope") is None
    assert TableService(db).validate_reference("   ") is None


def test_fr1_start_session_creates_session_with_empty_basket(db: Session) -> None:
    table = make_table(db)
    session = CustomerSessionService(db).start_session(table.qr_reference)
    assert session.get_table() is table
    basket = session.get_basket()
    assert basket is not None and basket.is_empty()


def test_fr1_invalid_reference_creates_no_session(db: Session) -> None:
    before = session_count(db)
    with pytest.raises(InvalidTableReference):
        CustomerSessionService(db).start_session("not-a-table")
    assert session_count(db) == before


def test_fr2_same_table_reuses_session_and_other_table_starts_new(db: Session) -> None:
    table_a, table_b = make_table(db), make_table(db)
    service = CustomerSessionService(db)
    first = service.start_session(table_a.qr_reference)
    again = service.start_session(table_a.qr_reference, existing_session_id=first.session_id)
    assert again.session_id == first.session_id
    other = service.start_session(table_b.qr_reference, existing_session_id=first.session_id)
    assert other.session_id != first.session_id
    assert other.get_table() is table_b


def test_nfr9_session_expires_after_configured_minutes(db: Session) -> None:
    table = make_table(db)
    session = CustomerSessionService(db, expiry_minutes=180).start_session(table.qr_reference)
    later = session.started_at + timedelta(minutes=180)
    expired_service = CustomerSessionService(db, expiry_minutes=180, clock=lambda: later)
    with pytest.raises(SessionExpired):
        expired_service.get_session(session.session_id)
    # An expired session is not reused on a rescan: a new one is started.
    fresh = expired_service.start_session(table.qr_reference, session.session_id)
    assert fresh.session_id != session.session_id


def test_get_session_unknown_id_raises(db: Session) -> None:
    with pytest.raises(SessionNotFound):
        CustomerSessionService(db).get_session("unknown-token")


# --- API ------------------------------------------------------------------------------------


def test_fr1_scan_valid_qr_starts_session_with_httponly_cookie(
    api: TestClient, db: Session
) -> None:
    table = make_table(db)
    response = api.post("/api/sessions", json={"qr_reference": table.qr_reference})
    assert response.status_code == 201
    body = response.json()
    assert body["table_number"] == table.table_id  # FR2: table identified
    assert set(body) == {"table_number", "started_at", "expires_at"}  # no token in body

    set_cookie = response.headers["set-cookie"]
    assert set_cookie.startswith(f"{SESSION_COOKIE}=")
    assert "HttpOnly" in set_cookie
    assert "Path=/api" in set_cookie
    assert "samesite=lax" in set_cookie.lower()
    token = api.cookies.get(SESSION_COOKIE)
    assert token and db.get(CustomerSession, token) is not None


def test_fr1_invalid_qr_returns_clear_error_and_no_session(api: TestClient, db: Session) -> None:
    before = session_count(db)
    response = api.post("/api/sessions", json={"qr_reference": "unknown-table"})
    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "invalid_qr"
    assert "QR code" in response.json()["detail"]["message"]
    assert "set-cookie" not in response.headers
    assert session_count(db) == before


def test_fr1_qr_reference_is_validated(api: TestClient) -> None:
    for body in ({}, {"qr_reference": ""}, {"qr_reference": "x" * 101}):
        response = api.post("/api/sessions", json=body)
        assert response.status_code == 422
        assert response.json()["detail"]["code"] == "validation_error"


def test_fr2_rescan_same_table_returns_existing_session(api: TestClient, db: Session) -> None:
    table = make_table(db)
    first = api.post("/api/sessions", json={"qr_reference": table.qr_reference})
    token = api.cookies.get(SESSION_COOKIE)
    second = api.post("/api/sessions", json={"qr_reference": table.qr_reference})
    assert first.status_code == 201
    assert second.status_code == 200
    assert api.cookies.get(SESSION_COOKIE) == token


def test_fr2_scan_different_table_starts_new_session(api: TestClient, db: Session) -> None:
    table_a, table_b = make_table(db), make_table(db)
    api.post("/api/sessions", json={"qr_reference": table_a.qr_reference})
    token_a = api.cookies.get(SESSION_COOKIE)
    response = api.post("/api/sessions", json={"qr_reference": table_b.qr_reference})
    assert response.status_code == 201
    assert response.json()["table_number"] == table_b.table_id
    assert api.cookies.get(SESSION_COOKIE) != token_a


def test_nfr9_current_session_restored_with_cookie(api: TestClient, db: Session) -> None:
    table = make_table(db)
    api.post("/api/sessions", json={"qr_reference": table.qr_reference})
    response = api.get("/api/sessions/current")
    assert response.status_code == 200
    assert response.json()["table_number"] == table.table_id


def test_current_session_without_cookie_is_401_session_required(api: TestClient) -> None:
    response = api.get("/api/sessions/current")
    assert response.status_code == 401
    assert response.json()["detail"]["code"] == "session_required"


def test_current_session_with_unknown_cookie_is_401_session_expired(api: TestClient) -> None:
    api.cookies.set(SESSION_COOKIE, "not-a-real-session", path="/api")
    response = api.get("/api/sessions/current")
    assert response.status_code == 401
    assert response.json()["detail"]["code"] == "session_expired"


def test_current_session_expired_is_401_session_expired(api: TestClient, db: Session) -> None:
    table = make_table(db)
    api.post("/api/sessions", json={"qr_reference": table.qr_reference})
    session = db.get(CustomerSession, api.cookies.get(SESSION_COOKIE))
    assert session is not None
    session.started_at = utc_now() - timedelta(minutes=181)
    db.flush()
    response = api.get("/api/sessions/current")
    assert response.status_code == 401
    assert response.json()["detail"]["code"] == "session_expired"
