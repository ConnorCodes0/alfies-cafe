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

    def extra(self) -> dict[str, object]:
        """Extra JSON fields for the error body (never personal data, NFR12)."""
        return {}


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


class UploadRequired(DomainError):
    """CSRF protection for the image upload: multipart/form-data from the admin app
    (with its ``X-Requested-With`` header, which a cross-site form can't send)."""

    code = "upload_required"
    message = "Images must be uploaded from the admin page as a file."


# --- Menu item images (FR18, UC-12/13) ---


class ImageTooLarge(DomainError):
    code = "image_too_large"
    message = "That image is too large."


class UnsupportedImageType(DomainError):
    code = "unsupported_image_type"
    message = "Only JPEG, PNG and WebP images can be uploaded."


class InvalidImage(DomainError):
    code = "invalid_image"
    message = "That file isn't a valid image, or it's damaged. Please choose another."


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


# --- Checkout and payment (Phase 4: FR14-FR17, NFR8, NFR9, diagrams/03, 08) ---


class BasketEmpty(DomainError):
    """FR14: an empty basket can't be checked out."""

    code = "basket_empty"
    message = "Your basket is empty. Add something from the menu before checking out."


class BasketInvalid(DomainError):
    """diagrams/03: the final check before payment failed; send the customer back to the
    basket with the reasons."""

    code = "basket_invalid"
    message = "Some items in your basket can't be ordered right now. Please review your basket."

    def __init__(self, problems: list[dict[str, object]]) -> None:
        super().__init__()
        self.problems = problems

    def extra(self) -> dict[str, object]:
        return {"problems": self.problems}


class InvalidCustomerDetails(DomainError):
    """Name and email are required, phone is optional (client Q1); notes are limited."""

    code = "invalid_customer_details"
    message = "Please check your details: a name and a valid email address are required."

    def __init__(self, fields: list[str]) -> None:
        super().__init__()
        self.fields = fields

    def extra(self) -> dict[str, object]:
        # Field names only, never the values (NFR12).
        return {"fields": self.fields}


class OrderNotFound(DomainError):
    """Unknown order, or an order belonging to another customer session."""

    code = "order_not_found"
    message = "That order could not be found."


class OrderNotPaid(DomainError):
    """FR20: only paid orders may go to the POS."""

    code = "order_not_paid"
    message = "Only paid orders can be sent to the POS."


class OrderAlreadyPaid(DomainError):
    code = "order_already_paid"
    message = "This order has already been paid."

    def __init__(self, order_id: int | None = None) -> None:
        super().__init__()
        self.order_id = order_id

    def extra(self) -> dict[str, object]:
        return {} if self.order_id is None else {"order_id": self.order_id}


class PaymentInProgress(DomainError):
    """The provider is still settling an earlier attempt: don't start another one."""

    code = "payment_in_progress"
    message = "Your payment is still being processed. Please wait a moment and check again."


class PaymentUnresolved(DomainError):
    """diagrams/08: the outcome is unknown. Never charge again automatically."""

    code = "payment_unresolved"
    message = (
        "We couldn't confirm your payment yet, so we won't take another one. "
        "Please speak to a member of staff."
    )


class PaymentUnavailable(DomainError):
    """The payment provider can't be reached (or isn't configured). Nothing was charged."""

    code = "payment_unavailable"
    message = "Card payments are unavailable right now. Nothing has been charged; please try again."


# --- Ratings (Phase 7: project objective, Open questions 4 and 19) ---


class InvalidRating(DomainError):
    code = "invalid_rating"
    message = "A rating must be a whole number of stars from 1 to 5."


class ItemNotInOrder(DomainError):
    code = "item_not_in_order"
    message = "That item isn't part of this order."


class RatingNotAllowed(DomainError):
    """Only paid orders can be rated (Open question 4)."""

    code = "rating_not_allowed"
    message = "You can rate your items once your order has been paid."


class AlreadyRated(DomainError):
    """One rating per order line (UNIQUE item_rating.order_item_id)."""

    code = "already_rated"
    message = "You've already rated this item for this order."


class InvalidWebhookSignature(DomainError):
    code = "invalid_signature"
    message = "The webhook signature is not valid."
