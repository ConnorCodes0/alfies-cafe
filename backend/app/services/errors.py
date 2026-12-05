"""Domain errors raised by the service layer.

Each error carries a stable ``code`` and a customer-friendly ``message``. The presentation
layer (``app/api/errors.py``) turns them into HTTP responses; services never know about
HTTP status codes.
"""


class DomainError(Exception):
    code: str = "domain_error"
    message: str = "The request could not be completed."

    def __init__(self, message: str | None = None) -> None:
        if message is not None:
            self.message = message
        super().__init__(self.message)


class InvalidTableReference(DomainError):
    """The scanned QR reference doesn't match any table (FR1, diagrams/03, 07)."""

    code = "invalid_qr"
    message = "This QR code isn't recognised. Please scan the code on your table again."


class SessionRequired(DomainError):
    """No session token was sent with a request that needs one."""

    code = "session_required"
    message = "Please scan the QR code on your table to start ordering."


class SessionNotFound(DomainError):
    """The session cookie doesn't match any session."""

    code = "session_expired"
    message = "Your session has ended. Please scan the QR code on your table again."


class SessionExpired(DomainError):
    """The session is older than SESSION_EXPIRY_MINUTES."""

    code = "session_expired"
    message = "Your session has ended. Please scan the QR code on your table again."


class InvalidCategory(DomainError):
    code = "invalid_category"
    message = "That menu category doesn't exist."


class ItemNotFound(DomainError):
    code = "item_not_found"
    message = "That menu item could not be found."


class ItemUnavailable(DomainError):
    """FR6: unavailable items can't be added to the basket."""

    code = "item_unavailable"
    message = "Sorry, this item is currently unavailable."


class ItemNotInBasket(DomainError):
    code = "item_not_in_basket"
    message = "That item isn't in your basket."


class InvalidQuantity(DomainError):
    code = "quantity_out_of_range"
    message = "Quantity must be between 1 and 99."


# --- Admin area (Phase 3: FR18, FR19, NFR7, UC-11 to UC-14) ---


class AuthRequired(DomainError):
    """Check 1 (diagrams/09): no valid admin session - not logged in, expired or idle."""

    code = "auth_required"
    message = "Please log in to the admin area."


class InvalidCredentials(DomainError):
    """Login failed. Deliberately generic: it never says whether the username exists."""

    code = "invalid_credentials"
    message = "The username or password is incorrect."


class TooManyAttempts(DomainError):
    """Login rate limit reached (NFR7)."""

    code = "too_many_attempts"
    message = "Too many failed login attempts. Please wait and try again."

    def __init__(self, retry_after: int) -> None:
        super().__init__()
        self.retry_after = max(1, retry_after)


class Forbidden(DomainError):
    """Check 2 (diagrams/09): logged in, but the role may not perform this action."""

    code = "forbidden"
    message = "You don't have permission to do that."


class OriginNotAllowed(DomainError):
    """CSRF protection: a write came from a page on another origin."""

    code = "origin_not_allowed"
    message = "This request came from a site that isn't allowed."


class JsonRequired(DomainError):
    """CSRF protection: admin writes must be sent as JSON."""

    code = "json_required"
    message = "Admin requests must be sent as JSON."


class InvalidMenuItem(DomainError):
    """A required field is blank or a value is not allowed (UC-12)."""

    code = "invalid_menu_item"
    message = "Some of the menu item details are missing or not valid."


class InvalidPrice(DomainError):
    code = "invalid_price"
    message = "Price must be a number of pounds and pence, zero or more (e.g. 3.50)."


class ConfirmationRequired(DomainError):
    """FR19: a delete was sent without the confirmation step."""

    code = "confirmation_required"
    message = "Please confirm the deletion before the item is removed."


class ConfirmationInvalid(DomainError):
    """FR19: the confirmation token is wrong, expired, or for another item or manager."""

    code = "confirmation_invalid"
    message = "That deletion confirmation has expired or isn't valid. Please try again."
