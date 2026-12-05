"""Email adapters for the receipt (client Q9)."""

from app.integrations.email.base import EmailError, EmailMessage, EmailService
from app.integrations.email.fake import ConsoleEmailService, FakeEmailService
from app.integrations.email.smtp import SMTPEmailService

__all__ = [
    "ConsoleEmailService",
    "EmailError",
    "EmailMessage",
    "EmailService",
    "FakeEmailService",
    "SMTPEmailService",
]
