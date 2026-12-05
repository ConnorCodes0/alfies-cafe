"""Email interface for the receipt (client Q9, Open question 6, diagrams/03 and 08).

Adapters never log the recipient address or the body (NFR12).
"""

from dataclasses import dataclass
from typing import Protocol


class EmailError(Exception):
    """The message could not be handed to the mail server."""


@dataclass(frozen=True)
class EmailMessage:
    to: str
    subject: str
    text: str
    html: str | None = None


class EmailService(Protocol):
    def send(self, message: EmailMessage) -> None:
        """Send one message. Raises ``EmailError`` on failure."""
        ...
