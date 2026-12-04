"""Declarative base shared by all ORM models."""

from datetime import UTC, datetime
from enum import Enum

from sqlalchemy import Identity, MetaData
from sqlalchemy.orm import DeclarativeBase

# Predictable constraint names make Alembic migrations and error messages clearer.
NAMING_CONVENTION = {
    "ix": "ix_%(table_name)s_%(column_0_N_name)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


def identity_key() -> Identity:
    """``INTEGER GENERATED ALWAYS AS IDENTITY`` for surrogate primary keys."""
    return Identity(always=True)


def utc_now() -> datetime:
    """Timezone-aware current time, used as the Python-side default for timestamps."""
    return datetime.now(UTC)


def allowed_values(column: str, enum_cls: type[Enum]) -> str:
    """Build a CHECK constraint expression such as: category IN ('breakfast', 'lunch')."""
    values = ", ".join(f"'{member.value}'" for member in enum_cls)
    return f"{column} IN ({values})"
