"""Declarative base shared by all ORM models."""

from datetime import UTC, datetime
from enum import Enum

from sqlalchemy import MetaData
from sqlalchemy.orm import DeclarativeBase

# Predictable constraint names make Alembic migrations (Step 2) and error messages clearer.
NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


def utc_now() -> datetime:
    """Timezone-aware current time, used as the default for created/started timestamps."""
    return datetime.now(UTC)


def allowed_values(column: str, enum_cls: type[Enum]) -> str:
    """Build a CHECK constraint expression such as: category IN ('Food', 'Drink')."""
    values = ", ".join(f"'{member.value}'" for member in enum_cls)
    return f"{column} IN ({values})"
