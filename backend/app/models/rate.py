"""``room_type_daily_rates``: the rate calendar (market readiness, migration 0024).

A room type's ``base_price`` is its standing rack rate. A row here replaces it for ONE night of
ONE room type -- a Saturday in August, a conference week, a quiet Tuesday in February -- which
is how a revenue manager actually prices: by date, not by editing the rack rate every morning.

**The calendar prices future bookings only.** A booking stores the rate of each of its nights
when it is written (``booking_room_nights.rate``); changing the calendar afterwards changes
what the next booking costs and nothing about one that exists.

**At most one rate per room type per night** (``uq_..._room_type_id_stay_date``), so the price
of a night is never a choice between rows. Removing a row returns the night to the base price.

The composite key to ``room_types`` carries ``hotel_id``, so a rate can never belong to one
property while pricing another's room type. Deleting a room type deletes its calendar with it:
the rates are configuration of that type and mean nothing without it.
"""

from __future__ import annotations

import datetime as dt
import decimal

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Date,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Numeric,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, pk_column


class RoomTypeDailyRate(TimestampMixin, Base):
    """The price of one night of one room type, overriding its base price."""

    __tablename__ = "room_type_daily_rates"

    id: Mapped[int] = pk_column()
    hotel_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("hotels.id", ondelete="RESTRICT"), nullable=False
    )
    room_type_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    #: The night this rate prices -- the night that begins on this date.
    stay_date: Mapped[dt.date] = mapped_column(Date, nullable=False)
    #: In the room type's own currency; the calendar never converts.
    rate: Mapped[decimal.Decimal] = mapped_column(Numeric(14, 2), nullable=False)

    __table_args__ = (
        ForeignKeyConstraint(
            ["room_type_id", "hotel_id"],
            ["room_types.id", "room_types.hotel_id"],
            name="fk_room_type_daily_rates_room_type_id_hotel_id_room_types",
            ondelete="CASCADE",
        ),
        UniqueConstraint(
            "room_type_id", "stay_date", name="uq_room_type_daily_rates_room_type_id_stay_date"
        ),
        CheckConstraint("rate >= 0", name="rate_non_negative"),
        Index("ix_room_type_daily_rates_hotel_id_stay_date", "hotel_id", "stay_date"),
    )


__all__ = ["RoomTypeDailyRate"]
