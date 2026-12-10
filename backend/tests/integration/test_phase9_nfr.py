"""Phase 9: non-functional hardening (NFR2, NFR7, NFR8, NFR12).

Security headers, an authorisation sweep over every admin route, the customer data
retention job, a check that no personal data reaches the logs during a full checkout,
and a committed two-connection concurrency test on one basket (BUILD_PLAN Phase 2 gap).
"""

import logging
import re
import threading
from collections.abc import Iterator
from datetime import timedelta
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import Engine, text
from sqlalchemy.orm import Session

from app.api.deps import get_payment_gateway
from app.core.config import Settings, get_settings
from app.core.security_headers import SecurityHeadersMiddleware
from app.data.database import get_db
from app.data.repositories import OrderRepository
from app.integrations.payment import FakePaymentGateway
from app.jobs.retention import anonymise_expired_customer_data
from app.main import app
from app.models import MenuItem, Order
from app.models.base import utc_now
from app.models.order import ANONYMISED_EMAIL, ANONYMISED_NAME
from tests.integration.conftest import DETAILS, send_webhook
from tests.integration.factories import first_or_new_menu, make_item, make_order, make_table

# --- NFR7/NFR8: security headers ------------------------------------------------------------


def test_nfr7_security_headers_on_customer_api(api: TestClient) -> None:
    response = api.get("/api/menu")
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert response.headers["Referrer-Policy"] == "no-referrer"
    assert "frame-ancestors 'none'" in response.headers["Content-Security-Policy"]
    assert "Permissions-Policy" in response.headers
    # HSTS is off by default (no HTTPS locally); see the next test.
    assert "Strict-Transport-Security" not in response.headers


def test_nfr7_security_headers_on_errors_and_admin_not_cached(api: TestClient) -> None:
    response = api.get("/api/admin/me")
    assert response.status_code == 401
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["Cache-Control"] == "no-store"


def test_nfr7_docs_page_keeps_working_without_strict_csp(api: TestClient) -> None:
    response = api.get("/docs")
    assert response.status_code == 200
    assert "Content-Security-Policy" not in response.headers


def test_nfr7_hsts_sent_when_enabled() -> None:
    tiny = FastAPI()
    tiny.add_middleware(
        SecurityHeadersMiddleware, settings=Settings(hsts_enabled=True, hsts_max_age_seconds=60)
    )

    @tiny.get("/ping")
    def ping() -> dict[str, str]:
        return {"ok": "yes"}

    response = TestClient(tiny).get("/ping")
    assert response.headers["Strict-Transport-Security"] == "max-age=60; includeSubDomains"


def test_nfr7_cors_preflight_from_unknown_origin_gets_no_allow_header(api: TestClient) -> None:
    response = api.options(
        "/api/basket/items",
        headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "POST"},
    )
    assert "access-control-allow-origin" not in response.headers


# --- NFR7: every admin route needs a valid admin session --------------------------------------


def _admin_routes() -> list[tuple[str, str]]:
    """Every admin operation in the OpenAPI schema (FastAPI's own route registry)."""
    routes: list[tuple[str, str]] = []
    for path, operations in app.openapi()["paths"].items():
        if not path.startswith("/api/admin") or path == "/api/admin/login":
            continue
        for method in operations:
            routes.append((method.upper(), re.sub(r"\{[^}]+\}", "1", path)))
    return routes


def test_nfr7_every_admin_route_rejects_anonymous_requests(api: TestClient) -> None:
    routes = _admin_routes()
    assert len(routes) >= 10  # the sweep really found the admin API
    for method, path in routes:
        response = api.request(method, path, json={})
        # logout is idempotent (204 with no session); everything else must refuse.
        if path == "/api/admin/logout":
            assert response.status_code in (204, 401), path
            continue
        assert response.status_code in (401, 403), f"{method} {path} -> {response.status_code}"


def test_nfr7_admin_routes_reject_a_forged_cookie(api: TestClient) -> None:
    api.cookies.set("alfies_admin", "forged-token-value")
    response = api.get("/api/admin/menu-items")
    assert response.status_code == 401


def test_nfr7_production_refuses_placeholder_or_short_secret_key() -> None:
    with pytest.raises(ValidationError):
        Settings(environment="production", secret_key="change-me-in-env-file")
    with pytest.raises(ValidationError):
        Settings(environment="production", secret_key="too-short")
    assert Settings(environment="production", secret_key="x" * 32).secret_key == "x" * 32


# --- NFR8: the fake payment provider can never be used in production --------------------------


def test_nfr8_fake_payment_provider_refused_in_production() -> None:
    with pytest.raises(ValidationError):
        Settings(environment="production", payment_provider="fake")
    with pytest.raises(ValidationError):
        Settings(payment_provider="paypal")


def test_nfr8_fake_provider_selected_only_by_setting(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PAYMENT_PROVIDER", "fake")
    get_settings.cache_clear()
    try:
        assert isinstance(get_payment_gateway(), FakePaymentGateway)
    finally:
        monkeypatch.delenv("PAYMENT_PROVIDER")
        get_settings.cache_clear()
    assert not isinstance(get_payment_gateway(), FakePaymentGateway)


# --- NFR12: data retention ----------------------------------------------------------------------


@pytest.fixture
def item(db: Session) -> MenuItem:
    return make_item(db, first_or_new_menu(db), name="Retention Latte", price="3.00")


def test_nfr12_retention_anonymises_only_orders_past_the_period(
    db: Session, item: MenuItem
) -> None:
    old = make_order(db, item)
    old.customer_phone = "07700 900123"
    old.notes = "Ring Sam on arrival"
    old.created_at = utc_now() - timedelta(days=400)
    recent = make_order(db, item)
    recent.created_at = utc_now() - timedelta(days=30)
    db.flush()

    changed = anonymise_expired_customer_data(
        db, settings=Settings(customer_data_retention_days=365)
    )
    assert changed >= 1
    db.refresh(old)
    db.refresh(recent)
    assert (old.customer_name, old.customer_email) == (ANONYMISED_NAME, ANONYMISED_EMAIL)
    assert old.customer_phone is None and old.notes is None
    # Accounting data is kept.
    assert old.total == item.price and len(old.items) == 1
    assert recent.customer_email == "customer@example.com"

    # Running again changes nothing for this order (idempotent).
    anonymise_expired_customer_data(db, settings=Settings(customer_data_retention_days=365))
    db.refresh(old)
    assert old.customer_email == ANONYMISED_EMAIL


def test_nfr12_anonymised_orders_never_get_a_receipt(db: Session, item: MenuItem) -> None:
    order = make_order(db, item)
    order.payment_status = "paid"
    order.pos_status = "confirmed"
    order.customer_email = ANONYMISED_EMAIL
    db.flush()
    due = OrderRepository(db).list_receipts_due()
    assert order.order_id not in [o.order_id for o in due]


def test_nfr12_retention_period_must_be_positive() -> None:
    with pytest.raises(ValidationError):
        Settings(customer_data_retention_days=0)


# --- NFR12: no personal data in the logs ---------------------------------------------------------


def test_nfr12_full_checkout_logs_no_personal_data(
    pos_shopper: TestClient,
    db: Session,
    fake_gateway: FakePaymentGateway,
    item: MenuItem,
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG)
    assert pos_shopper.post("/api/basket/items", json={"item_id": item.item_id}).status_code == 200
    started = pos_shopper.post("/api/orders", json=DETAILS)
    assert started.status_code == 201, started.text
    order = db.get(Order, started.json()["order_id"])
    assert order is not None
    reference = order.payments[0].provider_reference
    assert reference is not None
    fake_gateway.pay(reference)
    assert (
        send_webhook(pos_shopper, fake_gateway, "checkout.session.completed", reference).status_code
        == 200
    )
    db.refresh(order)
    assert order.payment_status == "paid"
    assert caplog.records, "the checkout should have logged something"
    for value in (DETAILS["customer_name"], DETAILS["customer_email"], DETAILS["customer_phone"]):
        assert value not in caplog.text
    assert DETAILS["notes"] not in caplog.text


# --- NFR2: two connections updating one basket at once (committed data) -----------------------


@pytest.fixture
def committed_shop(db_engine: Engine) -> Iterator[dict[str, Any]]:
    """A table and an item committed for real, so separate connections can see them.
    Everything created is deleted afterwards."""
    with Session(db_engine) as setup:
        table = make_table(setup)
        menu_item = make_item(setup, first_or_new_menu(setup), name="Concurrency Scone")
        setup.commit()
        ids = {
            "table_id": table.table_id,
            "qr_reference": table.qr_reference,
            "item_id": menu_item.item_id,
        }
    yield ids
    with db_engine.begin() as conn:
        params = {"t": ids["table_id"], "i": ids["item_id"]}
        conn.execute(
            text(
                "DELETE FROM basket_item WHERE basket_id IN (SELECT b.basket_id FROM basket b "
                "JOIN customer_session s ON s.session_id = b.session_id WHERE s.table_id = :t)"
            ),
            params,
        )
        conn.execute(
            text(
                "DELETE FROM basket WHERE session_id IN "
                "(SELECT session_id FROM customer_session WHERE table_id = :t)"
            ),
            params,
        )
        conn.execute(text("DELETE FROM customer_session WHERE table_id = :t"), params)
        conn.execute(text("DELETE FROM cafe_table WHERE table_id = :t"), params)
        conn.execute(text("DELETE FROM menu_item WHERE item_id = :i"), params)


@pytest.fixture
def committed_api(db_engine: Engine) -> Iterator[TestClient]:
    """API client where each request gets its own connection and really commits."""

    def override_get_db() -> Iterator[Session]:
        with Session(db_engine) as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_nfr2_concurrent_adds_to_one_basket_lose_no_updates(
    committed_api: TestClient, committed_shop: dict[str, Any]
) -> None:
    started = committed_api.post(
        "/api/sessions", json={"qr_reference": committed_shop["qr_reference"]}
    )
    assert started.status_code == 201
    cookie = committed_api.cookies.get("alfies_session")
    assert cookie

    workers = 8
    barrier = threading.Barrier(workers)
    statuses: list[int] = []
    lock = threading.Lock()

    def add_one() -> None:
        with TestClient(app) as client:
            client.cookies.set("alfies_session", cookie, path="/api")
            barrier.wait()
            response = client.post(
                "/api/basket/items", json={"item_id": committed_shop["item_id"], "quantity": 1}
            )
            with lock:
                statuses.append(response.status_code)

    threads = [threading.Thread(target=add_one) for _ in range(workers)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)

    assert statuses == [200] * workers
    basket = committed_api.get("/api/basket").json()
    assert basket["item_count"] == workers  # no lost update
    assert len(basket["items"]) == 1  # no duplicate line for the same item
    assert basket["total"] == str(basket["items"][0]["subtotal"])
