"""Phase 2: the basket (FR6, FR10-FR13, UC-6 to UC-8, NFR9, diagrams/07)."""

from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.data.repositories import BasketRepository, MenuRepository
from app.main import app
from app.models import CustomerSession, Menu, MenuCategory, MenuItem
from app.services.basket_checkout import BasketService
from app.services.errors import InvalidQuantity, ItemNotFound, ItemNotInBasket, ItemUnavailable
from app.services.qr_table import CustomerSessionService
from tests.integration.factories import first_or_new_menu, make_item, make_table


@pytest.fixture
def menu(db: Session) -> Menu:
    return first_or_new_menu(db)


@pytest.fixture
def latte(db: Session, menu: Menu) -> MenuItem:
    return make_item(db, menu, name="Latte", price="3.40")


@pytest.fixture
def cookie(db: Session, menu: Menu) -> MenuItem:
    return make_item(db, menu, name="Cookie", price="1.10", category=MenuCategory.CAKES_PASTRIES)


@pytest.fixture
def sold_out(db: Session, menu: Menu) -> MenuItem:
    return make_item(db, menu, name="Scone", price="2.50", is_available=False)


@pytest.fixture
def session(db: Session) -> CustomerSession:
    return CustomerSessionService(db).start_session(make_table(db).qr_reference)


@pytest.fixture
def customer(api: TestClient, db: Session) -> TestClient:
    """An API client that has scanned a valid table QR code."""
    table = make_table(db)
    assert api.post("/api/sessions", json={"qr_reference": table.qr_reference}).status_code == 201
    return api


def line_for(body: dict, item: MenuItem) -> dict:
    return next(line for line in body["items"] if line["item_id"] == item.item_id)


# --- service layer -----------------------------------------------------------------------


def test_fr6_service_rejects_unavailable_item(
    db: Session, session: CustomerSession, sold_out: MenuItem
) -> None:
    with pytest.raises(ItemUnavailable):
        BasketService(db).add_item(session, sold_out.item_id, 1)
    assert BasketService(db).get_basket(session).is_empty()


def test_fr10_service_add_and_remove(
    db: Session, session: CustomerSession, latte: MenuItem
) -> None:
    service = BasketService(db)
    basket = service.add_item(session, latte.item_id, 2)
    assert [(line.item_id, line.quantity) for line in basket.get_items()] == [(latte.item_id, 2)]
    basket = service.remove_item(session, latte.item_id)
    assert basket.is_empty()
    assert basket.total == Decimal("0.00")


def test_fr10_service_unknown_item(db: Session, session: CustomerSession) -> None:
    with pytest.raises(ItemNotFound):
        BasketService(db).add_item(session, 999_999_999, 1)
    with pytest.raises(ItemNotInBasket):
        BasketService(db).remove_item(session, 999_999_999)


@pytest.mark.parametrize("quantity", [0, -1, 100, True])
def test_fr11_service_rejects_quantity_out_of_range(
    db: Session, session: CustomerSession, latte: MenuItem, quantity: int
) -> None:
    with pytest.raises(InvalidQuantity):
        BasketService(db).add_item(session, latte.item_id, quantity)


def test_fr13_recalculate_uses_decimal_and_saves_total(
    db: Session, session: CustomerSession, latte: MenuItem, cookie: MenuItem
) -> None:
    service = BasketService(db)
    service.add_item(session, latte.item_id, 3)
    basket = service.add_item(session, cookie.item_id, 1)
    assert basket.total == Decimal("11.30")
    assert isinstance(basket.total, Decimal)
    stored = BasketRepository(db).get_for_session(session.session_id)
    assert stored is not None and stored.total == Decimal("11.30")


def test_fr13_recalculate_refreshes_price_and_drops_deleted_items(
    db: Session, session: CustomerSession, latte: MenuItem, cookie: MenuItem
) -> None:
    service = BasketService(db)
    service.add_item(session, latte.item_id, 2)
    service.add_item(session, cookie.item_id, 1)
    latte.price = Decimal("3.50")
    MenuRepository(db).soft_delete_item(cookie)
    basket = service.get_basket(session)
    assert [line.item_id for line in basket.get_items()] == [latte.item_id]
    assert basket.get_items()[0].unit_price == Decimal("3.50")
    assert basket.total == Decimal("7.00")


# --- API: add / update / remove ------------------------------------------------------------


def test_fr10_add_item_to_basket(customer: TestClient, latte: MenuItem) -> None:
    response = customer.post("/api/basket/items", json={"item_id": latte.item_id})
    assert response.status_code == 200
    body = response.json()
    assert line_for(body, latte)["quantity"] == 1  # default quantity
    assert body["total"] == "3.40"
    assert body["is_empty"] is False


def test_fr10_add_same_item_twice_adds_to_quantity(customer: TestClient, latte: MenuItem) -> None:
    customer.post("/api/basket/items", json={"item_id": latte.item_id, "quantity": 2})
    body = customer.post("/api/basket/items", json={"item_id": latte.item_id, "quantity": 3}).json()
    assert len(body["items"]) == 1
    assert line_for(body, latte)["quantity"] == 5
    assert body["total"] == "17.00"


def test_fr11_add_caps_quantity_at_99(customer: TestClient, latte: MenuItem) -> None:
    customer.post("/api/basket/items", json={"item_id": latte.item_id, "quantity": 98})
    body = customer.post("/api/basket/items", json={"item_id": latte.item_id, "quantity": 5}).json()
    assert line_for(body, latte)["quantity"] == 99


def test_fr10_remove_item_from_basket(
    customer: TestClient, latte: MenuItem, cookie: MenuItem
) -> None:
    customer.post("/api/basket/items", json={"item_id": latte.item_id, "quantity": 2})
    customer.post("/api/basket/items", json={"item_id": cookie.item_id})
    response = customer.delete(f"/api/basket/items/{latte.item_id}")
    assert response.status_code == 200
    body = response.json()
    assert [line["item_id"] for line in body["items"]] == [cookie.item_id]
    assert body["total"] == "1.10"


def test_fr10_remove_item_not_in_basket_is_404(customer: TestClient, latte: MenuItem) -> None:
    response = customer.delete(f"/api/basket/items/{latte.item_id}")
    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "item_not_in_basket"


def test_fr11_update_quantity(customer: TestClient, latte: MenuItem) -> None:
    customer.post("/api/basket/items", json={"item_id": latte.item_id})
    response = customer.patch(f"/api/basket/items/{latte.item_id}", json={"quantity": 4})
    assert response.status_code == 200
    body = response.json()
    assert line_for(body, latte)["quantity"] == 4
    assert line_for(body, latte)["subtotal"] == "13.60"
    assert body["total"] == "13.60"


@pytest.mark.parametrize("quantity", [0, -2, 100])
def test_fr11_update_quantity_out_of_range_is_422(
    customer: TestClient, latte: MenuItem, quantity: int
) -> None:
    customer.post("/api/basket/items", json={"item_id": latte.item_id, "quantity": 2})
    response = customer.patch(f"/api/basket/items/{latte.item_id}", json={"quantity": quantity})
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "quantity_out_of_range"
    assert line_for(customer.get("/api/basket").json(), latte)["quantity"] == 2


def test_fr11_add_quantity_out_of_range_is_422(customer: TestClient, latte: MenuItem) -> None:
    response = customer.post("/api/basket/items", json={"item_id": latte.item_id, "quantity": 0})
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "quantity_out_of_range"


def test_fr11_update_item_not_in_basket_is_404(customer: TestClient, latte: MenuItem) -> None:
    response = customer.patch(f"/api/basket/items/{latte.item_id}", json={"quantity": 2})
    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "item_not_in_basket"


def test_fr10_add_unknown_item_is_404(customer: TestClient) -> None:
    response = customer.post("/api/basket/items", json={"item_id": 999_999_999})
    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "item_not_found"


# --- FR6: availability ---------------------------------------------------------------------


def test_fr6_unavailable_item_cannot_be_added(customer: TestClient, sold_out: MenuItem) -> None:
    response = customer.post("/api/basket/items", json={"item_id": sold_out.item_id})
    assert response.status_code == 409
    assert response.json()["detail"] == {
        "code": "item_unavailable",
        "message": "Sorry, this item is currently unavailable.",
    }
    assert customer.get("/api/basket").json()["is_empty"] is True


def test_fr6_item_made_unavailable_stays_in_basket_marked(
    customer: TestClient, db: Session, latte: MenuItem
) -> None:
    customer.post("/api/basket/items", json={"item_id": latte.item_id, "quantity": 2})
    latte.set_availability(False)
    db.flush()
    body = customer.get("/api/basket").json()
    assert line_for(body, latte)["is_available"] is False
    # It can't be added again or increased, but can be reduced or removed.
    assert customer.post("/api/basket/items", json={"item_id": latte.item_id}).status_code == 409
    increase = customer.patch(f"/api/basket/items/{latte.item_id}", json={"quantity": 3})
    assert increase.status_code == 409
    decrease = customer.patch(f"/api/basket/items/{latte.item_id}", json={"quantity": 1})
    assert decrease.status_code == 200
    assert customer.delete(f"/api/basket/items/{latte.item_id}").status_code == 200


# --- FR12 / FR13: basket contents and totals -----------------------------------------------


def test_fr12_basket_shows_name_price_quantity_subtotal_and_total(
    customer: TestClient, latte: MenuItem, cookie: MenuItem
) -> None:
    customer.post("/api/basket/items", json={"item_id": latte.item_id, "quantity": 2})
    customer.post("/api/basket/items", json={"item_id": cookie.item_id, "quantity": 3})
    response = customer.get("/api/basket")
    assert response.status_code == 200
    body = response.json()
    assert body["items"] == [
        {
            "item_id": latte.item_id,
            "name": "Latte",
            "unit_price": "3.40",
            "quantity": 2,
            "subtotal": "6.80",
            "is_available": True,
        },
        {
            "item_id": cookie.item_id,
            "name": "Cookie",
            "unit_price": "1.10",
            "quantity": 3,
            "subtotal": "3.30",
            "is_available": True,
        },
    ]
    assert body["total"] == "10.10"
    assert body["item_count"] == 5
    assert body["is_empty"] is False


def test_fr13_total_recalculates_on_every_change(
    customer: TestClient, latte: MenuItem, cookie: MenuItem
) -> None:
    totals = [
        customer.post("/api/basket/items", json={"item_id": latte.item_id}).json()["total"],
        customer.post("/api/basket/items", json={"item_id": cookie.item_id}).json()["total"],
        customer.patch(f"/api/basket/items/{cookie.item_id}", json={"quantity": 10}).json()[
            "total"
        ],
        customer.delete(f"/api/basket/items/{latte.item_id}").json()["total"],
    ]
    assert totals == ["3.40", "4.50", "14.40", "11.00"]


def test_fr13_total_has_no_float_drift(customer: TestClient, db: Session, menu: Menu) -> None:
    dime = make_item(db, menu, name="Sugar sachet", price="0.10")
    fifth = make_item(db, menu, name="Sauce pot", price="0.20")
    customer.post("/api/basket/items", json={"item_id": dime.item_id, "quantity": 21})
    body = customer.post("/api/basket/items", json={"item_id": fifth.item_id}).json()
    assert body["total"] == "2.30"


def test_fr13_price_change_reflected_in_basket(
    customer: TestClient, db: Session, latte: MenuItem
) -> None:
    customer.post("/api/basket/items", json={"item_id": latte.item_id, "quantity": 2})
    latte.price = Decimal("3.75")
    db.flush()
    body = customer.get("/api/basket").json()
    assert line_for(body, latte)["unit_price"] == "3.75"
    assert body["total"] == "7.50"


def test_fr13_deleted_item_removed_from_basket(
    customer: TestClient, db: Session, latte: MenuItem, cookie: MenuItem
) -> None:
    customer.post("/api/basket/items", json={"item_id": latte.item_id})
    customer.post("/api/basket/items", json={"item_id": cookie.item_id})
    MenuRepository(db).soft_delete_item(latte)
    body = customer.get("/api/basket").json()
    assert [line["item_id"] for line in body["items"]] == [cookie.item_id]
    assert body["total"] == "1.10"


def test_fr12_new_session_has_empty_basket(customer: TestClient) -> None:
    body = customer.get("/api/basket").json()
    assert body["items"] == []
    assert body["total"] == "0.00"
    assert body["item_count"] == 0
    assert body["is_empty"] is True


# --- Session handling and persistence (NFR9, client Q14) --------------------------------------


def test_basket_requires_session(api: TestClient, latte: MenuItem) -> None:
    for response in (
        api.get("/api/basket"),
        api.post("/api/basket/items", json={"item_id": latte.item_id}),
        api.patch(f"/api/basket/items/{latte.item_id}", json={"quantity": 2}),
        api.delete(f"/api/basket/items/{latte.item_id}"),
    ):
        assert response.status_code == 401
        assert response.json()["detail"]["code"] == "session_required"


def test_nfr9_basket_survives_lost_connection(
    customer: TestClient, latte: MenuItem, db: Session
) -> None:
    """A new client (e.g. after a reload or dropped connection) with the same cookie gets
    the same basket back."""
    customer.post("/api/basket/items", json={"item_id": latte.item_id, "quantity": 2})
    token = customer.cookies.get("alfies_session")
    db.expire_all()  # nothing is kept in memory between requests

    reconnected = TestClient(app)
    reconnected.cookies.set("alfies_session", token, path="/api")
    body = reconnected.get("/api/basket").json()
    assert line_for(body, latte)["quantity"] == 2
    assert body["total"] == "6.80"


def test_nfr9_rescan_same_table_keeps_basket(api: TestClient, db: Session, latte: MenuItem) -> None:
    table = make_table(db)
    api.post("/api/sessions", json={"qr_reference": table.qr_reference})
    api.post("/api/basket/items", json={"item_id": latte.item_id})
    assert api.post("/api/sessions", json={"qr_reference": table.qr_reference}).status_code == 200
    assert line_for(api.get("/api/basket").json(), latte)["quantity"] == 1


def test_baskets_are_separate_per_session(api: TestClient, db: Session, latte: MenuItem) -> None:
    table_a, table_b = make_table(db), make_table(db)
    api.post("/api/sessions", json={"qr_reference": table_a.qr_reference})
    api.post("/api/basket/items", json={"item_id": latte.item_id})
    api.post("/api/sessions", json={"qr_reference": table_b.qr_reference})
    assert api.get("/api/basket").json()["is_empty"] is True


# --- diagrams/07 order of calls ---------------------------------------------------------------


def test_d07_scan_browse_add_flow(api: TestClient, db: Session, latte: MenuItem) -> None:
    """startSession -> validateReference -> menu -> addItem -> isAvailable -> recalculate."""
    table = make_table(db)
    assert api.post("/api/sessions", json={"qr_reference": table.qr_reference}).status_code == 201
    menu = api.get("/api/menu").json()
    item = next(i for g in menu["categories"] for i in g["items"] if i["name"] == "Latte")
    assert item["is_available"] is True
    body = api.post("/api/basket/items", json={"item_id": item["item_id"], "quantity": 2}).json()
    assert body["total"] == "6.80"
