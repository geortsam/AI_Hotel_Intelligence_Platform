"""The rate calendar and pricing suggestions over HTTP (Stage MR, market readiness).

Money is ``Decimal`` end to end and travels as a string, as it does everywhere in this API.
"""

from __future__ import annotations

import datetime as dt
import decimal
import uuid
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.room_type import CodeField

RateField = Annotated[decimal.Decimal, Field(ge=0, max_digits=14, decimal_places=2)]


class RateCalendarDay(BaseModel):
    """One night of one room type: what it sells for, and whether that is a calendar rate."""

    stay_date: dt.date
    rate: decimal.Decimal
    #: True when the calendar sets this night; false when it falls back to the base price.
    is_override: bool


class RoomTypeRateCalendar(BaseModel):
    """One room type's nights over the requested range."""

    room_type_code: str
    room_type_name: str
    currency: str
    base_price: decimal.Decimal
    days: list[RateCalendarDay]


class RateCalendarResponse(BaseModel):
    """Every active room type of the hotel, night by night, over an inclusive date range."""

    hotel_public_id: uuid.UUID
    date_from: dt.date
    date_to: dt.date
    room_types: list[RoomTypeRateCalendar]


class RateCalendarUpdate(BaseModel):
    """Set, or clear, one room type's rate over a range of nights.

    ``rate`` null clears the calendar for those nights, returning them to the base price.
    ``weekdays`` limits the change to those days of the week (0 = Monday ... 6 = Sunday), so
    "weekends in August at 140" is one request.
    """

    model_config = ConfigDict(extra="forbid")

    room_type_code: CodeField
    date_from: dt.date
    date_to: dt.date
    rate: RateField | None
    weekdays: list[Annotated[int, Field(ge=0, le=6)]] | None = Field(
        default=None, min_length=1, max_length=7
    )

    @model_validator(mode="after")
    def _range_is_ordered(self) -> RateCalendarUpdate:
        if self.date_to < self.date_from:
            raise ValueError("date_to must be on or after date_from.")
        return self


SuggestionDirection = Literal["raise", "lower"]


class RateSuggestion(BaseModel):
    """A suggested rate for one night of one room type, and the reason for it."""

    room_type_code: str
    stay_date: dt.date
    currency: str
    current_rate: decimal.Decimal
    suggested_rate: decimal.Decimal
    direction: SuggestionDirection
    #: Rooms of this type already sold for the night, and how many it has to sell.
    rooms_sold: int
    rooms_total: int
    #: rooms_sold / rooms_total, 0..1, four places.
    occupancy: decimal.Decimal
    reason: str


class RateSuggestionsResponse(BaseModel):
    """Rule-based suggestions from what is already on the books.

    Every suggestion states its rule in ``reason``; nothing is applied until someone applies it.
    """

    hotel_public_id: uuid.UUID
    date_from: dt.date
    date_to: dt.date
    suggestions: list[RateSuggestion]


__all__ = [
    "RateCalendarDay",
    "RateCalendarResponse",
    "RateCalendarUpdate",
    "RateSuggestion",
    "RateSuggestionsResponse",
    "RoomTypeRateCalendar",
]
