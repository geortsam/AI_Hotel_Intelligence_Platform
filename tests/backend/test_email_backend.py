"""Stage MR: outgoing email -- the console and SMTP backends, offline.

No test opens a socket: the SMTP backend is exercised against a stand-in for ``smtplib.SMTP``
that records what it is asked to do. What these pin is the safety of the two backends: the
console logs a message's body only outside production (the body is where a reset link is), a
failure to send is logged by exception type and swallowed, the SMTP password reaches nothing
but the server's login, and that login only ever crosses a connection whose server proved who
it is.
"""

from __future__ import annotations

import logging
import smtplib
import ssl
from email.message import EmailMessage
from typing import Any, ClassVar

import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.notifications import email as email_module
from app.notifications.email import (
    ConsoleMailer,
    OutgoingEmail,
    SmtpMailer,
    build_mailer,
    deliver,
    mask_address,
)

LINK = "https://hotel.example.test/reset-password#token=secret-link-token-abc"
MESSAGE = OutgoingEmail(to="ada@example.test", subject="Reset", text=f"Open {LINK}")
SMTP_PASSWORD = "smtp-password-never-logged-91f"


class FakeSmtp:
    """Records the conversation an SMTP client would have, and opens nothing."""

    instances: ClassVar[list[FakeSmtp]] = []

    def __init__(self, host: str, port: int, timeout: float) -> None:
        self.host, self.port, self.timeout = host, port, timeout
        self.calls: list[tuple[str, Any]] = []
        self.sent: list[EmailMessage] = []
        FakeSmtp.instances.append(self)

    def __enter__(self) -> FakeSmtp:
        return self

    def __exit__(self, *exc: object) -> None:
        self.calls.append(("quit", None))

    def starttls(self, *, context: ssl.SSLContext | None = None) -> None:
        self.calls.append(("starttls", context))

    def login(self, user: str, password: str) -> None:
        self.calls.append(("login", (user, password)))

    def send_message(self, message: EmailMessage) -> None:
        self.calls.append(("send", None))
        self.sent.append(message)


@pytest.fixture(autouse=True)
def fake_smtp(monkeypatch: pytest.MonkeyPatch) -> None:
    FakeSmtp.instances = []
    monkeypatch.setattr(email_module.smtplib, "SMTP", FakeSmtp)


def smtp_settings(**overrides: Any) -> Settings:
    values: dict[str, Any] = {
        "_env_file": None,
        "environment": "test",
        "email_backend": "smtp",
        "smtp_host": "smtp.example.test",
        "smtp_port": 587,
        "smtp_username": "mailer",
        "smtp_password": SMTP_PASSWORD,
        "email_from": "Hotel <no-reply@example.test>",
    }
    values.update(overrides)
    return Settings(**values)


# --- addresses ----------------------------------------------------------------------------------


def test_an_address_is_masked_to_its_first_letter_and_domain() -> None:
    assert mask_address("ada@example.test") == "a***@example.test"


def test_something_that_is_not_an_address_is_masked_entirely() -> None:
    assert mask_address("nobody") == "***"


# --- choosing a backend ---------------------------------------------------------------------------


def test_the_default_backend_is_the_console() -> None:
    settings = Settings(_env_file=None, environment="test")

    assert settings.email_backend == "console"
    assert isinstance(build_mailer(settings), ConsoleMailer)


def test_the_smtp_backend_needs_a_host() -> None:
    with pytest.raises(ValidationError, match="SMTP_HOST"):
        Settings(_env_file=None, environment="test", email_backend="smtp")


def test_the_smtp_backend_is_built_when_configured() -> None:
    assert isinstance(build_mailer(smtp_settings()), SmtpMailer)


# --- the console ----------------------------------------------------------------------------------


def test_outside_production_the_console_logs_the_whole_message(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO, logger="app.notifications.email")
    build_mailer(Settings(_env_file=None, environment="development")).send(MESSAGE)

    assert LINK in caplog.text
    assert "ada@example.test" in caplog.text


def test_in_production_the_console_never_logs_the_body_or_the_address(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO, logger="app.notifications.email")
    production = Settings(_env_file=None, environment="production", secret_key="x" * 40)
    build_mailer(production).send(MESSAGE)

    assert LINK not in caplog.text
    assert "ada@example.test" not in caplog.text
    assert "a***@example.test" in caplog.text
    assert "not sent" in caplog.text


# --- SMTP -------------------------------------------------------------------------------------


def test_smtp_upgrades_to_tls_then_logs_in_then_sends() -> None:
    SmtpMailer(smtp_settings()).send(MESSAGE)

    (client,) = FakeSmtp.instances
    assert (client.host, client.port, client.timeout) == ("smtp.example.test", 587, 10.0)
    assert [name for name, _ in client.calls] == ["starttls", "login", "send", "quit"]
    assert client.calls[1][1] == ("mailer", SMTP_PASSWORD)


def test_starttls_verifies_the_servers_certificate_and_host_name() -> None:
    """smtplib's own default context checks neither, so anyone on the path could stand in for
    the server and read the login and every reset link."""
    SmtpMailer(smtp_settings()).send(MESSAGE)

    (client,) = FakeSmtp.instances
    name, context = client.calls[0]
    assert name == "starttls"
    assert isinstance(context, ssl.SSLContext)
    assert context.verify_mode == ssl.CERT_REQUIRED
    assert context.check_hostname is True


def test_a_login_is_never_sent_unencrypted() -> None:
    with pytest.raises(ValidationError, match="SMTP_STARTTLS is false"):
        smtp_settings(smtp_starttls=False)


def test_the_message_carries_sender_recipient_subject_and_body() -> None:
    SmtpMailer(smtp_settings()).send(MESSAGE)

    (sent,) = FakeSmtp.instances[0].sent
    assert sent["From"] == "Hotel <no-reply@example.test>"
    assert sent["To"] == "ada@example.test"
    assert sent["Subject"] == "Reset"
    assert LINK in sent.get_content()


def test_a_local_relay_needs_neither_tls_nor_a_login() -> None:
    SmtpMailer(smtp_settings(smtp_starttls=False, smtp_username=None)).send(MESSAGE)

    assert [name for name, _ in FakeSmtp.instances[0].calls] == ["send", "quit"]


def test_the_smtp_password_is_not_in_the_mailers_settings_dump() -> None:
    """The settings object is what a debug page would print; the password is not a field
    anything renders, but nothing in the mailer may add it to a message either."""
    SmtpMailer(smtp_settings()).send(MESSAGE)

    (sent,) = FakeSmtp.instances[0].sent
    assert SMTP_PASSWORD not in sent.as_string()


# --- delivery never raises ------------------------------------------------------------------------


class Refusing:
    def __init__(self, error: BaseException) -> None:
        self._error = error

    def send(self, message: OutgoingEmail) -> None:
        raise self._error


@pytest.mark.parametrize(
    "error",
    [
        smtplib.SMTPAuthenticationError(535, b"bad credentials for mailer"),
        ConnectionRefusedError("refused"),
        TimeoutError("slow"),
    ],
)
def test_a_failed_send_is_logged_by_type_and_swallowed(
    error: BaseException, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO, logger="app.notifications.email")

    deliver(Refusing(error), MESSAGE)  # does not raise

    assert type(error).__name__ in caplog.text
    assert "a***@example.test" in caplog.text
    assert "bad credentials" not in caplog.text
    assert LINK not in caplog.text


def test_a_programming_error_is_not_swallowed() -> None:
    with pytest.raises(RuntimeError):
        deliver(Refusing(RuntimeError("bug")), MESSAGE)
