"""``password_reset_tokens``: one emailed password-reset link (market readiness, migration 0024).

Reopens R1.2. A user who has forgotten their password asks for a link by email; the link
carries a random secret, and presenting it with a new password sets that password.

**One row per link, never the link.** ``token_hash`` is the SHA-256 of the secret the email
carries, so a database read yields nothing anyone could present. A link works once
(``used_at``) and for a short time (``expires_at``); asking for a new link retires every
earlier unused one, so only the newest email works.

``ON DELETE CASCADE`` from ``users``: a reset link is meaningless without its account.
Not a ``TimestampMixin`` table, for the reason ``auth_sessions`` gives: a row is written once
and then only stamped, and the stamp is its history.
"""

from __future__ import annotations

import datetime as dt

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, pk_column


class PasswordResetToken(Base):
    """One password-reset link of one account."""

    __tablename__ = "password_reset_tokens"

    id: Mapped[int] = pk_column()
    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    #: SHA-256, lower-case hex, of the secret in the emailed link. Never the secret.
    token_hash: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    expires_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    #: When the link was used, or retired by a newer one. A used link never works again.
    used_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        UniqueConstraint("token_hash", name="uq_password_reset_tokens_token_hash"),
        CheckConstraint("token_hash ~ '^[0-9a-f]{64}$'", name="token_hash_format"),
        CheckConstraint("expires_at > created_at", name="expires_after_created"),
        Index("ix_password_reset_tokens_user_id", "user_id"),
    )


__all__ = ["PasswordResetToken"]
