"""Application entry point.

Run from the backend/ folder with:  uvicorn app.main:app --reload
Interactive API docs are then available at http://localhost:8000/docs
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import admin, basket, checkout, health, menu, orders, payments, sessions
from app.api.errors import register_error_handlers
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

    register_error_handlers(app)
    app.include_router(health.router)
    app.include_router(sessions.router)
    app.include_router(menu.router)
    app.include_router(basket.router)
    app.include_router(checkout.router)
    app.include_router(orders.router)
    app.include_router(payments.router)
    app.include_router(admin.router)
    return app


app = create_app()
