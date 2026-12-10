"""Application entry point.

Run from the backend/ folder with:  uvicorn app.main:app --reload
Interactive API docs are then available at http://localhost:8000/docs
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import (
    admin,
    admin_orders,
    basket,
    checkout,
    health,
    menu,
    orders,
    payments,
    sessions,
)
from app.api.errors import register_error_handlers
from app.core.config import get_settings
from app.core.security_headers import SecurityHeadersMiddleware
from app.jobs.scheduler import start_scheduler


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Starts the POS retry / reconciliation job (Phase 5, NFR9) unless disabled."""
    scheduler = start_scheduler(get_settings())
    try:
        yield
    finally:
        if scheduler is not None:
            scheduler.shutdown(wait=False)


def create_app() -> FastAPI:
    settings = get_settings()

    app = FastAPI(title="Alfie's Café Ordering API", version="0.1.0", lifespan=lifespan)

    # Allows the React frontend (a different origin during development) to call the API
    # and send the customer session cookie.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Added last so it is outermost: headers go on every response, CORS ones included.
    app.add_middleware(SecurityHeadersMiddleware, settings=settings)

    register_error_handlers(app)
    app.include_router(health.router)
    app.include_router(sessions.router)
    app.include_router(menu.router)
    app.include_router(basket.router)
    app.include_router(checkout.router)
    app.include_router(orders.router)
    app.include_router(payments.router)
    app.include_router(admin.router)
    app.include_router(admin_orders.router)
    return app


app = create_app()
