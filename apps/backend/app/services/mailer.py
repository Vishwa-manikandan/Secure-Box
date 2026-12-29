"""Send account emails over SMTP, outside the request that asked for them.

Waiting for the mail server would make a request for a known address slower
than one for an unknown address, which would reveal who has an account.
"""

from __future__ import annotations

import logging
import smtplib
import ssl
from concurrent.futures import Future, ThreadPoolExecutor
from email.message import EmailMessage
from email.utils import formatdate, make_msgid
from typing import Protocol

from app.core.config import Settings

logger = logging.getLogger("securebox.mailer")

TIMEOUT_SECONDS = 20


class Mailer(Protocol):
    def send(self, to: str, subject: str, body: str) -> object: ...

    def close(self) -> None: ...


class SmtpMailer:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="securebox-mail")

    def send(self, to: str, subject: str, body: str) -> Future[None]:
        return self._pool.submit(self._deliver, to, subject, body)

    def close(self) -> None:
        self._pool.shutdown(wait=True)

    def _deliver(self, to: str, subject: str, body: str) -> None:
        try:
            self.deliver(to, subject, body)
            logger.info("mail.sent")
        except (OSError, smtplib.SMTPException, ValueError) as exc:
            # The address and the server's answer stay out of the log.
            logger.error("mail.failed", extra={"context": {"reason": type(exc).__name__}})

    def deliver(self, to: str, subject: str, body: str) -> None:
        settings = self.settings
        message = EmailMessage()
        message["From"] = settings.mail_from or ""
        message["To"] = to
        message["Subject"] = subject
        message["Date"] = formatdate()
        message["Message-ID"] = make_msgid(domain="securebox.invalid")
        message["Auto-Submitted"] = "auto-generated"
        message.set_content(body)
        host = settings.smtp_host or ""
        context = ssl.create_default_context()
        connection: smtplib.SMTP
        if settings.smtp_security == "tls":
            connection = smtplib.SMTP_SSL(
                host, settings.smtp_port, timeout=TIMEOUT_SECONDS, context=context
            )
        else:
            connection = smtplib.SMTP(host, settings.smtp_port, timeout=TIMEOUT_SECONDS)
        with connection:
            if settings.smtp_security == "starttls":
                connection.starttls(context=context)
            if settings.smtp_username and settings.smtp_password is not None:
                connection.login(settings.smtp_username, settings.smtp_password.get_secret_value())
            connection.send_message(message)


def open_mailer(settings: Settings) -> SmtpMailer | None:
    return SmtpMailer(settings) if settings.email_enabled else None
