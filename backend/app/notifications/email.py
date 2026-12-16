"""Sending email: a console backend for development and an SMTP backend for everything else.

Both are free: the console writes to the server log, and SMTP works with any mail provider's
server or a local relay. Which one is used is ``EMAIL_BACKEND``.

**The SMTP server proves who it is.** STARTTLS is given a verifying context, so the server's
certificate must chain to a trusted authority and name the host connected to. smtplib's own
default checks neither: anyone on the path could stand in for the server and read the login and
every reset link. Credentials are never sent without STARTTLS (the settings refuse that pair).

**No secret reaches a log.** The SMTP password is never logged. The console backend logs a
message's body only outside production, because the body is where a password-reset link is;
in production it logs that a message was not sent, and to whom in masked form.

A failure to send is logged and swallowed by :func:`deliver`: the caller has already answered
the person who asked, and must answer the same whether or not an email went out.
"""

from __future__ import annotations

import logging
import smtplib
import ssl
from dataclasses import dataclass
from email.message import EmailMessage
from typing import Protocol

from app.core.config import Settings

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class OutgoingEmail:
    """A plain-text email to one recipient."""

    to: str
    subject: str
    text: str


class Mailer(Protocol):
    def send(self, message: OutgoingEmail) -> None: ...


def mask_address(address: str) -> str:
    """``ada@example.com`` -> ``a***@example.com``: enough to tell two apart, no more."""
    local, _, domain = address.partition("@")
    return f"{local[:1]}***@{domain}" if domain else "***"


class ConsoleMailer:
    """Writes each message to the log instead of sending it."""

    def __init__(self, *, include_body: bool) -> None:
        self._include_body = include_body

    def send(self, message: OutgoingEmail) -> None:
        if self._include_body:
            logger.info(
                "Email (console backend, not sent) to %s -- %s\n%s",
                message.to,
                message.subject,
                message.text,
            )
        else:
            logger.warning(
                "Email to %s was not sent: EMAIL_BACKEND is console. Configure SMTP to send "
                "mail in production.",
                mask_address(message.to),
            )


class SmtpMailer:
    """Sends through an SMTP server, upgrading to verified TLS with STARTTLS when configured."""

    def __init__(self, settings: Settings) -> None:
        if not settings.smtp_host:
            raise ValueError("SMTP_HOST is required for the smtp email backend.")
        self._host = settings.smtp_host
        self._port = settings.smtp_port
        self._username = settings.smtp_username
        self._password = settings.smtp_password
        self._starttls = settings.smtp_starttls
        self._timeout = settings.smtp_timeout_seconds
        self._sender = settings.email_from

    def send(self, message: OutgoingEmail) -> None:
        email = EmailMessage()
        email["From"] = self._sender
        email["To"] = message.to
        email["Subject"] = message.subject
        email.set_content(message.text)
        with smtplib.SMTP(self._host, self._port, timeout=self._timeout) as client:
            if self._starttls:
                # Named, never left to smtplib: its default context verifies nothing.
                client.starttls(context=ssl.create_default_context())
            if self._username:
                client.login(self._username, self._password or "")
            client.send_message(email)


def build_mailer(settings: Settings) -> Mailer:
    """The mailer ``EMAIL_BACKEND`` names."""
    if settings.email_backend == "smtp":
        return SmtpMailer(settings)
    return ConsoleMailer(include_body=settings.environment != "production")


def deliver(mailer: Mailer, message: OutgoingEmail) -> None:
    """Send, and log rather than raise if sending fails.

    Logged without the exception's text: an SMTP error can quote the message or the server's
    reply, and neither belongs in a log line about a password reset.
    """
    try:
        mailer.send(message)
    except (OSError, smtplib.SMTPException) as exc:
        logger.error(
            "Email to %s could not be sent (%s).", mask_address(message.to), type(exc).__name__
        )


__all__ = [
    "ConsoleMailer",
    "Mailer",
    "OutgoingEmail",
    "SmtpMailer",
    "build_mailer",
    "deliver",
    "mask_address",
]
