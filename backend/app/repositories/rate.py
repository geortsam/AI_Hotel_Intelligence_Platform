"""Data access for the rate calendar and the demand it is priced against (Stage MR).

Reads and writes ``room_type_daily_rates``; reads rooms, room types and booking nights to say
how much of each type is already sold. Never commits: the service owns the transaction.
"""

from __future__ import annotations

import datetime as dt
import decimal
from collections.abc import Sequence

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models.booking import BookingRoom, BookingRoomNight
from app.models.enums import OCCUPANCY_STATUSES, OUT_OF_SERVICE_ROOM_STATUSES
from app.models.rate import RoomTypeDailyRate
from app.models.room import Room, RoomType


class RateRepository:
    """The calendar's rows, and the counts a pricing suggestion is made from."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def active_room_types(self, hotel_id: int) -> list[RoomType]:
        """The hotel's active room types, by code."""
        return list(
            self._session.scalars(
                select(RoomType)
                .where(RoomType.hotel_id == hotel_id, RoomType.is_active.is_(True))
                .order_by(RoomType.code)
            )
        )

    def calendar(
        self, hotel_id: int, room_type_ids: Sequence[int], date_from: dt.date, date_to: dt.date
    ) -> dict[int, dict[dt.date, decimal.Decimal]]:
        """Map room type id -> {night -> rate} for the calendar rows in an INCLUSIVE range."""
        if not room_type_ids:
            return {}
        rows = self._session.execute(
            select(
                RoomTypeDailyRate.room_type_id, RoomTypeDailyRate.stay_date, RoomTypeDailyRate.rate
            ).where(
                RoomTypeDailyRate.hotel_id == hotel_id,
                RoomTypeDailyRate.room_type_id.in_(room_type_ids),
                RoomTypeDailyRate.stay_date >= date_from,
                RoomTypeDailyRate.stay_date <= date_to,
            )
        ).all()
        found: dict[int, dict[dt.date, decimal.Decimal]] = {}
        for room_type_id, stay_date, rate in rows:
            found.setdefault(room_type_id, {})[stay_date] = rate
        return found

    def calendar_by_code(
        self, hotel_id: int, codes: Sequence[str], date_from: dt.date, date_to: dt.date
    ) -> dict[str, dict[dt.date, decimal.Decimal]]:
        """Map room type code -> {night -> rate} in an INCLUSIVE range, for one hotel."""
        if not codes:
            return {}
        rows = self._session.execute(
            select(RoomType.code, RoomTypeDailyRate.stay_date, RoomTypeDailyRate.rate)
            .join(RoomType, RoomType.id == RoomTypeDailyRate.room_type_id)
            .where(
                RoomType.hotel_id == hotel_id,
                RoomTypeDailyRate.hotel_id == hotel_id,
                RoomType.code.in_(codes),
                RoomTypeDailyRate.stay_date >= date_from,
                RoomTypeDailyRate.stay_date <= date_to,
            )
        ).all()
        found: dict[str, dict[dt.date, decimal.Decimal]] = {}
        for code, stay_date, rate in rows:
            found.setdefault(code, {})[stay_date] = rate
        return found

    def set_rates(
        self, hotel_id: int, room_type_id: int, nights: Sequence[dt.date], rate: decimal.Decimal
    ) -> None:
        """Write *rate* for every night in *nights*, replacing what the calendar held."""
        if not nights:
            return
        statement = insert(RoomTypeDailyRate).values(
            [
                {
                    "hotel_id": hotel_id,
                    "room_type_id": room_type_id,
                    "stay_date": night,
                    "rate": rate,
                }
                for night in nights
            ]
        )
        self._session.execute(
            statement.on_conflict_do_update(
                constraint="uq_room_type_daily_rates_room_type_id_stay_date",
                set_={"rate": statement.excluded.rate},
            )
        )

    def clear_rates(self, hotel_id: int, room_type_id: int, nights: Sequence[dt.date]) -> None:
        """Remove the calendar rows for *nights*, returning them to the base price."""
        if not nights:
            return
        self._session.execute(
            delete(RoomTypeDailyRate).where(
                RoomTypeDailyRate.hotel_id == hotel_id,
                RoomTypeDailyRate.room_type_id == room_type_id,
                RoomTypeDailyRate.stay_date.in_(list(nights)),
            )
        )

    def sellable_rooms(self, hotel_id: int) -> dict[int, int]:
        """Map room type id -> rooms it can sell: active, and not out of service -- the same
        rooms an availability search would offer if nothing were booked."""
        rows = self._session.execute(
            select(Room.room_type_id, func.count(Room.id))
            .where(
                Room.hotel_id == hotel_id,
                Room.is_active.is_(True),
                Room.status.not_in(OUT_OF_SERVICE_ROOM_STATUSES),
            )
            .group_by(Room.room_type_id)
        ).all()
        return {room_type_id: int(count) for room_type_id, count in rows}

    def rooms_sold(
        self, hotel_id: int, date_from: dt.date, date_to: dt.date
    ) -> dict[tuple[int, dt.date], int]:
        """Map (room type id, night) -> rooms sold, over an INCLUSIVE range.

        Sold means a night of a booking in an occupancy status: confirmed, in house or
        completed. A pending booking holds nothing, so it sells nothing either.
        """
        rows = self._session.execute(
            select(Room.room_type_id, BookingRoomNight.stay_date, func.count(BookingRoomNight.id))
            .join(BookingRoom, BookingRoom.id == BookingRoomNight.booking_room_id)
            .join(Room, Room.id == BookingRoom.room_id)
            .where(
                BookingRoomNight.hotel_id == hotel_id,
                BookingRoom.hotel_id == hotel_id,
                Room.hotel_id == hotel_id,
                BookingRoom.booking_status.in_(OCCUPANCY_STATUSES),
                BookingRoomNight.stay_date >= date_from,
                BookingRoomNight.stay_date <= date_to,
            )
            .group_by(Room.room_type_id, BookingRoomNight.stay_date)
        ).all()
        return {(room_type_id, night): count for room_type_id, night, count in rows}


__all__ = ["RateRepository"]
