"""Application entry point.

Run from the backend/ folder with:  uvicorn app.main:app --reload
Interactive API docs are then available at http://localhost:8000/docs
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import health
from app.core.config import get_settings


def create_app() -> FastAPI:
    settings = get_settings()

    app = FastAPI(title="Alfie's Café Ordering API", version="0.1.0")

    # Allows the React frontend (a different origin during development) to call the API
    # and send the customer session cookie.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(health.router)
    return app


app = create_app()
