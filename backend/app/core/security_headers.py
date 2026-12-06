"""Security headers on every API response (Phase 9 security pass, NFR7, NFR8).

The API only returns JSON, so the Content-Security-Policy is locked down completely,
except on the interactive docs pages (Swagger UI / ReDoc load scripts from a CDN).
HSTS is only sent when ``HSTS_ENABLED=true`` (the app is behind HTTPS in production).
Admin responses are never cached (they can contain order data).
"""

from collections.abc import Awaitable, Callable

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response
from starlette.types import ASGIApp

from app.core.config import Settings

DOCS_PATHS = ("/docs", "/redoc", "/openapi.json")

BASE_HEADERS: dict[str, str] = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=()",
    "Cross-Origin-Opener-Policy": "same-origin",
}
API_CSP = "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    def __init__(self, app: ASGIApp, settings: Settings) -> None:
        super().__init__(app)
        self.hsts = (
            f"max-age={settings.hsts_max_age_seconds}; includeSubDomains"
            if settings.hsts_enabled
            else None
        )

    async def dispatch(
        self, request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        response = await call_next(request)
        for name, value in BASE_HEADERS.items():
            response.headers.setdefault(name, value)
        path = request.url.path
        if not path.startswith(DOCS_PATHS):
            response.headers.setdefault("Content-Security-Policy", API_CSP)
        if path.startswith("/api/admin"):
            response.headers["Cache-Control"] = "no-store"
        if self.hsts:
            response.headers.setdefault("Strict-Transport-Security", self.hsts)
        return response
