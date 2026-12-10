"""Phase 2 test-and-verify step: cases the phase prompt requires that the implementation
tests did not already pin down exactly (FR3, FR6, FR10-FR13, session isolation, diagrams/07).
"""

from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import SESSION_COOKIE
from app.data.repositories import BasketRepository
from app.main import app
from app.models import CustomerSession, MenuCategory, MenuItem
from app.services.basket_checkout import BasketService
from app.services.errors import ItemNotInBasket, ItemUnavailable
from app.services.qr_table import CustomerSessionService
from tests.integration.factories import first_or_new_menu, make_item, make_table


def scan(client: TestClient, db: Session) -> TestClient:
    table = make_table(db)
    response = client.post("/api/sessions", json={"qr_reference": table.qr_reference})
    assert response.status_code == 201
    return client


def lines(body: dict) -> list[tuple[int, int, str]]:
    return [(line["item_id"], line["quantity"], line["subtotal"]) for line in body["items"]]


# --- FR3: every category is listed -------------------------------------------------------------


def test_fr3_menu_lists_every_category(api: TestClient, db: Session) -> None:
    menu = first_or_new_menu(db)
    for category in MenuCategory:
        make_item(db, menu, name=f"Verify {category.value}", category=category)
    body = api.get("/api/menu").json()
    assert [group["code"] for group in body["categories"]] == [c.value for c in MenuCategory]
    for group in body["categories"]:
        assert f"Verify {group['code']}" in {item["name"] for item in group["items"]}


def test_fr4_fr5_item_detail_fields_present(api: TestClient, db: Session) -> None:
    item = make_item(db, first_or_new_menu(db), name="Verify Detail", price="4.05")
    item.average_rating = Decimal("3.7")
    db.flush()
    body = api.get(f"/api/menu/items/{item.item_id}").json()
    assert body["name"] == "Verify Detail"
    assert body["image_url"] == "/images/menu/test.jpg"
    assert body["description"]
    assert body["price"] == "4.05"
    assert body["average_rating"] == "3.7"


# --- FR6: rejected add leaves a non-empty basket exactly as it was ------------------------------


def test_fr6_disabled_item_rejected_and_basket_unchanged(api: TestClient, db: Session) -> None:
    menu = first_or_new_menu(db)
    latte = make_item(db, menu, name="Verify Latte", price="3.40")
    scone = make_item(db, menu, name="Verify Scone", price="2.50", is_available=False)
    customer = scan(api, db)
    before = customer.post("/api/basket/items", json={"item_id": latte.item_id, "quantity": 2})
    before_body = before.json()

    response = customer.post("/api/basket/items", json={"item_id": scone.item_id})
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "item_unavailable"
    assert customer.get("/api/basket").json() == before_body


def test_fr6_service_disabled_item_rejected_and_lines_unchanged(db: Session) -> None:
    menu = first_or_new_menu(db)
    latte = make_item(db, menu, name="Verify Latte", price="3.40")
    scone = make_item(db, menu, name="Verify Scone", price="2.50", is_available=False)
    session = CustomerSessionService(db).start_session(make_table(db).qr_reference)
    service = BasketService(db)
    service.add_item(session, latte.item_id, 1)
    with pytest.raises(ItemUnavailable):
        service.add_item(session, scone.item_id, 1)
    basket = service.get_basket(session)
    assert [(line.item_id, line.quantity) for line in basket.get_items()] == [(latte.item_id, 1)]
    assert basket.total == Decimal("3.40")


# --- FR10-FR13: the full basket walk-through, totals checked with Decimal at every step ---------


def test_fr10_fr13_basket_walkthrough_totals_correct_after_every_step(
    api: TestClient, db: Session
) -> None:
    menu = first_or_new_menu(db)
    latte = make_item(db, menu, name="Verify Latte", price="3.45")
    cookie = make_item(
        db, menu, name="Verify Cookie", price="1.15", category=MenuCategory.CAKES_PASTRIES
    )
    customer = scan(api, db)
    basket_url = "/api/basket/items"

    def check(body: dict, expected_total: str) -> None:
        total = Decimal(body["total"])
        assert total == Decimal(expected_total)
        assert total == sum((Decimal(line["subtotal"]) for line in body["items"]), Decimal("0"))
        for line in body["items"]:
            assert Decimal(line["subtotal"]) == Decimal(line["unit_price"]) * line["quantity"]
        stored = BasketRepository(db).get_for_session(customer.cookies.get(SESSION_COOKIE))
        assert stored is not None and stored.total == Decimal(expected_total)

    # add
    body = customer.post(basket_url, json={"item_id": latte.item_id}).json()
    check(body, "3.45")
    # add the same item again: quantity merges into one line
    body = customer.post(basket_url, json={"item_id": latte.item_id, "quantity": 2}).json()
    assert lines(body) == [(latte.item_id, 3, "10.35")]
    check(body, "10.35")
    # add a second item
    body = customer.post(basket_url, json={"item_id": cookie.item_id, "quantity": 3}).json()
    check(body, "13.80")
    # update quantity
    body = customer.patch(f"{basket_url}/{cookie.item_id}", json={"quantity": 7}).json()
    check(body, "18.40")
    # quantity 0 and negative are rejected and change nothing
    for bad in (0, -1):
        rejected = customer.patch(f"{basket_url}/{cookie.item_id}", json={"quantity": bad})
        assert rejected.status_code == 422
        rejected = customer.post(basket_url, json={"item_id": latte.item_id, "quantity": bad})
        assert rejected.status_code == 422
    check(customer.get("/api/basket").json(), "18.40")
    # remove
    body = customer.delete(f"{basket_url}/{latte.item_id}").json()
    assert lines(body) == [(cookie.item_id, 7, "8.05")]
    check(body, "8.05")
    body = customer.delete(f"{basket_url}/{cookie.item_id}").json()
    assert body["is_empty"] is True
    check(body, "0.00")


# --- NFR9 / Q14: basket unchanged when the same session reconnects -----------------------------


def test_nfr9_reconnect_returns_identical_basket(api: TestClient, db: Session) -> None:
    menu = first_or_new_menu(db)
    latte = make_item(db, menu, name="Verify Latte", price="3.40")
    cookie = make_item(db, menu, name="Verify Cookie", price="1.10")
    customer = scan(api, db)
    customer.post("/api/basket/items", json={"item_id": latte.item_id, "quantity": 2})
    body = customer.post("/api/basket/items", json={"item_id": cookie.item_id}).json()
    token = customer.cookies.get(SESSION_COOKIE)
    db.expire_all()

    reconnected = TestClient(app)
    reconnected.cookies.set(SESSION_COOKIE, token, path="/api")
    assert reconnected.get("/api/sessions/current").status_code == 200
    assert reconnected.get("/api/basket").json() == body


# --- Session isolation ----------------------------------------------------------------------------


def test_session_isolation_cannot_read_or_modify_other_basket(api: TestClient, db: Session) -> None:
    menu = first_or_new_menu(db)
    latte = make_item(db, menu, name="Verify Latte", price="3.40")
    session_a = scan(api, db)
    a_body = session_a.post("/api/basket/items", json={"item_id": latte.item_id, "quantity": 2})
    a_body = a_body.json()
    session_b = scan(TestClient(app), db)
    assert session_b.cookies.get(SESSION_COOKIE) != session_a.cookies.get(SESSION_COOKIE)

    # B can't see A's basket ...
    b_view = session_b.get("/api/basket").json()
    assert b_view["is_empty"] is True and b_view["basket_id"] != a_body["basket_id"]
    # ... and can't change or remove A's line (it isn't in B's basket).
    patched = session_b.patch(f"/api/basket/items/{latte.item_id}", json={"quantity": 9})
    assert patched.status_code == 404
    assert patched.json()["detail"]["code"] == "item_not_in_basket"
    deleted = session_b.delete(f"/api/basket/items/{latte.item_id}")
    assert deleted.status_code == 404
    # B adding the same item only affects B's basket.
    b_body = session_b.post("/api/basket/items", json={"item_id": latte.item_id}).json()
    assert lines(b_body) == [(latte.item_id, 1, "3.40")]

    assert session_a.get("/api/basket").json() == a_body


def test_session_isolation_service_layer(db: Session) -> None:
    latte = make_item(db, first_or_new_menu(db), name="Verify Latte", price="3.40")
    sessions = CustomerSessionService(db)
    session_a = sessions.start_session(make_table(db).qr_reference)
    session_b = sessions.start_session(make_table(db).qr_reference)
    service = BasketService(db)
    service.add_item(session_a, latte.item_id, 2)
    with pytest.raises(ItemNotInBasket):
        service.update_quantity(session_b, latte.item_id, 5)
    with pytest.raises(ItemNotInBasket):
        service.remove_item(session_b, latte.item_id)
    basket_a = service.get_basket(session_a)
    assert [(line.item_id, line.quantity) for line in basket_a.get_items()] == [(latte.item_id, 2)]
    assert service.get_basket(session_b).is_empty()


# --- diagrams/07 branches ----------------------------------------------------------------------


def test_d07_invalid_table_branch_shows_qr_error_and_creates_no_session(
    api: TestClient, db: Session
) -> None:
    count = select(func.count()).select_from(CustomerSession)
    before = db.scalar(count)
    response = api.post("/api/sessions", json={"qr_reference": "verify-unknown"})
    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "invalid_qr"
    assert db.scalar(count) == before
    # No session, so the basket can't be used.
    assert api.get("/api/basket").status_code == 401


def test_d07_item_unavailable_branch_rejects_with_message(api: TestClient, db: Session) -> None:
    menu = first_or_new_menu(db)
    scone: MenuItem = make_item(db, menu, name="Verify Scone", is_available=False)
    customer = scan(api, db)
    listed = customer.get("/api/menu").json()
    by_name = {i["name"]: i for g in listed["categories"] for i in g["items"]}
    assert by_name["Verify Scone"]["is_available"] is False  # getItems returns availability
    response = customer.post("/api/basket/items", json={"item_id": scone.item_id})
    assert response.status_code == 409
    assert response.json()["detail"]["message"] == "Sorry, this item is currently unavailable."
