"""Smoke tests for the API and its database connection."""

from collections.abc import Iterator

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.data.database import build_engine, get_db
from app.main import app


def test_health_ok_when_database_is_reachable(client: TestClient) -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


def test_health_503_when_database_is_unreachable(client: TestClient) -> None:
    # Nothing listens on port 1, so connecting always fails.
    engine = build_engine("postgresql+psycopg://nobody:secret@127.0.0.1:1/none")

    def unreachable_db() -> Iterator[Session]:
        with Session(engine) as db:
            yield db

    app.dependency_overrides[get_db] = unreachable_db
    response = client.get("/health")

    assert response.status_code == 503
    assert response.json() == {"detail": "Database unavailable"}
