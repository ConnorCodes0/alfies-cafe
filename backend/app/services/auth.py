"""Authentication and authorisation service (NFR7, FR18, FR19, UC-11 to UC-14).

Every admin route depends on this module; no auth logic lives in the routes. It follows
the two checks in ``diagrams/09``:

1. **Authenticate** - ``login`` verifies the credentials (Argon2) and opens a server-side
   session; ``get_manager_for_token`` checks that session on every request (401).
2. **Authorise** - ``authorise(manager, action)`` checks the manager's role against the
   permission policy for that one action (403).

It also issues and checks the signed confirmation token for the two-step delete (FR19).
Decisions: BUILD_PLAN.md Open questions 12, 13 and 16.
"""

import base64
import hashlib
import hmac
import json
import secrets
import threading
import time
from collections import deque
from collections.abc import Callable, Collection, Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta
from functools import cache

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.data.repositories import AdminSessionRepository, ManagerRepository
from app.models import AdminAction, Manager, ManagerRole
from app.models.base import utc_now
from app.services.errors import (
    AuthRequired,
    ConfirmationInvalid,
    ConfirmationRequired,
    Forbidden,
    InvalidCredentials,
    TooManyAttempts,
)

# Which roles may perform each admin action. Today both roles may do every menu action
# (Open question 16); an action missing from this table is refused for everyone.
PermissionPolicy = Mapping[str, Collection[str]]
_ALL_ROLES = frozenset({ManagerRole.MANAGER.value, ManagerRole.ADMIN.value})
DEFAULT_POLICY: PermissionPolicy = {action.value: _ALL_ROLES for action in AdminAction}

DELETE_PURPOSE = "menu.delete"

_hasher = PasswordHasher()


@cache
def _dummy_hash() -> str:
    """A real Argon2 hash to verify against when the username doesn't exist, so a login
    for an unknown user takes as long as one for a known user (no username probing)."""
    return _hasher.hash(secrets.token_urlsafe(16))


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


class LoginRateLimiter:
    """In-process failure counter keyed on (username, client IP): ``max_failures`` failures
    within ``window_seconds`` blocks further attempts until the oldest failure ages out.

    Single-process only and reset on restart (noted for Phase 9)."""

    def __init__(
        self,
        max_failures: int,
        window_seconds: int,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.max_failures = max_failures
        self.window_seconds = window_seconds
        self.clock = clock
        self._failures: dict[tuple[str, str], deque[float]] = {}
        self._lock = threading.Lock()

    @staticmethod
    def _key(username: str, client_ip: str) -> tuple[str, str]:
        return (username.strip().lower(), client_ip)

    def _prune(self, key: tuple[str, str], now: float) -> deque[float]:
        failures = self._failures.get(key, deque())
        while failures and failures[0] <= now - self.window_seconds:
            failures.popleft()
        if failures:
            self._failures[key] = failures
        else:
            self._failures.pop(key, None)
        return failures

    def check(self, username: str, client_ip: str) -> None:
        """Raise ``TooManyAttempts`` if this username+IP is currently blocked."""
        with self._lock:
            now = self.clock()
            failures = self._prune(self._key(username, client_ip), now)
            if len(failures) >= self.max_failures:
                retry_after = int(failures[0] + self.window_seconds - now) + 1
                raise TooManyAttempts(retry_after)

    def record_failure(self, username: str, client_ip: str) -> None:
        with self._lock:
            key = self._key(username, client_ip)
            failures = self._prune(key, self.clock())
            failures.append(self.clock())
            self._failures[key] = failures

    def reset(self, username: str, client_ip: str) -> None:
        with self._lock:
            self._failures.pop(self._key(username, client_ip), None)

    def clear(self) -> None:
        with self._lock:
            self._failures.clear()


@cache
def get_login_rate_limiter() -> LoginRateLimiter:
    settings = get_settings()
    return LoginRateLimiter(
        settings.admin_login_max_failures, settings.admin_login_window_minutes * 60
    )


@dataclass
class LoginResult:
    manager: Manager
    # The raw session token, for the cookie only. Never stored or logged.
    token: str
    expires_at: datetime


@dataclass
class DeleteConfirmation:
    token: str
    item_id: int
    expires_at: datetime


class AuthService:
    def __init__(
        self,
        db: Session,
        *,
        settings: Settings | None = None,
        rate_limiter: LoginRateLimiter | None = None,
        policy: PermissionPolicy | None = None,
        clock: Callable[[], datetime] = utc_now,
    ) -> None:
        self.db = db
        self.settings = settings or get_settings()
        self.rate_limiter = rate_limiter or get_login_rate_limiter()
        self.policy = DEFAULT_POLICY if policy is None else policy
        self.clock = clock
        self.managers = ManagerRepository(db)
        self.sessions = AdminSessionRepository(db)

    # --- Check 1: authenticate ------------------------------------------------------

    def login(self, username: str, password: str, client_ip: str) -> LoginResult:
        """``Manager.authenticate()`` (UC-11): verify the credentials and open a session.

        Rate limited per username+IP (429). The error never says which part was wrong.
        """
        username = username.strip()
        self.rate_limiter.check(username, client_ip)
        manager = self.managers.get_by_username(username) if username else None
        if manager is None or not self._verify_password(manager, password):
            self.rate_limiter.record_failure(username, client_ip)
            raise InvalidCredentials()
        self.rate_limiter.reset(username, client_ip)

        now = self.clock()
        self.sessions.delete_expired(now)
        token = secrets.token_urlsafe(32)
        expires_at = now + timedelta(hours=self.settings.admin_session_hours)
        self.sessions.add(manager, hash_token(token), expires_at=expires_at)
        self.db.commit()
        return LoginResult(manager=manager, token=token, expires_at=expires_at)

    def _verify_password(self, manager: Manager | None, password: str) -> bool:
        stored = manager.credential_hash if manager is not None else _dummy_hash()
        try:
            _hasher.verify(stored, password)
        except (VerificationError, InvalidHashError):
            return False
        if manager is None:
            return False
        if _hasher.check_needs_rehash(stored):
            manager.credential_hash = _hasher.hash(password)
        return True

    def get_manager_for_token(self, token: str | None) -> Manager:
        """Check 1 on every admin request: the session must exist, be inside its absolute
        lifetime and have been used within the idle limit. Otherwise 401."""
        if not token:
            raise AuthRequired()
        session = self.sessions.get(hash_token(token))
        if session is None:
            raise AuthRequired()
        now = self.clock()
        idle_limit = timedelta(minutes=self.settings.admin_idle_minutes)
        if now >= session.expires_at or now - session.last_seen_at >= idle_limit:
            self.sessions.delete(session)
            self.db.commit()
            raise AuthRequired("Your admin session has ended. Please log in again.")
        session.last_seen_at = now
        manager = session.manager
        self.db.commit()
        return manager

    def logout(self, token: str | None) -> None:
        """Delete the session row so the cookie can never be used again. Safe to repeat."""
        if not token:
            return
        session = self.sessions.get(hash_token(token))
        if session is not None:
            self.sessions.delete(session)
            self.db.commit()

    # --- Check 2: authorise ---------------------------------------------------------

    def authorise(self, manager: Manager, action: AdminAction | str) -> None:
        """``Manager.isAuthorised(action)`` (diagrams/09): 403 if the role may not do it."""
        if not manager.is_authorised(str(action), self.policy):
            raise Forbidden()

    # --- FR19: delete confirmation --------------------------------------------------

    def issue_delete_confirmation(self, manager: Manager, item_id: int) -> DeleteConfirmation:
        """Step 1 of the two-step delete (UC-13): a short-lived token, signed with
        SECRET_KEY, bound to this item and this manager. Nothing is changed yet."""
        expires_at = self.clock() + timedelta(
            seconds=self.settings.admin_delete_confirmation_seconds
        )
        payload = {
            "purpose": DELETE_PURPOSE,
            "item_id": item_id,
            "manager_id": manager.manager_id,
            "exp": int(expires_at.timestamp()),
            "nonce": secrets.token_hex(8),
        }
        body = _b64encode(json.dumps(payload, separators=(",", ":"), sort_keys=True).encode())
        token = f"{body}.{self._sign(body)}"
        return DeleteConfirmation(token=token, item_id=item_id, expires_at=expires_at)

    def verify_delete_confirmation(self, token: str | None, manager: Manager, item_id: int) -> None:
        """Step 2: 428 ``confirmation_required`` without a token; 409
        ``confirmation_invalid`` if it is forged, expired, or for another item/manager."""
        if not token or not token.strip():
            raise ConfirmationRequired()
        try:
            body, signature = token.strip().split(".", 1)
        except ValueError as exc:
            raise ConfirmationInvalid() from exc
        if not hmac.compare_digest(signature, self._sign(body)):
            raise ConfirmationInvalid()
        try:
            payload = json.loads(_b64decode(body))
        except (ValueError, UnicodeDecodeError) as exc:
            raise ConfirmationInvalid() from exc
        if (
            not isinstance(payload, dict)
            or payload.get("purpose") != DELETE_PURPOSE
            or payload.get("item_id") != item_id
            or payload.get("manager_id") != manager.manager_id
            or not isinstance(payload.get("exp"), int)
            or self.clock().timestamp() >= payload["exp"]
        ):
            raise ConfirmationInvalid()

    def _sign(self, body: str) -> str:
        key = self.settings.secret_key.encode("utf-8")
        digest = hmac.new(key, f"{DELETE_PURPOSE}:{body}".encode(), hashlib.sha256).digest()
        return _b64encode(digest)


def _b64encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64decode(data: str) -> bytes:
    return base64.urlsafe_b64decode(data + "=" * (-len(data) % 4))
