"""Forgotten passwords: an emailed, single-use, short-lived reset link (Stage MR; R1.2 reopened).

**Asking for a link answers the same for every address.** Whether the address has an account,
whether the account is disabled, and whether an email went out are all invisible to the person
asking: the route returns one response, and the email is sent after the response, so the time it
takes does not tell either. Anything else would let the form enumerate which addresses have
accounts here.

**The link is a secret, and only its hash is kept.** ``password_reset_tokens.token_hash`` is
the SHA-256 of the random secret in the link, so reading the table yields nothing anyone could
present. A link works once, for ``PASSWORD_RESET_TTL_MINUTES``, and asking again retires every
earlier link of the account.

**One email per account per cooldown.** While the account's newest link still works and is
younger than ``PASSWORD_RESET_COOLDOWN_SECONDS``, asking again sends nothing: that link is
still good. The rate limit counts per client address, so without this anyone with a few
addresses could fill one person's inbox. An expired or used link holds nothing back, and the
answer is the same either way.

**Using a link is a password change in every respect that matters.** ``password_changed_at``
moves, so every access token issued before it stops working; every cookie session of the
account is revoked in the same transaction; and the change is audited as
``auth.password_changed`` -- the same event, because it is the same fact about the account.
Every failure -- unknown, used, expired, or a disabled account -- is one validation error with
one message.
"""

from __future__ import annotations

import datetime as dt
import logging
import secrets
from urllib.parse import quote

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import (
    GENERIC_CONFLICT_MESSAGE,
    ConflictError,
    ValidationError,
    constraint_name_of,
    internal_fault,
    is_audit_integrity_failure,
    sqlstate_of,
)
from app.core.security import hash_password, hash_refresh_secret
from app.models.enums import AuditAction, AuditResourceType
from app.notifications.email import OutgoingEmail
from app.repositories.auth_session import AuthSessionRepository
from app.repositories.password_reset import PasswordResetRepository
from app.repositories.user import UserRepository
from app.services.audit import AuditTrail
from app.services.business_day import Clock, utc_now

logger = logging.getLogger(__name__)

#: Random bytes in a link's secret: 256 bits, as a refresh token has.
RESET_SECRET_BYTES = 32

#: The one message every unusable link gets.
INVALID_LINK_MESSAGE = "This reset link is invalid or has expired. Ask for a new one."


class PasswordResetService:
    """Issues reset links and redeems them."""

    def __init__(
        self,
        session: Session,
        users: UserRepository,
        tokens: PasswordResetRepository,
        sessions: AuthSessionRepository,
        audit: AuditTrail,
        settings: Settings,
        *,
        clock: Clock = utc_now,
    ) -> None:
        self._session = session
        self._users = users
        self._tokens = tokens
        self._sessions = sessions
        self._audit = audit
        self._settings = settings
        self._clock = clock

    def request_reset(self, email: str) -> OutgoingEmail | None:
        """Issue a link for the account at *email*, if there is an active one, and commit.

        Returns the email to send, or None when there is nobody to send it to. The caller
        answers identically either way and sends after answering.
        """
        user = self._users.get_by_email(email.strip().lower())
        if user is None or not user.is_active:
            return None

        now = self._clock()
        issued = self._tokens.usable_issued_at(user.id, now)
        cooldown = dt.timedelta(seconds=self._settings.password_reset_cooldown_seconds)
        if issued is not None and now - issued < cooldown:
            # The link sent moments ago still works; another email would only crowd the inbox.
            return None

        secret = secrets.token_urlsafe(RESET_SECRET_BYTES)
        ttl = dt.timedelta(minutes=self._settings.password_reset_ttl_minutes)
        try:
            self._tokens.retire_unused_for_user(user.id, now)
            self._tokens.add(
                user_id=user.id,
                token_hash=hash_refresh_secret(secret),
                created_at=now,
                expires_at=now + ttl,
            )
            self._session.commit()
        except IntegrityError as exc:
            self._session.rollback()
            raise self._translate(exc) from exc

        # In the FRAGMENT, never the query string: a browser sends no fragment in any request,
        # so the token reaches no web-server access log, proxy or Referer header. In a query it
        # would sit in the SPA server's log, still usable, for the life of the link.
        link = f"{self._settings.public_app_url.rstrip('/')}/reset-password#token={quote(secret)}"
        minutes = self._settings.password_reset_ttl_minutes
        return OutgoingEmail(
            to=user.email,
            subject=f"Reset your {self._settings.app_name} password",
            text=(
                f"Hello {user.full_name},\n\n"
                "Someone asked to reset the password of your account. If it was you, open this "
                f"link within {minutes} minutes to choose a new one:\n\n"
                f"{link}\n\n"
                "If it was not you, ignore this email: your password stays as it is.\n"
            ),
        )

    def confirm_reset(self, token: str, new_password: str) -> None:
        """Set *new_password* on the account the link names, and commit.

        The password is hashed before the row is locked: Argon2id is the expensive part and
        has no business happening while a row is held.
        """
        digest = hash_password(new_password)
        now = self._clock()

        row = self._tokens.lock_by_hash(hash_refresh_secret(token))
        if row is None or row.used_at is not None or row.expires_at <= now:
            self._session.rollback()
            raise ValidationError(INVALID_LINK_MESSAGE)
        user = self._users.get_by_id(row.user_id)
        if user is None or not user.is_active:
            self._session.rollback()
            raise ValidationError(INVALID_LINK_MESSAGE)

        try:
            self._users.set_password(user, digest, now)
            self._sessions.revoke_all_for_user(user.id, now)
            self._tokens.mark_used(row, now)
            self._tokens.retire_unused_for_user(user.id, now)
            self._audit.for_actor(user).record(
                AuditAction.AUTH_PASSWORD_CHANGED,
                AuditResourceType.USER,
                str(user.public_id),
            )
            self._session.commit()
        except IntegrityError as exc:
            self._session.rollback()
            raise self._translate(exc) from exc

    @staticmethod
    def _translate(exc: IntegrityError) -> Exception:
        """Turn an integrity error into a domain error, leaking nothing.

        No ``exc_info``: the driver's rendering of a failed row can carry the account's email.
        The SQLSTATE and the constraint name are all that is recorded.
        """
        logger.warning(
            "Password reset integrity error (sqlstate=%s, constraint=%s)",
            sqlstate_of(exc),
            constraint_name_of(exc),
        )
        if is_audit_integrity_failure(exc):
            # The audit layer failed, not this domain: nothing below may claim it.
            return internal_fault(exc)
        # A second link with the same hash, or an account removed mid-request: both are a
        # request that raced another, never a fault in what the person sent.
        return ConflictError(GENERIC_CONFLICT_MESSAGE)


__all__ = ["INVALID_LINK_MESSAGE", "RESET_SECRET_BYTES", "PasswordResetService"]
