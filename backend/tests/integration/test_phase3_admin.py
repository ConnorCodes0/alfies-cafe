"""Phase 3: admin authentication and menu management.

FR18, FR19, NFR7, UC-11 to UC-14, client Q11, Open questions 12, 13 and 16,
diagrams/04 and 09 (authenticate -> 401, then authorise each action -> 403).
"""

from collections.abc import Iterable, Iterator
from datetime import timedelta
from decimal import Decimal

import pytest
from argon2 import PasswordHasher
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import ADMIN_COOKIE, get_permission_policy
from app.data.repositories import ManagerRepository, MenuRepository, OrderRepository
from app.main import app
from app.models import (
    AdminAction,
    AdminSession,
    Manager,
    ManagerRole,
    Menu,
    MenuCategory,
    MenuItem,
    OrderItem,
)
from app.models.base import utc_now
from app.services.auth import (
    DEFAULT_POLICY,
    AuthService,
    LoginRateLimiter,
    get_login_rate_limiter,
    hash_token,
)
from app.services.errors import (
    ConfirmationInvalid,
    ConfirmationRequired,
    Forbidden,
    TooManyAttempts,
)
from tests.integration.factories import first_or_new_menu, make_item, make_order, make_table

PASSWORD = "correct horse battery staple"


@pytest.fixture
def limiter() -> LoginRateLimiter:
    return LoginRateLimiter(max_failures=5, window_seconds=900)


@pytest.fixture
def admin_api(api: TestClient, limiter: LoginRateLimiter) -> Iterator[TestClient]:
    """The rolled-back API client with a fresh login rate limiter per test."""
    app.dependency_overrides[get_login_rate_limiter] = lambda: limiter
    yield api


@pytest.fixture
def manager(db: Session) -> Manager:
    return ManagerRepository(db).add("test-manager", PasswordHasher().hash(PASSWORD))


@pytest.fixture
def logged_in(admin_api: TestClient, manager: Manager) -> TestClient:
    response = admin_api.post(
        "/api/admin/login", json={"username": manager.username, "password": PASSWORD}
    )
    assert response.status_code == 200, response.text
    return admin_api


@pytest.fixture
def menu(db: Session) -> Menu:
    return first_or_new_menu(db)


@pytest.fixture
def latte(db: Session, menu: Menu) -> MenuItem:
    return make_item(db, menu, name="Admin Test Latte", price="3.40")


def new_item_body(**overrides: object) -> dict[str, object]:
    body: dict[str, object] = {
        "name": "Bacon Bap",
        "description": "Smoked back bacon in a soft white bap.",
        "price": "4.50",
        "image_url": "/images/menu/bacon-bap.jpg",
        "category": "breakfast",
    }
    body.update(overrides)
    return body


def customer_client(db: Session) -> TestClient:
    """A second client (own cookie jar) that has scanned a table QR code."""
    client = TestClient(app)
    table = make_table(db)
    assert (
        client.post("/api/sessions", json={"qr_reference": table.qr_reference}).status_code == 201
    )
    return client


def delete_token(client: TestClient, item: MenuItem) -> str:
    response = client.post(f"/api/admin/menu-items/{item.item_id}/delete-request", json={})
    assert response.status_code == 200, response.text
    return response.json()["confirmation_token"]


def code(response) -> str:  # type: ignore[no-untyped-def]
    return response.json()["detail"]["code"]


# --- UC-11 / NFR7: login, session, logout --------------------------------------------------


def test_nfr7_login_sets_httponly_strict_cookie_and_me_works(
    logged_in: TestClient, manager: Manager
) -> None:
    me = logged_in.get("/api/admin/me")
    assert me.status_code == 200
    assert me.json() == {"username": manager.username, "role": "manager"}


def test_nfr7_login_cookie_flags(admin_api: TestClient, manager: Manager) -> None:
    response = admin_api.post(
        "/api/admin/login", json={"username": manager.username, "password": PASSWORD}
    )
    assert response.status_code == 200
    cookie = response.headers["set-cookie"].lower()
    assert f"{ADMIN_COOKIE}=" in cookie
    assert "httponly" in cookie
    assert "samesite=strict" in cookie
    assert "path=/api/admin" in cookie
    # The token is never in the body.
    assert "token" not in response.text


def test_nfr7_session_table_stores_only_token_hash(
    admin_api: TestClient, manager: Manager, db: Session
) -> None:
    admin_api.post("/api/admin/login", json={"username": manager.username, "password": PASSWORD})
    token = admin_api.cookies.get(ADMIN_COOKIE)
    assert token
    rows = list(
        db.scalars(select(AdminSession).where(AdminSession.manager_id == manager.manager_id))
    )
    assert len(rows) == 1
    assert rows[0].token_hash == hash_token(token)
    assert rows[0].token_hash != token
    assert manager.credential_hash.startswith("$argon2")
    assert PASSWORD not in manager.credential_hash


@pytest.mark.parametrize(
    ("username", "password"),
    [("test-manager", "wrong password"), ("nobody-here", PASSWORD), ("", PASSWORD)],
)
def test_nfr7_bad_credentials_give_generic_401(
    admin_api: TestClient, manager: Manager, username: str, password: str
) -> None:
    response = admin_api.post("/api/admin/login", json={"username": username, "password": password})
    assert response.status_code == 401
    assert code(response) == "invalid_credentials"
    assert response.json()["detail"]["message"] == "The username or password is incorrect."
    assert ADMIN_COOKIE not in response.cookies


def test_nfr7_login_rate_limited_after_five_failures(
    admin_api: TestClient, manager: Manager
) -> None:
    for _ in range(5):
        bad = admin_api.post(
            "/api/admin/login", json={"username": manager.username, "password": "nope"}
        )
        assert bad.status_code == 401
    blocked = admin_api.post(
        "/api/admin/login", json={"username": manager.username, "password": PASSWORD}
    )
    assert blocked.status_code == 429
    assert code(blocked) == "too_many_attempts"
    assert int(blocked.headers["Retry-After"]) > 0


def test_nfr7_rate_limiter_window_expires_and_success_resets() -> None:
    now = [0.0]
    limiter = LoginRateLimiter(max_failures=2, window_seconds=60, clock=lambda: now[0])
    limiter.record_failure("Manager", "1.2.3.4")
    limiter.record_failure("manager", "1.2.3.4")
    with pytest.raises(TooManyAttempts):
        limiter.check("manager", "1.2.3.4")
    limiter.check("manager", "5.6.7.8")  # a different IP is a different key
    now[0] = 61.0
    limiter.check("manager", "1.2.3.4")  # window passed
    limiter.record_failure("manager", "1.2.3.4")
    limiter.reset("manager", "1.2.3.4")
    limiter.record_failure("manager", "1.2.3.4")
    limiter.check("manager", "1.2.3.4")


def test_nfr7_logout_revokes_session(logged_in: TestClient, db: Session) -> None:
    token = logged_in.cookies.get(ADMIN_COOKIE)
    assert logged_in.post("/api/admin/logout", json={}).status_code == 204
    assert db.get(AdminSession, hash_token(token)) is None
    # Replaying the old cookie no longer works.
    logged_in.cookies.set(ADMIN_COOKIE, token, path="/api/admin")
    assert logged_in.get("/api/admin/me").status_code == 401


def test_nfr7_idle_session_expires(logged_in: TestClient, db: Session) -> None:
    session = db.get(AdminSession, hash_token(logged_in.cookies.get(ADMIN_COOKIE)))
    assert session is not None
    session.last_seen_at = utc_now() - timedelta(minutes=31)
    db.flush()
    response = logged_in.get("/api/admin/me")
    assert response.status_code == 401
    assert code(response) == "auth_required"


def test_nfr7_absolute_session_lifetime_expires(logged_in: TestClient, db: Session) -> None:
    session = db.get(AdminSession, hash_token(logged_in.cookies.get(ADMIN_COOKIE)))
    assert session is not None
    session.expires_at = utc_now() - timedelta(seconds=1)
    db.flush()
    assert logged_in.get("/api/admin/me").status_code == 401


def test_nfr7_activity_refreshes_idle_timer(logged_in: TestClient, db: Session) -> None:
    session = db.get(AdminSession, hash_token(logged_in.cookies.get(ADMIN_COOKIE)))
    assert session is not None
    session.last_seen_at = utc_now() - timedelta(minutes=29)
    db.flush()
    assert logged_in.get("/api/admin/me").status_code == 200
    db.refresh(session)
    assert utc_now() - session.last_seen_at < timedelta(minutes=1)


# --- Check 1: every admin route needs authentication (401) ------------------------------

# The only admin routes that may be called without a session (diagrams/09 "login").
PUBLIC_ADMIN_ROUTES = {("POST", "/api/admin/login"), ("POST", "/api/admin/logout")}


def discover_admin_routes() -> list[tuple[str, str]]:
    """Every (method, path) the app serves under /api/admin, read from the router itself,
    so a newly added admin route is tested automatically and can't be missed (NFR7)."""
    found: set[tuple[str, str]] = set()

    def walk(routes: Iterable[object]) -> None:
        for route in routes:
            if isinstance(route, APIRoute):
                if route.path.startswith("/api/admin"):
                    found.update((m, route.path) for m in route.methods if m != "HEAD")
            elif (inner := getattr(route, "original_router", None)) is not None:
                # FastAPI >= 0.16x wraps each include_router() in an _IncludedRouter.
                walk(inner.routes)

    walk(app.routes)
    return sorted(found - PUBLIC_ADMIN_ROUTES)


ADMIN_ROUTES = discover_admin_routes()


def test_nfr7_admin_route_discovery_finds_every_known_route() -> None:
    """Guards the discovery itself: if it silently found nothing, the loop would pass."""
    expected = {
        ("GET", "/api/admin/me"),
        ("GET", "/api/admin/menu-items"),
        ("POST", "/api/admin/menu-items"),
        ("PATCH", "/api/admin/menu-items/{item_id}"),
        ("POST", "/api/admin/menu-items/{item_id}/disable"),
        ("POST", "/api/admin/menu-items/{item_id}/enable"),
        ("POST", "/api/admin/menu-items/{item_id}/delete-request"),
        ("DELETE", "/api/admin/menu-items/{item_id}"),
    }
    assert expected <= set(ADMIN_ROUTES)
    # Cross-check against the public OpenAPI schema, independent of router internals.
    schema_routes = {
        (method.upper(), path)
        for path, ops in app.openapi()["paths"].items()
        if path.startswith("/api/admin")
        for method in ops
    }
    assert schema_routes - PUBLIC_ADMIN_ROUTES <= set(ADMIN_ROUTES)


def test_nfr7_every_admin_action_route_has_a_403_test() -> None:
    """A new protected route must also be mapped to an action in ACTION_ROUTES below."""
    covered = {(method, path) for _action, method, path in ACTION_ROUTES}
    missing = set(ADMIN_ROUTES) - covered - {("GET", "/api/admin/me")}
    assert not missing, f"admin routes without a permission (403) test: {sorted(missing)}"


def test_nfr7_public_admin_routes_need_no_session(admin_api: TestClient) -> None:
    assert admin_api.post("/api/admin/logout", json={}).status_code == 204


@pytest.mark.parametrize(("method", "path"), ADMIN_ROUTES)
def test_nfr7_admin_routes_reject_unauthenticated(
    admin_api: TestClient, latte: MenuItem, db: Session, method: str, path: str
) -> None:
    body = new_item_body() if path.endswith("menu-items") else {}
    response = admin_api.request(method, path.format(item_id=latte.item_id, order_id=1), json=body)
    assert response.status_code == 401
    assert code(response) == "auth_required"
    db.refresh(latte)
    assert latte.is_available and not latte.is_deleted


@pytest.mark.parametrize(("method", "path"), ADMIN_ROUTES)
def test_nfr7_admin_routes_reject_forged_cookie(
    admin_api: TestClient, latte: MenuItem, method: str, path: str
) -> None:
    admin_api.cookies.set(ADMIN_COOKIE, "not-a-real-session", path="/api/admin")
    response = admin_api.request(method, path.format(item_id=latte.item_id, order_id=1), json={})
    assert response.status_code == 401


# --- Check 2: per-action authorisation (403) --------------------------------------------


ACTION_ROUTES = [
    (AdminAction.MENU_VIEW, "GET", "/api/admin/menu-items"),
    (AdminAction.MENU_ADD, "POST", "/api/admin/menu-items"),
    (AdminAction.MENU_UPDATE, "PATCH", "/api/admin/menu-items/{item_id}"),
    (AdminAction.MENU_UPDATE, "POST", "/api/admin/menu-items/{item_id}/image"),
    (AdminAction.MENU_DISABLE, "POST", "/api/admin/menu-items/{item_id}/disable"),
    (AdminAction.MENU_DISABLE, "POST", "/api/admin/menu-items/{item_id}/enable"),
    (AdminAction.MENU_DELETE, "POST", "/api/admin/menu-items/{item_id}/delete-request"),
    (AdminAction.MENU_DELETE, "DELETE", "/api/admin/menu-items/{item_id}"),
    # Phase 5: POS delivery and reconciliation (FR20, NFR9).
    (AdminAction.ORDERS_VIEW, "GET", "/api/admin/orders/undelivered"),
    (AdminAction.ORDERS_VIEW, "GET", "/api/admin/reconciliation"),
    (AdminAction.ORDERS_RETRY, "POST", "/api/admin/orders/{order_id}/pos-retry"),
]


def test_nfr7_manager_with_insufficient_role_gets_403(
    admin_api: TestClient, manager: Manager, db: Session, latte: MenuItem
) -> None:
    """A policy where only the admin role may delete: a plain 'manager' gets 403, an
    'admin' is allowed (diagrams/09 "Not authorised -> Deny requested action (403)")."""
    policy = {**DEFAULT_POLICY, AdminAction.MENU_DELETE.value: {ManagerRole.ADMIN.value}}
    app.dependency_overrides[get_permission_policy] = lambda: policy
    url = f"/api/admin/menu-items/{latte.item_id}/delete-request"

    admin_api.post("/api/admin/login", json={"username": manager.username, "password": PASSWORD})
    denied = admin_api.post(url, json={})
    assert denied.status_code == 403
    assert code(denied) == "forbidden"
    assert admin_api.get("/api/admin/menu-items").status_code == 200  # other actions allowed
    admin_api.post("/api/admin/logout", json={})

    ManagerRepository(db).add("test-admin", PasswordHasher().hash(PASSWORD), ManagerRole.ADMIN)
    admin_api.post("/api/admin/login", json={"username": "test-admin", "password": PASSWORD})
    assert admin_api.post(url, json={}).status_code == 200
    db.refresh(latte)
    assert not latte.is_deleted


@pytest.mark.parametrize(("action", "method", "path"), ACTION_ROUTES)
def test_nfr7_logged_in_without_permission_gets_403(
    logged_in: TestClient,
    latte: MenuItem,
    db: Session,
    action: AdminAction,
    method: str,
    path: str,
) -> None:
    """diagrams/09: authenticated, but the policy denies this one action -> 403."""
    policy = {key: roles for key, roles in DEFAULT_POLICY.items() if key != action.value}
    app.dependency_overrides[get_permission_policy] = lambda: policy
    body = new_item_body() if path.endswith("menu-items") else {"price": "9.99"}
    response = logged_in.request(method, path.format(item_id=latte.item_id, order_id=1), json=body)
    assert response.status_code == 403
    assert code(response) == "forbidden"
    db.refresh(latte)
    assert latte.price == Decimal("3.40") and latte.is_available and not latte.is_deleted
    # Other actions are still allowed.
    if action is not AdminAction.MENU_VIEW:
        assert logged_in.get("/api/admin/menu-items").status_code == 200


def test_nfr7_unknown_role_and_unknown_action_are_refused(db: Session) -> None:
    service = AuthService(db)
    staff = Manager(username="x", credential_hash="x", role="staff")
    with pytest.raises(Forbidden):
        service.authorise(staff, AdminAction.MENU_ADD)
    boss = Manager(username="y", credential_hash="y", role=ManagerRole.ADMIN.value)
    service.authorise(boss, AdminAction.MENU_DELETE)
    with pytest.raises(Forbidden):
        service.authorise(boss, "orders.refund")
    assert boss.is_authorised("menu.add", DEFAULT_POLICY)
    assert not boss.is_authorised("menu.add", {})


# --- CSRF (NFR7) -------------------------------------------------------------------------


def test_nfr7_admin_write_must_be_json(logged_in: TestClient, latte: MenuItem) -> None:
    response = logged_in.post(
        f"/api/admin/menu-items/{latte.item_id}/disable",
        content="x",
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    assert response.status_code == 415
    assert code(response) == "json_required"


def test_nfr7_admin_write_from_other_origin_rejected(
    logged_in: TestClient, latte: MenuItem
) -> None:
    url = f"/api/admin/menu-items/{latte.item_id}/disable"
    bad = logged_in.post(url, json={}, headers={"Origin": "https://evil.example"})
    assert bad.status_code == 403
    assert code(bad) == "origin_not_allowed"
    good = logged_in.post(url, json={}, headers={"Origin": "http://localhost:5173"})
    assert good.status_code == 200


# --- UC-12 / FR18: add item --------------------------------------------------------------


def test_fr18_add_menu_item_visible_to_customers(logged_in: TestClient, db: Session) -> None:
    response = logged_in.post("/api/admin/menu-items", json=new_item_body())
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["price"] == "4.50"
    assert body["category"] == "breakfast" and body["category_label"] == "Breakfast"
    assert body["is_available"] is True
    item = db.get(MenuItem, body["item_id"])
    assert item is not None and item.price == Decimal("4.50")
    detail = TestClient(app).get(f"/api/menu/items/{body['item_id']}")
    assert detail.status_code == 200
    assert detail.json()["name"] == "Bacon Bap"


def test_fr18_add_item_accepts_zero_price_and_strips_text(logged_in: TestClient) -> None:
    response = logged_in.post(
        "/api/admin/menu-items",
        json=new_item_body(name="  Tap water  ", price="0", category="drinks"),
    )
    assert response.status_code == 201
    assert response.json()["price"] == "0.00"
    assert response.json()["name"] == "Tap water"


@pytest.mark.parametrize(
    ("overrides", "expected_code"),
    [
        ({"price": "-0.01"}, "invalid_price"),
        ({"price": "3.999"}, "invalid_price"),
        ({"price": "100000000.00"}, "invalid_price"),
        ({"price": "NaN"}, "validation_error"),
        ({"price": "abc"}, "validation_error"),
        ({"category": "food"}, "invalid_category"),
        ({"category": ""}, "invalid_menu_item"),
        ({"name": "   "}, "invalid_menu_item"),
        ({"name": "x" * 101}, "invalid_menu_item"),
        ({"description": ""}, "invalid_menu_item"),
        ({"image_url": "   "}, "invalid_menu_item"),
        ({"image_url": "javascript:alert(1)"}, "invalid_menu_item"),
        ({"image_url": "//evil.example/x.jpg"}, "invalid_menu_item"),
        ({"surprise": "field"}, "validation_error"),
    ],
)
def test_fr18_add_item_validation(
    logged_in: TestClient, db: Session, overrides: dict[str, object], expected_code: str
) -> None:
    before = db.scalar(select(MenuItem.item_id).order_by(MenuItem.item_id.desc()).limit(1))
    response = logged_in.post("/api/admin/menu-items", json=new_item_body(**overrides))
    assert response.status_code == 422, response.text
    assert code(response) == expected_code
    after = db.scalar(select(MenuItem.item_id).order_by(MenuItem.item_id.desc()).limit(1))
    assert after == before


# image_url may be left out: the item gets a placeholder until its photo is uploaded
# (tests/integration/test_menu_image_upload.py). A blank one is still rejected (422).
@pytest.mark.parametrize("missing", ["name", "description", "price", "category"])
def test_fr18_add_item_required_fields(logged_in: TestClient, missing: str) -> None:
    body = new_item_body()
    del body[missing]
    response = logged_in.post("/api/admin/menu-items", json=body)
    assert response.status_code == 422
    assert code(response) == "validation_error"


def test_fr18_admin_list_includes_disabled_but_not_deleted(
    logged_in: TestClient, db: Session, menu: Menu
) -> None:
    shown = make_item(db, menu, name="Shown Disabled", is_available=False)
    gone = make_item(db, menu, name="Gone Item")
    MenuRepository(db).soft_delete_item(gone)
    ids = {item["item_id"] for item in logged_in.get("/api/admin/menu-items").json()["items"]}
    assert shown.item_id in ids
    assert gone.item_id not in ids


def test_fr18_admin_list_includes_category_options(logged_in: TestClient) -> None:
    """Open question 20: the add/edit form's category select comes from the API."""
    categories = logged_in.get("/api/admin/menu-items").json()["categories"]
    assert [c["code"] for c in categories] == [
        "breakfast",
        "lunch",
        "light_bites",
        "drinks",
        "cakes_pastries",
        "merchandise",
    ]
    assert {"code": "light_bites", "label": "Light bites"} in categories


# --- Open question 13: edit item, including price -----------------------------------------


def test_fr18_update_item_price_keeps_order_history(
    logged_in: TestClient, db: Session, latte: MenuItem
) -> None:
    order = make_order(db, latte, quantity=2)
    response = logged_in.patch(f"/api/admin/menu-items/{latte.item_id}", json={"price": "3.75"})
    assert response.status_code == 200, response.text
    assert response.json()["price"] == "3.75"
    db.refresh(latte)
    assert latte.price == Decimal("3.75")
    line = db.scalar(select(OrderItem).where(OrderItem.order_id == order.order_id))
    assert line is not None and line.unit_price == Decimal("3.40")


def test_fr13_open_basket_picks_up_edited_price(
    logged_in: TestClient, db: Session, latte: MenuItem
) -> None:
    customer = customer_client(db)
    customer.post("/api/basket/items", json={"item_id": latte.item_id, "quantity": 2})
    logged_in.patch(f"/api/admin/menu-items/{latte.item_id}", json={"price": "4.00"})
    basket = customer.get("/api/basket").json()
    assert basket["total"] == "8.00"


def test_fr18_partial_update_changes_only_sent_fields(
    logged_in: TestClient, db: Session, latte: MenuItem
) -> None:
    response = logged_in.patch(
        f"/api/admin/menu-items/{latte.item_id}",
        json={"name": "Oat Latte", "category": "drinks", "description": "With oat milk."},
    )
    assert response.status_code == 200
    db.refresh(latte)
    assert (latte.name, latte.description, latte.price) == (
        "Oat Latte",
        "With oat milk.",
        Decimal("3.40"),
    )


@pytest.mark.parametrize(
    ("body", "expected_code"),
    [
        ({}, "invalid_menu_item"),
        ({"name": None}, "invalid_menu_item"),
        ({"price": None}, "invalid_price"),
        ({"price": "-1"}, "invalid_price"),
        ({"category": "soup"}, "invalid_category"),
        ({"item_id": 5}, "validation_error"),
    ],
)
def test_fr18_update_item_validation(
    logged_in: TestClient, db: Session, latte: MenuItem, body: dict, expected_code: str
) -> None:
    response = logged_in.patch(f"/api/admin/menu-items/{latte.item_id}", json=body)
    assert response.status_code == 422
    assert code(response) == expected_code
    db.refresh(latte)
    assert latte.name == "Admin Test Latte" and latte.price == Decimal("3.40")


def test_fr18_update_unknown_item_404(logged_in: TestClient) -> None:
    response = logged_in.patch("/api/admin/menu-items/999999999", json={"price": "1.00"})
    assert response.status_code == 404
    assert code(response) == "item_not_found"


# --- UC-14 / client Q11: disable / enable -------------------------------------------------


def test_fr6_disabled_item_visible_but_cannot_be_added(
    logged_in: TestClient, db: Session, latte: MenuItem
) -> None:
    response = logged_in.post(f"/api/admin/menu-items/{latte.item_id}/disable", json={})
    assert response.status_code == 200
    assert response.json()["is_available"] is False
    customer = customer_client(db)
    detail = customer.get(f"/api/menu/items/{latte.item_id}")
    assert detail.status_code == 200 and detail.json()["is_available"] is False
    added = customer.post("/api/basket/items", json={"item_id": latte.item_id})
    assert added.status_code == 409
    assert code(added) == "item_unavailable"

    # Disabling twice is harmless; enabling makes it orderable again.
    assert (
        logged_in.post(f"/api/admin/menu-items/{latte.item_id}/disable", json={}).status_code == 200
    )
    enabled = logged_in.post(f"/api/admin/menu-items/{latte.item_id}/enable", json={})
    assert enabled.json()["is_available"] is True
    assert customer.post("/api/basket/items", json={"item_id": latte.item_id}).status_code == 200


def test_fr18_disable_unknown_item_404(logged_in: TestClient) -> None:
    response = logged_in.post("/api/admin/menu-items/999999999/disable", json={})
    assert response.status_code == 404


# --- UC-13 / FR19: delete with confirmation ----------------------------------------------


def test_fr19_delete_request_alone_deletes_nothing(
    logged_in: TestClient, db: Session, latte: MenuItem
) -> None:
    response = logged_in.post(f"/api/admin/menu-items/{latte.item_id}/delete-request", json={})
    assert response.status_code == 200
    body = response.json()
    assert body["item_id"] == latte.item_id and body["name"] == "Admin Test Latte"
    assert body["confirmation_token"]
    db.refresh(latte)
    assert not latte.is_deleted


def test_fr19_delete_without_confirmation_is_428(
    logged_in: TestClient, db: Session, latte: MenuItem
) -> None:
    for body in ({}, {"confirmation_token": None}, {"confirmation_token": "  "}):
        response = logged_in.request("DELETE", f"/api/admin/menu-items/{latte.item_id}", json=body)
        assert response.status_code == 428
        assert code(response) == "confirmation_required"
    db.refresh(latte)
    assert not latte.is_deleted


def test_fr19_delete_with_bad_confirmation_is_409(
    logged_in: TestClient, db: Session, latte: MenuItem, menu: Menu
) -> None:
    other = make_item(db, menu, name="Other Item")
    other_token = delete_token(logged_in, other)
    real = delete_token(logged_in, latte)
    body_part, signature = real.split(".")
    for token in ("garbage", other_token, f"{body_part}.{signature[:-2]}AA", f"x{real}"):
        response = logged_in.request(
            "DELETE",
            f"/api/admin/menu-items/{latte.item_id}",
            json={"confirmation_token": token},
        )
        assert response.status_code == 409, token
        assert code(response) == "confirmation_invalid"
    db.refresh(latte)
    assert not latte.is_deleted


def test_fr19_confirmation_expires_and_is_bound_to_manager(
    db: Session, manager: Manager, latte: MenuItem
) -> None:
    issued = AuthService(db).issue_delete_confirmation(manager, latte.item_id)
    later = AuthService(db, clock=lambda: utc_now() + timedelta(minutes=6))
    with pytest.raises(ConfirmationInvalid):
        later.verify_delete_confirmation(issued.token, manager, latte.item_id)
    someone_else = ManagerRepository(db).add("other-manager", PasswordHasher().hash("pw"))
    with pytest.raises(ConfirmationInvalid):
        AuthService(db).verify_delete_confirmation(issued.token, someone_else, latte.item_id)
    with pytest.raises(ConfirmationRequired):
        AuthService(db).verify_delete_confirmation(None, manager, latte.item_id)
    AuthService(db).verify_delete_confirmation(issued.token, manager, latte.item_id)


def test_fr19_confirmed_delete_hides_item_clears_baskets_keeps_orders(
    logged_in: TestClient, db: Session, latte: MenuItem, menu: Menu
) -> None:
    cookie = make_item(
        db, menu, name="Admin Test Cookie", price="1.10", category=MenuCategory.CAKES_PASTRIES
    )
    order = make_order(db, latte)
    customer = customer_client(db)
    customer.post("/api/basket/items", json={"item_id": latte.item_id, "quantity": 2})
    customer.post("/api/basket/items", json={"item_id": cookie.item_id})

    token = delete_token(logged_in, latte)
    response = logged_in.request(
        "DELETE", f"/api/admin/menu-items/{latte.item_id}", json={"confirmation_token": token}
    )
    assert response.status_code == 204, response.text

    db.refresh(latte)
    assert latte.is_deleted and latte.deleted_at is not None
    # Hidden from customers and from the admin list.
    assert customer.get(f"/api/menu/items/{latte.item_id}").status_code == 404
    admin_ids = {i["item_id"] for i in logged_in.get("/api/admin/menu-items").json()["items"]}
    assert latte.item_id not in admin_ids
    # Removed from the open basket, total recalculated (FR13).
    basket = customer.get("/api/basket").json()
    assert [line["item_id"] for line in basket["items"]] == [cookie.item_id]
    assert basket["total"] == "1.10"
    # Order history intact (Open question 12).
    line = db.scalar(select(OrderItem).where(OrderItem.order_id == order.order_id))
    assert line is not None and line.item_name == "Admin Test Latte"
    assert line.unit_price == Decimal("3.40")
    # Deleting again: the item no longer exists.
    again = logged_in.request(
        "DELETE", f"/api/admin/menu-items/{latte.item_id}", json={"confirmation_token": token}
    )
    assert again.status_code == 404


def test_fr19_existing_order_still_loads_after_item_deleted(
    logged_in: TestClient, db: Session, latte: MenuItem
) -> None:
    """UC-13: a soft-deleted item doesn't break loading an old order that contains it."""
    order = make_order(db, latte, quantity=2)
    token = delete_token(logged_in, latte)
    response = logged_in.request(
        "DELETE", f"/api/admin/menu-items/{latte.item_id}", json={"confirmation_token": token}
    )
    assert response.status_code == 204
    db.expire_all()

    loaded = OrderRepository(db).get(order.order_id)
    assert loaded is not None
    assert [(line.item_name, line.quantity, line.unit_price) for line in loaded.items] == [
        ("Admin Test Latte", 2, Decimal("3.40"))
    ]
    # The FK row is still there (soft delete), so the relationship resolves.
    assert loaded.items[0].menu_item.item_id == latte.item_id
    assert loaded.items[0].menu_item.is_deleted


def test_fr19_delete_request_for_unknown_item_404(logged_in: TestClient) -> None:
    response = logged_in.post("/api/admin/menu-items/999999999/delete-request", json={})
    assert response.status_code == 404
