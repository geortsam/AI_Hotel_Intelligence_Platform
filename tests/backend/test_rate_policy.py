"""The rate calendar's pure parts (Stage MR): the suggestion rules and the calendar-aware engine.

No database: :class:`RatePolicy` and :class:`PricingPolicy` are pure, so each rule is stated
here with the exact numbers it must produce. The HTTP surface and the repository are covered by
``tests/integration/test_rates_api.py``.
"""

from __future__ import annotations

import datetime as dt
from decimal import Decimal

import pytest

from app.core.errors import ValidationError
from app.services.pricing import NightRequest, PricingPolicy, RoomTypeRate
from app.services.rate import (
    MAX_CALENDAR_DAYS,
    MAX_SUGGESTION_DAYS,
    MAX_UPDATE_DAYS,
    NightDemand,
    RatePolicy,
    nights_between,
    require_range,
)

BASE = Decimal("100.00")
#: A Wednesday, so the weekend rule does not apply unless a test asks for it.
WEDNESDAY = dt.date(2027, 3, 3)
FRIDAY = dt.date(2027, 3, 5)
SATURDAY = dt.date(2027, 3, 6)
SUNDAY = dt.date(2027, 3, 7)


def demand(
    sold: int, total: int = 10, *, days_until: int = 30, night: dt.date = WEDNESDAY
) -> NightDemand:
    return NightDemand(stay_date=night, rooms_sold=sold, rooms_total=total, days_until=days_until)


# --- NightDemand -----------------------------------------------------------------------------


def test_occupancy_is_sold_over_total() -> None:
    assert demand(3, 4).occupancy == Decimal("0.75")


def test_a_room_type_with_nothing_to_sell_has_zero_occupancy_rather_than_a_division_error() -> None:
    assert demand(0, 0).occupancy == Decimal("0")


# --- the five rules ----------------------------------------------------------------------------


def test_nearly_sold_out_raises_by_twenty_percent() -> None:
    suggestion = RatePolicy().suggest(BASE, BASE, demand(9))

    assert suggestion is not None
    assert suggestion.rate == Decimal("120.00")
    assert suggestion.reason.startswith("Nearly sold out")


def test_strong_demand_raises_by_ten_percent() -> None:
    suggestion = RatePolicy().suggest(BASE, BASE, demand(8))

    assert suggestion is not None
    assert suggestion.rate == Decimal("110.00")
    assert suggestion.reason.startswith("Strong demand")


def test_the_strong_demand_threshold_is_inclusive() -> None:
    suggestion = RatePolicy().suggest(BASE, BASE, demand(3, 4))

    assert suggestion is not None and suggestion.rate == Decimal("110.00")


def test_just_under_strong_demand_suggests_nothing_midweek_and_far_out() -> None:
    assert RatePolicy().suggest(BASE, BASE, demand(7)) is None


def test_last_minute_with_little_booked_lowers_by_fifteen_percent() -> None:
    suggestion = RatePolicy().suggest(BASE, BASE, demand(4, days_until=3))

    assert suggestion is not None
    assert suggestion.rate == Decimal("85.00")
    assert suggestion.reason.startswith("Last minute")


def test_last_minute_needs_arrival_within_three_days() -> None:
    """Four days out, 40% booked: not last minute, and above the slow-pickup threshold."""
    assert RatePolicy().suggest(BASE, BASE, demand(4, days_until=4)) is None


def test_slow_pickup_lowers_by_ten_percent() -> None:
    suggestion = RatePolicy().suggest(BASE, BASE, demand(2, days_until=14))

    assert suggestion is not None
    assert suggestion.rate == Decimal("90.00")
    assert suggestion.reason.startswith("Slow pickup")


def test_slow_pickup_needs_arrival_within_two_weeks() -> None:
    assert RatePolicy().suggest(BASE, BASE, demand(2, days_until=15)) is None


@pytest.mark.parametrize("night", [FRIDAY, SATURDAY])
def test_a_half_booked_weekend_night_raises_by_five_percent(night: dt.date) -> None:
    suggestion = RatePolicy().suggest(BASE, BASE, demand(5, night=night))

    assert suggestion is not None
    assert suggestion.rate == Decimal("105.00")
    assert suggestion.reason.startswith("Weekend night")


def test_sunday_is_not_a_weekend_night_for_this_rule() -> None:
    assert RatePolicy().suggest(BASE, BASE, demand(5, night=SUNDAY)) is None


def test_the_first_matching_rule_wins() -> None:
    """A nearly sold-out Saturday tomorrow is 'nearly sold out', not 'weekend' or 'last
    minute'."""
    suggestion = RatePolicy().suggest(BASE, BASE, demand(10, days_until=1, night=SATURDAY))

    assert suggestion is not None and suggestion.rate == Decimal("120.00")


# --- what a suggestion never does ---------------------------------------------------------------


def test_a_raise_is_never_suggested_when_the_night_is_already_priced_above_it() -> None:
    assert RatePolicy().suggest(BASE, Decimal("130.00"), demand(9)) is None


def test_a_raise_still_applies_when_the_night_is_priced_below_its_target() -> None:
    suggestion = RatePolicy().suggest(BASE, Decimal("90.00"), demand(9))

    assert suggestion is not None and suggestion.rate == Decimal("120.00")


def test_a_cut_is_never_suggested_when_the_night_is_already_priced_below_it() -> None:
    assert RatePolicy().suggest(BASE, Decimal("80.00"), demand(1, days_until=2)) is None


def test_a_room_type_with_no_sellable_rooms_gets_no_suggestion() -> None:
    assert RatePolicy().suggest(BASE, BASE, demand(0, 0, days_until=1)) is None


def test_a_free_room_type_gets_no_suggestion() -> None:
    assert RatePolicy().suggest(Decimal("0.00"), Decimal("0.00"), demand(9)) is None


def test_suggestions_are_whole_currency_units() -> None:
    suggestion = RatePolicy().suggest(Decimal("99.99"), Decimal("99.99"), demand(9))

    assert suggestion is not None
    assert suggestion.rate == Decimal("120.00")  # 119.988 -> 120
    assert suggestion.rate == suggestion.rate.quantize(Decimal("1"))


def test_the_band_keeps_every_suggestion_within_seventy_and_one_fifty_percent() -> None:
    policy = RatePolicy()
    for sold in range(11):
        for days_until in (0, 2, 10, 30):
            for night in (WEDNESDAY, SATURDAY):
                suggestion = policy.suggest(
                    BASE, BASE, demand(sold, days_until=days_until, night=night)
                )
                if suggestion is not None:
                    assert BASE * RatePolicy.FLOOR <= suggestion.rate <= BASE * RatePolicy.CEILING


class FixedChangePolicy(RatePolicy):
    """A policy whose one rule always moves the base price by *change*: no rule of the real
    policy reaches the band's edges, so only a rule like this one can show the band holds."""

    def __init__(self, change: Decimal) -> None:
        self._change = change

    def adjustment(self, demand: NightDemand) -> tuple[Decimal, str] | None:
        return (self._change, "A fixed change.")


@pytest.mark.parametrize(
    ("change", "expected"),
    [(Decimal("0.90"), Decimal("150.00")), (Decimal("-0.60"), Decimal("70.00"))],
)
def test_the_band_clamps_a_rule_that_would_go_past_it(change: Decimal, expected: Decimal) -> None:
    suggestion = FixedChangePolicy(change).suggest(BASE, BASE, demand(5))

    assert suggestion is not None and suggestion.rate == expected


# --- ranges ------------------------------------------------------------------------------------


def test_nights_between_includes_both_ends() -> None:
    assert nights_between(WEDNESDAY, FRIDAY) == [WEDNESDAY, dt.date(2027, 3, 4), FRIDAY]


def test_a_single_night_range_is_one_night() -> None:
    assert nights_between(WEDNESDAY, WEDNESDAY) == [WEDNESDAY]


def test_a_reversed_range_is_refused() -> None:
    with pytest.raises(ValidationError, match="on or after"):
        require_range(FRIDAY, WEDNESDAY, MAX_CALENDAR_DAYS)


@pytest.mark.parametrize("limit", [MAX_CALENDAR_DAYS, MAX_UPDATE_DAYS, MAX_SUGGESTION_DAYS])
def test_a_range_of_exactly_the_limit_is_allowed_and_one_more_is_not(limit: int) -> None:
    start = dt.date(2027, 1, 1)
    require_range(start, start + dt.timedelta(days=limit - 1), limit)

    with pytest.raises(ValidationError, match=str(limit)):
        require_range(start, start + dt.timedelta(days=limit), limit)


def test_the_limits_are_a_quarter_a_year_and_a_quarter() -> None:
    assert (MAX_CALENDAR_DAYS, MAX_UPDATE_DAYS, MAX_SUGGESTION_DAYS) == (92, 366, 92)


# --- the engine reads the calendar ---------------------------------------------------------------


def configured(**daily: Decimal) -> RoomTypeRate:
    rates = {dt.date.fromisoformat(day.replace("_", "-")[1:]): rate for day, rate in daily.items()}
    return RoomTypeRate(room_type_code="DBL", base_price=BASE, currency="EUR", daily_rates=rates)


def test_a_night_the_calendar_sets_sells_at_the_calendar_rate() -> None:
    rate = PricingPolicy().nightly_rate(
        configured(d2027_03_06=Decimal("140.00")), NightRequest(stay_date=SATURDAY)
    )

    assert rate.amount == Decimal("140.00")


def test_a_night_the_calendar_does_not_set_sells_at_the_base_price() -> None:
    rate = PricingPolicy().nightly_rate(
        configured(d2027_03_06=Decimal("140.00")), NightRequest(stay_date=SUNDAY)
    )

    assert rate.amount == BASE


def test_a_complimentary_night_is_free_whatever_the_calendar_says() -> None:
    rate = PricingPolicy().nightly_rate(
        configured(d2027_03_06=Decimal("140.00")),
        NightRequest(stay_date=SATURDAY, is_complimentary=True),
    )

    assert rate.amount == Decimal("0.00")


def test_a_stay_is_priced_night_by_night() -> None:
    quote = PricingPolicy().quote_stay(
        configured(d2027_03_05=Decimal("130.00"), d2027_03_06=Decimal("150.00")),
        [NightRequest(stay_date=night) for night in (WEDNESDAY, FRIDAY, SATURDAY, SUNDAY)],
    )

    assert [night.amount for night in quote.nights] == [
        Decimal("100.00"),
        Decimal("130.00"),
        Decimal("150.00"),
        Decimal("100.00"),
    ]
    assert quote.total == Decimal("480.00")


def test_a_calendar_rate_of_zero_is_a_rate_not_an_absence() -> None:
    rate = PricingPolicy().nightly_rate(
        configured(d2027_03_06=Decimal("0.00")), NightRequest(stay_date=SATURDAY)
    )

    assert rate.amount == Decimal("0.00")


def test_a_negative_calendar_rate_is_refused_by_the_engine() -> None:
    with pytest.raises(ValueError, match="calendar rate"):
        PricingPolicy().nightly_rate(
            configured(d2027_03_06=Decimal("-1.00")), NightRequest(stay_date=SATURDAY)
        )


def test_without_a_calendar_the_engine_prices_exactly_as_before() -> None:
    plain = RoomTypeRate(room_type_code="DBL", base_price=BASE, currency="EUR")

    assert PricingPolicy().nightly_rate(plain, NightRequest(stay_date=SATURDAY)).amount == BASE
