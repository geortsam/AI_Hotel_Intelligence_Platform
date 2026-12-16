"""add room_type_daily_rates and password_reset_tokens: the market-readiness schema

Authorised by the market-readiness pass (Stage MR, 2026-12-16) for exactly two new tables. No
existing table, column, constraint, index, foreign key or trigger is altered, and no data is
migrated. Migrations 0001-0023 are unchanged.

**``room_type_daily_rates`` -- the rate calendar.** Until now a room type had one price, its
``base_price``, for every night of the year; changing what a Saturday costs meant changing
every night. A row here prices one night of one room type and overrides the base price for that
night only. The pricing engine reads it when a booking is quoted; nights without a row keep the
base price. At most one row per room type per night. The composite key to ``room_types`` carries
``hotel_id`` (the tenant guarantee every hotel-owned table has), and ``ON DELETE CASCADE`` on it
removes a room type's calendar with the room type. ``updated_at`` is maintained by the shared
``set_updated_at`` trigger, as on every other table that has one.

**``password_reset_tokens`` -- the emailed reset link (R1.2, reopened).** One row per link,
holding the SHA-256 of the link's secret and never the secret. A link works once (``used_at``)
and briefly (``expires_at``). ``ON DELETE CASCADE`` from ``users``.

**The downgrade drops both tables**, discarding the calendar (every night returns to its base
price) and any outstanding reset links; nothing else depends on either.

Revision ID: 0024_market_readiness
Revises: 0023_auth_sessions
Create Date: 2026-12-16
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "0024_market_readiness"
down_revision: str | None = "0023_auth_sessions"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE room_type_daily_rates (
            id BIGINT GENERATED ALWAYS AS IDENTITY,
            hotel_id BIGINT NOT NULL,
            room_type_id BIGINT NOT NULL,
            stay_date DATE NOT NULL,
            rate NUMERIC(14, 2) NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
            CONSTRAINT pk_room_type_daily_rates PRIMARY KEY (id),
            CONSTRAINT fk_room_type_daily_rates_hotel_id_hotels FOREIGN KEY (hotel_id)
                REFERENCES hotels (id) ON DELETE RESTRICT,
            CONSTRAINT fk_room_type_daily_rates_room_type_id_hotel_id_room_types
                FOREIGN KEY (room_type_id, hotel_id)
                REFERENCES room_types (id, hotel_id) ON DELETE CASCADE,
            CONSTRAINT uq_room_type_daily_rates_room_type_id_stay_date
                UNIQUE (room_type_id, stay_date),
            CONSTRAINT ck_room_type_daily_rates_rate_non_negative CHECK (rate >= 0)
        )
        """
    )
    op.execute(
        "CREATE INDEX ix_room_type_daily_rates_hotel_id_stay_date "
        "ON room_type_daily_rates (hotel_id, stay_date)"
    )
    op.execute(
        "CREATE TRIGGER trg_room_type_daily_rates_set_updated_at "
        "BEFORE UPDATE ON room_type_daily_rates "
        "FOR EACH ROW EXECUTE FUNCTION set_updated_at()"
    )

    op.execute(
        """
        CREATE TABLE password_reset_tokens (
            id BIGINT GENERATED ALWAYS AS IDENTITY,
            user_id BIGINT NOT NULL,
            token_hash TEXT NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
            expires_at TIMESTAMP WITH TIME ZONE NOT NULL,
            used_at TIMESTAMP WITH TIME ZONE,
            CONSTRAINT pk_password_reset_tokens PRIMARY KEY (id),
            CONSTRAINT fk_password_reset_tokens_user_id_users FOREIGN KEY (user_id)
                REFERENCES users (id) ON DELETE CASCADE,
            CONSTRAINT uq_password_reset_tokens_token_hash UNIQUE (token_hash),
            CONSTRAINT ck_password_reset_tokens_token_hash_format
                CHECK (token_hash ~ '^[0-9a-f]{64}$'),
            CONSTRAINT ck_password_reset_tokens_expires_after_created
                CHECK (expires_at > created_at)
        )
        """
    )
    op.execute(
        "CREATE INDEX ix_password_reset_tokens_user_id ON password_reset_tokens (user_id)"
    )


def downgrade() -> None:
    op.execute("DROP TABLE password_reset_tokens")
    op.execute("DROP TABLE room_type_daily_rates")
