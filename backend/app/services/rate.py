"""The rate calendar, and pricing suggestions from what is already on the books (Stage MR).

**The calendar.** A room type sells at its base price unless the calendar sets a rate for a
night. A manager sets or clears rates over a range of nights, optionally only on some days of
the week ("Fridays and Saturdays in August"). The pricing engine reads the calendar when a
booking is quoted (:mod:`app.services.pricing`); bookings already written keep the rates they
were sold at.

**Suggestions, not autopilot.** :class:`RatePolicy` looks at each future night of each room type
-- how much of it is sold, and how close it is -- and proposes a rate by one of five stated
rules. It never changes a price itself: a suggestion is applied when a person applies it, through
the same calendar update as any other rate. Every suggestion carries the rule that produced it,
in words, so it can be judged rather than trusted.

The rules are deliberately few and visible -- a revenue manager can disagree with a rule they can
read, which is not true of a model they cannot. They work from the hotel's own bookings, which
every property has from its first day, rather than from a forecast that needs history first.
"""

from __future__ import annotations

import datetime as dt
import decimal
import logging
import uuid
from dataclasses import dataclass

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import (
    GENERIC_CONFLICT_MESSAGE,
    ConflictError,
    ValidationError,
    constraint_name_of,
    sqlstate_of,
)
from app.models.hotel import Hotel
from app.repositories.rate import RateRepository
from app.schemas.rate import (
    RateCalendarDay,
    RateCalendarResponse,
    RateCalendarUpdate,
    RateSuggestion,
    RateSuggestionsResponse,
    RoomTypeRateCalendar,
)
from app.services.business_day import Clock, hotel_today, utc_now
from app.services.scope import HotelScopeResolver

logger = logging.getLogger(__name__)

#: The longest range the calendar is read over at once: a quarter.
MAX_CALENDAR_DAYS = 92
#: The longest range one update may change: a year, so "every weekend this year" is one request.
MAX_UPDATE_DAYS = 366
#: Suggestions are offered for at most a quarter ahead at a time.
MAX_SUGGESTION_DAYS = 92

MONEY_QUANTUM = decimal.Decimal("0.01")
#: Suggested rates are whole currency units: 129.00, never 128.73.
SUGGESTION_QUANTUM = decimal.Decimal("1")
OCCUPANCY_QUANTUM = decimal.Decimal("0.0001")


@dataclass(frozen=True, slots=True)
class NightDemand:
    """What is known about one night of one room type when a suggestion is made."""

    stay_date: dt.date
    rooms_sold: int
    rooms_total: int
    #: Nights from the hotel's today to this one; 0 is tonight.
    days_until: int

    @property
    def occupancy(self) -> decimal.Decimal:
        if self.rooms_total <= 0:
            return decimal.Decimal("0")
        return decimal.Decimal(self.rooms_sold) / decimal.Decimal(self.rooms_total)


@dataclass(frozen=True, slots=True)
class Suggestion:
    rate: decimal.Decimal
    reason: str


class RatePolicy:
    """Five occupancy rules, applied to the base price and kept within a band around it.

    Pure: no session, no clock. The same night with the same bookings always gets the same
    suggestion, which is what lets a test state each rule exactly.
    """

    #: A suggestion never goes below 70% or above 150% of the base price.
    FLOOR = decimal.Decimal("0.70")
    CEILING = decimal.Decimal("1.50")

    def adjustment(self, demand: NightDemand) -> tuple[decimal.Decimal, str] | None:
        """The rule that applies to this night, as (change to the base price, reason)."""
        occupancy = demand.occupancy
        if occupancy >= decimal.Decimal("0.90"):
            return (
                decimal.Decimal("0.20"),
                "Nearly sold out: 90% or more of these rooms are already booked.",
            )
        if occupancy >= decimal.Decimal("0.75"):
            return (
                decimal.Decimal("0.10"),
                "Strong demand: 75% or more of these rooms are already booked.",
            )
        if demand.days_until <= 3 and occupancy < decimal.Decimal("0.50"):
            return (
                decimal.Decimal("-0.15"),
                "Last minute: arrival within 3 days with under half of these rooms booked.",
            )
        if demand.days_until <= 14 and occupancy < decimal.Decimal("0.30"):
            return (
                decimal.Decimal("-0.10"),
                "Slow pickup: arrival within 2 weeks with under 30% of these rooms booked.",
            )
        # Friday and Saturday nights.
        if demand.stay_date.weekday() in (4, 5) and occupancy >= decimal.Decimal("0.50"):
            return (
                decimal.Decimal("0.05"),
                "Weekend night that is already half booked.",
            )
        return None

    def suggest(
        self,
        base_price: decimal.Decimal,
        current_rate: decimal.Decimal,
        demand: NightDemand,
    ) -> Suggestion | None:
        """A rate for this night, or None when the current rate already answers the rule.

        A rule that says "raise" never produces a cut, and one that says "lower" never
        produces a rise: a night already priced past the rule's target is left alone.
        """
        if demand.rooms_total <= 0 or base_price <= 0:
            return None
        rule = self.adjustment(demand)
        if rule is None:
            return None
        change, reason = rule
        target = base_price * (decimal.Decimal("1") + change)
        target = max(base_price * self.FLOOR, min(base_price * self.CEILING, target))
        target = target.quantize(SUGGESTION_QUANTUM, rounding=decimal.ROUND_HALF_UP).quantize(
            MONEY_QUANTUM
        )
        if change > 0 and target <= current_rate:
            return None
        if change < 0 and target >= current_rate:
            return None
        return Suggestion(rate=target, reason=reason)


class RateService:
    """Reads and writes the calendar, and makes suggestions from the hotel's bookings."""

    def __init__(
        self,
        session: Session,
        repository: RateRepository,
        scope: HotelScopeResolver,
        *,
        policy: RatePolicy | None = None,
        clock: Clock = utc_now,
    ) -> None:
        self._session = session
        self._repository = repository
        self._scope = scope
        self._policy = policy or RatePolicy()
        self._clock = clock

    # --- the calendar ----------------------------------------------------------------------

    def calendar(
        self, hotel_public_id: uuid.UUID, date_from: dt.date, date_to: dt.date
    ) -> RateCalendarResponse:
        """Every active room type's nights over ``[date_from, date_to]``."""
        hotel = self._scope.require_hotel(hotel_public_id)
        require_range(date_from, date_to, MAX_CALENDAR_DAYS)
        return self._calendar(hotel, date_from, date_to)

    def update(
        self, hotel_public_id: uuid.UUID, payload: RateCalendarUpdate
    ) -> RateCalendarResponse:
        """Set or clear one room type's rate over a range of nights, and commit.

        Returns the calendar over the updated range, so the caller sees the result without a
        second request.
        """
        hotel = self._scope.require_hotel(hotel_public_id)
        room_type = self._scope.require_room_type(hotel, payload.room_type_code)
        require_range(payload.date_from, payload.date_to, MAX_UPDATE_DAYS)
        weekdays = set(payload.weekdays) if payload.weekdays is not None else None
        nights = [
            night
            for night in nights_between(payload.date_from, payload.date_to)
            if weekdays is None or night.weekday() in weekdays
        ]

        try:
            if payload.rate is None:
                self._repository.clear_rates(hotel.id, room_type.id, nights)
            else:
                self._repository.set_rates(hotel.id, room_type.id, nights, payload.rate)
            self._session.commit()
        except IntegrityError as exc:
            self._session.rollback()
            raise self._translate(exc) from exc

        # The updated range as the calendar shows it -- at most one calendar's worth of it.
        shown_to = min(
            payload.date_to, payload.date_from + dt.timedelta(days=MAX_CALENDAR_DAYS - 1)
        )
        return self._calendar(hotel, payload.date_from, shown_to)

    @staticmethod
    def _translate(exc: IntegrityError) -> Exception:
        """A constraint refused the change -- in practice, the room type was removed while it
        was being priced. A 409, not a 500: the request was sound and the data moved under it.

        Logged by SQLSTATE and constraint name only; neither reaches the client.
        """
        logger.warning(
            "Rate calendar integrity error (sqlstate=%s, constraint=%s)",
            sqlstate_of(exc),
            constraint_name_of(exc),
        )
        return ConflictError(GENERIC_CONFLICT_MESSAGE)

    def _calendar(self, hotel: Hotel, date_from: dt.date, date_to: dt.date) -> RateCalendarResponse:
        room_types = self._repository.active_room_types(hotel.id)
        overrides = self._repository.calendar(
            hotel.id, [room_type.id for room_type in room_types], date_from, date_to
        )
        nights = nights_between(date_from, date_to)
        return RateCalendarResponse(
            hotel_public_id=hotel.public_id,
            date_from=date_from,
            date_to=date_to,
            room_types=[
                RoomTypeRateCalendar(
                    room_type_code=room_type.code,
                    room_type_name=room_type.name,
                    currency=room_type.currency,
                    base_price=room_type.base_price,
                    days=[
                        RateCalendarDay(
                            stay_date=night,
                            rate=overrides.get(room_type.id, {}).get(night, room_type.base_price),
                            is_override=night in overrides.get(room_type.id, {}),
                        )
                        for night in nights
                    ],
                )
                for room_type in room_types
            ],
        )

    # --- suggestions ------------------------------------------------------------------------

    def suggestions(
        self, hotel_public_id: uuid.UUID, date_from: dt.date, date_to: dt.date
    ) -> RateSuggestionsResponse:
        """Suggested rates for the future nights in ``[date_from, date_to]``.

        Past nights are not priced: nothing can be sold for them any more.
        """
        hotel = self._scope.require_hotel(hotel_public_id)
        require_range(date_from, date_to, MAX_SUGGESTION_DAYS)
        today = hotel_today(hotel, self._clock)
        start = max(date_from, today)

        suggestions: list[RateSuggestion] = []
        if start <= date_to:
            room_types = self._repository.active_room_types(hotel.id)
            overrides = self._repository.calendar(
                hotel.id, [room_type.id for room_type in room_types], start, date_to
            )
            sellable = self._repository.sellable_rooms(hotel.id)
            sold = self._repository.rooms_sold(hotel.id, start, date_to)
            for night in nights_between(start, date_to):
                for room_type in room_types:
                    total = sellable.get(room_type.id, 0)
                    demand = NightDemand(
                        stay_date=night,
                        rooms_sold=min(sold.get((room_type.id, night), 0), total),
                        rooms_total=total,
                        days_until=(night - today).days,
                    )
                    current = overrides.get(room_type.id, {}).get(night, room_type.base_price)
                    suggestion = self._policy.suggest(room_type.base_price, current, demand)
                    if suggestion is None:
                        continue
                    suggestions.append(
                        RateSuggestion(
                            room_type_code=room_type.code,
                            stay_date=night,
                            currency=room_type.currency,
                            current_rate=current,
                            suggested_rate=suggestion.rate,
                            direction="raise" if suggestion.rate > current else "lower",
                            rooms_sold=demand.rooms_sold,
                            rooms_total=total,
                            occupancy=demand.occupancy.quantize(
                                OCCUPANCY_QUANTUM, rounding=decimal.ROUND_HALF_UP
                            ),
                            reason=suggestion.reason,
                        )
                    )

        return RateSuggestionsResponse(
            hotel_public_id=hotel.public_id,
            date_from=date_from,
            date_to=date_to,
            suggestions=suggestions,
        )


def require_range(date_from: dt.date, date_to: dt.date, max_days: int) -> None:
    """An inclusive range, the right way round and no longer than *max_days* nights."""
    if date_to < date_from:
        raise ValidationError("date_to must be on or after date_from.")
    span = (date_to - date_from).days + 1
    if span > max_days:
        raise ValidationError(f"The range covers {span} days; the maximum is {max_days}.")


def nights_between(date_from: dt.date, date_to: dt.date) -> list[dt.date]:
    """Every night from *date_from* to *date_to*, both included."""
    return [
        date_from + dt.timedelta(days=offset) for offset in range((date_to - date_from).days + 1)
    ]


__all__ = [
    "MAX_CALENDAR_DAYS",
    "MAX_SUGGESTION_DAYS",
    "MAX_UPDATE_DAYS",
    "NightDemand",
    "RatePolicy",
    "RateService",
    "Suggestion",
    "nights_between",
    "require_range",
]
