"""Data access for emailed password-reset links (Stage MR). Never commits."""

from __future__ import annotations

import datetime as dt

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models.password_reset import PasswordResetToken


class PasswordResetRepository:
    """The rows behind reset links: their hashes, expiry and use."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def add(
        self, *, user_id: int, token_hash: str, created_at: dt.datetime, expires_at: dt.datetime
    ) -> PasswordResetToken:
        """Both instants from the caller's one clock reading, so ``expires_after_created`` holds
        by construction rather than by two clocks happening to agree."""
        row = PasswordResetToken(
            user_id=user_id, token_hash=token_hash, created_at=created_at, expires_at=expires_at
        )
        self._session.add(row)
        self._session.flush()
        return row

    def retire_unused_for_user(self, user_id: int, now: dt.datetime) -> int:
        """Mark every unused link of an account used, so only the next one works."""
        result = self._session.execute(
            update(PasswordResetToken)
            .where(PasswordResetToken.user_id == user_id, PasswordResetToken.used_at.is_(None))
            .values(used_at=now)
        )
        return int(getattr(result, "rowcount", 0) or 0)

    def usable_issued_at(self, user_id: int, now: dt.datetime) -> dt.datetime | None:
        """When the account's link that still works was issued, or None if none does.

        Asking for a link retires the earlier ones, so at most one is unused at a time; the
        newest is taken all the same.
        """
        return self._session.scalars(
            select(PasswordResetToken.created_at)
            .where(
                PasswordResetToken.user_id == user_id,
                PasswordResetToken.used_at.is_(None),
                PasswordResetToken.expires_at > now,
            )
            .order_by(PasswordResetToken.created_at.desc())
            .limit(1)
        ).first()

    def lock_by_hash(self, token_hash: str) -> PasswordResetToken | None:
        """The row a presented link names, locked ``FOR UPDATE`` so it is used at most once."""
        return self._session.scalars(
            select(PasswordResetToken)
            .where(PasswordResetToken.token_hash == token_hash)
            .with_for_update()
        ).one_or_none()

    def mark_used(self, row: PasswordResetToken, now: dt.datetime) -> None:
        row.used_at = now
        self._session.flush()


__all__ = ["PasswordResetRepository"]
