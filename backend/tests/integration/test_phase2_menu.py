"""Phase 2: browsing, searching and viewing the menu (FR3-FR9, UC-1, UC-3 to UC-5)."""

from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.data.repositories import MenuRepository
from app.models import Menu, MenuCategory, MenuItem
from app.services.errors import InvalidCategory, ItemNotFound
from app.services.menu import NO_MATCHES_MESSAGE, MenuService
from tests.integration.factories import first_or_new_menu, make_item


@pytest.fixture
def menu(db: Session) -> Menu:
    return first_or_new_menu(db)


@pytest.fixture
def items(db: Session, menu: Menu) -> dict[str, MenuItem]:
    """A small menu: two drinks, a breakfast, an unavailable cake and a deleted item."""
    result = {
        "latte": make_item(
            db, menu, name="Zz Oat Latte", price="3.60", description="Espresso and oat milk."
        ),
        "tea": make_item(
            db, menu, name="Zz Breakfast Tea", price="2.10", description="Strong black tea."
        ),
        "fry_up": make_item(
            db,
            menu,
            name="Zz Full English",
            price="9.50",
            category=MenuCategory.BREAKFAST,
            description="Eggs, bacon, sausage, beans and toast.",
        ),
        "cake": make_item(
            db,
            menu,
            name="Zz Lemon Drizzle",
            price="3.25",
            category=MenuCategory.CAKES_PASTRIES,
            is_available=False,
            description="Zesty sponge cake.",
        ),
        "gone": make_item(db, menu, name="Zz Retired Mocha", price="3.90"),
    }
    MenuRepository(db).soft_delete_item(result["gone"])
    result["latte"].average_rating = Decimal("4.5")
    result["tea"].average_rating = Decimal("3.0")
    db.flush()
    return result


def all_item_ids(body: dict) -> set[int]:
    return {item["item_id"] for group in body["categories"] for item in group["items"]}


# --- FR3 / FR6: browse ----------------------------------------------------------------------


def test_fr3_menu_grouped_by_category_with_availability(
    api: TestClient, items: dict[str, MenuItem]
) -> None:
    response = api.get("/api/menu")
    assert response.status_code == 200
    body = response.json()
    groups = {group["code"]: group for group in body["categories"]}
    assert groups["breakfast"]["label"] == "Breakfast"
    assert groups["cakes_pastries"]["label"] == "Cakes & Pastries"
    assert items["fry_up"].item_id in {i["item_id"] for i in groups["breakfast"]["items"]}
    drink_ids = {i["item_id"] for i in groups["drinks"]["items"]}
    assert {items["latte"].item_id, items["tea"].item_id} <= drink_ids
    # Category order follows the menu's category order.
    codes = [group["code"] for group in body["categories"]]
    assert codes == [c.value for c in MenuCategory if c.value in codes]
    assert body["result_count"] == len(all_item_ids(body))
    assert body["message"] is None


def test_fr6_unavailable_item_listed_and_marked(
    api: TestClient, items: dict[str, MenuItem]
) -> None:
    body = api.get("/api/menu").json()
    by_id = {i["item_id"]: i for g in body["categories"] for i in g["items"]}
    assert by_id[items["cake"].item_id]["is_available"] is False
    assert by_id[items["latte"].item_id]["is_available"] is True


def test_fr3_soft_deleted_items_hidden(api: TestClient, items: dict[str, MenuItem]) -> None:
    body = api.get("/api/menu").json()
    assert items["gone"].item_id not in all_item_ids(body)


def test_fr3_prices_are_two_decimal_strings(api: TestClient, items: dict[str, MenuItem]) -> None:
    body = api.get("/api/menu").json()
    by_id = {i["item_id"]: i for g in body["categories"] for i in g["items"]}
    assert by_id[items["tea"].item_id]["price"] == "2.10"
    assert by_id[items["latte"].item_id]["average_rating"] == "4.5"


# --- FR4 / FR5: item details -----------------------------------------------------------------


def test_fr4_item_details(api: TestClient, items: dict[str, MenuItem]) -> None:
    item = items["fry_up"]
    response = api.get(f"/api/menu/items/{item.item_id}")
    assert response.status_code == 200
    assert response.json() == {
        "item_id": item.item_id,
        "name": "Zz Full English",
        "description": "Eggs, bacon, sausage, beans and toast.",
        "price": "9.50",
        "image_url": "/images/menu/test.jpg",
        "category": "breakfast",
        "average_rating": None,
        "is_available": True,
    }


def test_fr5_item_details_include_average_rating(
    api: TestClient, items: dict[str, MenuItem]
) -> None:
    body = api.get(f"/api/menu/items/{items['latte'].item_id}").json()
    assert body["average_rating"] == "4.5"


def test_fr4_unknown_or_deleted_item_is_404(api: TestClient, items: dict[str, MenuItem]) -> None:
    for item_id in (items["gone"].item_id, 999_999_999):
        response = api.get(f"/api/menu/items/{item_id}")
        assert response.status_code == 404
        assert response.json()["detail"]["code"] == "item_not_found"


def test_fr4_service_raises_item_not_found(db: Session, items: dict[str, MenuItem]) -> None:
    with pytest.raises(ItemNotFound):
        MenuService(db).get_item_details(items["gone"].item_id)


# --- FR7 / FR8: search and filter ------------------------------------------------------------


def test_fr7_search_matches_name_case_insensitive(
    api: TestClient, items: dict[str, MenuItem]
) -> None:
    body = api.get("/api/menu", params={"q": "  oAt LaTTe "}).json()
    assert all_item_ids(body) == {items["latte"].item_id}
    assert body["result_count"] == 1
    assert body["message"] is None


def test_fr7_search_matches_description(api: TestClient, items: dict[str, MenuItem]) -> None:
    body = api.get("/api/menu", params={"q": "ZESTY"}).json()
    assert all_item_ids(body) == {items["cake"].item_id}


def test_fr7_filter_by_category(api: TestClient, items: dict[str, MenuItem]) -> None:
    body = api.get("/api/menu", params={"category": "breakfast"}).json()
    assert [group["code"] for group in body["categories"]] == ["breakfast"]
    assert items["fry_up"].item_id in all_item_ids(body)


def test_fr7_search_within_category(api: TestClient, items: dict[str, MenuItem]) -> None:
    # Every test item's name contains "zz"; the category keeps only the live drinks.
    body = api.get("/api/menu", params={"q": "zz", "category": "drinks"}).json()
    assert all_item_ids(body) == {items["latte"].item_id, items["tea"].item_id}


def test_fr7_search_does_not_return_deleted_items(
    api: TestClient, items: dict[str, MenuItem]
) -> None:
    body = api.get("/api/menu", params={"q": "Retired Mocha"}).json()
    assert body["categories"] == []


def test_fr7_invalid_category_is_422(api: TestClient, items: dict[str, MenuItem]) -> None:
    response = api.get("/api/menu", params={"category": "soup"})
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "invalid_category"


def test_fr7_service_rejects_invalid_category(db: Session) -> None:
    with pytest.raises(InvalidCategory):
        MenuService(db).search_items("tea", "soup")


def test_fr7_search_escapes_like_wildcards(api: TestClient, items: dict[str, MenuItem]) -> None:
    body = api.get("/api/menu", params={"q": "%"}).json()
    assert body["categories"] == []


def test_fr8_no_results_returns_empty_list_and_message(
    api: TestClient, items: dict[str, MenuItem]
) -> None:
    response = api.get("/api/menu", params={"q": "definitely-not-on-the-menu"})
    assert response.status_code == 200
    assert response.json() == {
        "menu_name": items["latte"].menu.menu_name,
        "categories": [],
        "result_count": 0,
        "message": NO_MATCHES_MESSAGE,
    }


def test_fr8_empty_category_returns_message(api: TestClient, items: dict[str, MenuItem]) -> None:
    body = api.get("/api/menu", params={"category": "merchandise", "q": "zz"}).json()
    assert body["categories"] == []
    assert body["message"] == NO_MATCHES_MESSAGE


def test_fr7_search_term_too_long_is_422(api: TestClient) -> None:
    response = api.get("/api/menu", params={"q": "x" * 101})
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "validation_error"


# --- FR9 (Could): popular items --------------------------------------------------------------


def test_fr9_popular_items_sorted_by_rating_available_only(
    api: TestClient, items: dict[str, MenuItem]
) -> None:
    response = api.get("/api/menu/popular", params={"limit": 20})
    assert response.status_code == 200
    ids = [item["item_id"] for item in response.json()["items"]]
    assert ids.index(items["latte"].item_id) < ids.index(items["tea"].item_id)
    assert ids.index(items["tea"].item_id) < ids.index(items["fry_up"].item_id)  # unrated last
    assert items["cake"].item_id not in ids  # unavailable
    assert items["gone"].item_id not in ids  # deleted


def test_fr9_popular_limit_validated(api: TestClient) -> None:
    assert api.get("/api/menu/popular", params={"limit": 0}).status_code == 422
    assert api.get("/api/menu/popular", params={"limit": 21}).status_code == 422
