"""Shared fixtures. Tests use the separate test database, never the development one."""

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.data.database import build_engine, get_db
from app.main import app


@pytest.fixture(scope="session")
def db_engine() -> Iterator[Engine]:
    engine = build_engine(get_settings().test_database_url)
    yield engine
    engine.dispose()


@pytest.fixture
def client(db_engine: Engine) -> Iterator[TestClient]:
    def override_get_db() -> Iterator[Session]:
        with Session(db_engine) as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db
    yield TestClient(app)
    app.dependency_overrides.clear()
