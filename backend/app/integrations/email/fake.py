"""Email adapters that send nothing: ``ConsoleEmailService`` for development
(``EMAIL_PROVIDER=console``) and ``FakeEmailService`` for tests."""

import logging

from app.integrations.email.base import EmailError, EmailMessage

logger = logging.getLogger(__name__)


class ConsoleEmailService:
    """Logs that a message would be sent: the subject only, never the address (NFR12)."""

    def send(self, message: EmailMessage) -> None:
        logger.info("email (console, not sent): %s", message.subject)


class FakeEmailService:
    """Records messages in memory; ``fail_next`` makes the next N sends fail."""

    def __init__(self, fail_next: int = 0) -> None:
        self.sent: list[EmailMessage] = []
        self.fail_next = fail_next

    def send(self, message: EmailMessage) -> None:
        if self.fail_next > 0:
            self.fail_next -= 1
            raise EmailError("fake email failure")
        self.sent.append(message)
