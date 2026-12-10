"""The Alembic migration runs up and down cleanly and matches the ORM models (Phase 1)."""

from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import Engine, inspect

from app.models import Base
from tests.conftest import alembic_config

EXPECTED_TABLES = {
    "cafe_table",
    "customer_session",
    "menu",
    "menu_item",
    "basket",
    "basket_item",
    "customer_order",
    "order_item",
    "payment",
    "manager",
    "item_rating",
}


def test_migration_creates_every_table(db_engine: Engine) -> None:
    tables = set(inspect(db_engine).get_table_names())

    assert EXPECTED_TABLES <= tables


def test_migration_matches_orm_models(db_engine: Engine) -> None:
    with db_engine.connect() as connection:
        context = MigrationContext.configure(connection, opts={"compare_type": True})
        differences = compare_metadata(context, Base.metadata)

    assert differences == []


def test_migration_downgrades_to_base_and_upgrades_again(
    db_engine: Engine, test_database_url: str
) -> None:
    config = alembic_config(test_database_url)

    command.downgrade(config, "base")
    remaining = set(inspect(db_engine).get_table_names()) & EXPECTED_TABLES
    command.upgrade(config, "head")

    assert remaining == set()
    assert EXPECTED_TABLES <= set(inspect(db_engine).get_table_names())


def test_nfr8_payment_table_stores_no_card_data(db_engine: Engine) -> None:
    columns = {column["name"] for column in inspect(db_engine).get_columns("payment")}

    assert not any(word in name for name in columns for word in ("card", "pan", "cvc", "cvv"))
