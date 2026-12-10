"""SMTP email adapter (``EMAIL_PROVIDER=smtp``). Mailpit in docker-compose catches the
mail in development; any provider with SMTP (Brevo, SendGrid, SES) works later by
changing the SMTP_* settings (Open question 6)."""

import smtplib
from email.message import EmailMessage as MimeMessage

from app.integrations.email.base import EmailError, EmailMessage


class SMTPEmailService:
    def __init__(
        self,
        *,
        host: str,
        port: int,
        sender: str,
        user: str = "",
        password: str = "",
        use_tls: bool = False,
        timeout: float = 10.0,
    ) -> None:
        self.host = host
        self.port = port
        self.sender = sender
        self.user = user
        self.password = password
        self.use_tls = use_tls
        self.timeout = timeout

    def send(self, message: EmailMessage) -> None:
        mime = MimeMessage()
        mime["From"] = self.sender
        mime["To"] = message.to
        mime["Subject"] = message.subject
        mime.set_content(message.text)
        if message.html:
            mime.add_alternative(message.html, subtype="html")
        try:
            with smtplib.SMTP(self.host, self.port, timeout=self.timeout) as smtp:
                if self.use_tls:
                    smtp.starttls()
                if self.user:
                    smtp.login(self.user, self.password)
                smtp.send_message(mime)
        except (OSError, smtplib.SMTPException) as exc:
            # The message text is deliberately not included: it would contain the address.
            raise EmailError(type(exc).__name__) from None
