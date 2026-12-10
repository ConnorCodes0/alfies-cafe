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
