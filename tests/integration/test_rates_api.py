"""The rate calendar over HTTP (Stage MR): read, change, suggest -- and what it prices.

Against real PostgreSQL, because the calendar is an upsert on a unique key, a delete over a set
of nights, and two aggregates (sellable rooms, rooms sold per night) that the suggestions read.
The pure rules are pinned in ``tests/backend/test_rate_policy.py``; here they are only shown to
be wired to real bookings.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Iterator
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest
import sqlalchemy as sa
from fastapi.testclient import TestClient
from sqlalchemy.engine import Engine
from sqlalchemy.orm import sessionmaker

from tests.integration.conftest import (
    authenticated_client,
    grant_membership,
    register_and_login,
    requires_postgres,
)

pytestmark = requires_postgres

OWNER = "rates-owner@example.test"
STAFF = "rates-staff@example.test"

#: Fixed nights in the future for the calendar tests: a Monday-to-Sunday week.
MONDAY = dt.date(2031, 3, 3)
SUNDAY = MONDAY + dt.timedelta(days=6)


@pytest.fixture
def api(engine: Engine) -> Iterator[TestClient]:
    client = authenticated_client(engine, email=OWNER)
    yield client
    with sessionmaker(bind=engine, future=True)() as cleanup:
        cleanup.execute(sa.text("TRUNCATE hotels RESTART IDENTITY CASCADE"))
        cleanup.commit()


@pytest.fixture
def hotel(api: TestClient) -> str:
    created = api.post(
        "/api/v1/hotels",
        json={
            "slug": "rates-hotel",
            "name": "Rates Hotel",
            "address_line1": "1 Ermou",
            "city": "Athens",
            "country_code": "GR",
            "timezone": "Europe/Athens",
            "currency": "EUR",
        },
    )
    assert created.status_code == 201, created.text
    public_id = str(created.json()["public_id"])
    for code, price in (("DBL", "100.00"), ("STE", "250.00")):
        response = api.post(
            f"/api/v1/hotels/{public_id}/room-types",
            json={
                "code": code,
                "name": code.title(),
                "max_occupancy": 3,
                "standard_occupancy": 2,
                "bed_count": 1,
                "base_price": price,
                "currency": "EUR",
            },
        )
        assert response.status_code == 201, response.text
    for number in ("101", "102", "103", "104"):
        api.post(f"/api/v1/hotels/{public_id}/room-types/DBL/rooms", json={"room_number": number})
    api.post(f"/api/v1/hotels/{public_id}/room-types/STE/rooms", json={"room_number": "501"})
    return public_id


def calendar(api: TestClient, hotel: str, date_from: dt.date, date_to: dt.date) -> dict:
    response = api.get(
        f"/api/v1/hotels/{hotel}/rates",
        params={"date_from": str(date_from), "date_to": str(date_to)},
    )
    assert response.status_code == 200, response.text
    return dict(response.json())


def nights_of(body: dict, code: str) -> dict[str, tuple[str, bool]]:
    (room_type,) = [entry for entry in body["room_types"] if entry["room_type_code"] == code]
    return {day["stay_date"]: (day["rate"], day["is_override"]) for day in room_type["days"]}


def update(api: TestClient, hotel: str, **body: object) -> object:
    return api.post(f"/api/v1/hotels/{hotel}/rates/updates", json=body)


def guest(api: TestClient, hotel: str) -> str:
    response = api.post(
        f"/api/v1/hotels/{hotel}/guests", json={"first_name": "Ada", "last_name": "Lovelace"}
    )
    assert response.status_code == 201, response.text
    return str(response.json()["public_id"])


def book(api: TestClient, hotel: str, room: str, check_in: dt.date, nights: int) -> dict:
    response = api.post(
        f"/api/v1/hotels/{hotel}/bookings",
        json={
            "guest_public_id": guest(api, hotel),
            "check_in_date": str(check_in),
            "check_out_date": str(check_in + dt.timedelta(days=nights)),
            "status": "confirmed",
            "source": "direct",
            "rooms": [
                {
                    "room_number": room,
                    "nights": [
                        {"stay_date": str(check_in + dt.timedelta(days=offset))}
                        for offset in range(nights)
                    ],
                }
            ],
        },
    )
    assert response.status_code == 201, response.text
    return dict(response.json())


# --- reading -------------------------------------------------------------------------------------


def test_an_untouched_calendar_is_the_base_price_every_night(api: TestClient, hotel: str) -> None:
    body = calendar(api, hotel, MONDAY, SUNDAY)

    assert [entry["room_type_code"] for entry in body["room_types"]] == ["DBL", "STE"]
    dbl = nights_of(body, "DBL")
    assert len(dbl) == 7
    assert set(dbl.values()) == {("100.00", False)}
    assert body["room_types"][0]["base_price"] == "100.00"
    assert body["room_types"][0]["currency"] == "EUR"


def test_a_reversed_range_is_a_422(api: TestClient, hotel: str) -> None:
    response = api.get(
        f"/api/v1/hotels/{hotel}/rates",
        params={"date_from": str(SUNDAY), "date_to": str(MONDAY)},
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_more_than_a_quarter_at_once_is_a_422(api: TestClient, hotel: str) -> None:
    response = api.get(
        f"/api/v1/hotels/{hotel}/rates",
        params={"date_from": str(MONDAY), "date_to": str(MONDAY + dt.timedelta(days=92))},
    )

    assert response.status_code == 422


def test_an_unknown_hotel_is_a_404(api: TestClient) -> None:
    response = api.get(
        "/api/v1/hotels/00000000-0000-4000-8000-000000000000/rates",
        params={"date_from": str(MONDAY), "date_to": str(SUNDAY)},
    )

    assert response.status_code == 404


# --- changing ------------------------------------------------------------------------------------


def test_setting_a_rate_overrides_those_nights_only(api: TestClient, hotel: str) -> None:
    response = update(
        api,
        hotel,
        room_type_code="DBL",
        date_from=str(MONDAY),
        date_to=str(SUNDAY),
        rate="140.00",
        weekdays=[4, 5],
    )

    assert response.status_code == 200, response.text  # type: ignore[attr-defined]
    dbl = nights_of(calendar(api, hotel, MONDAY, SUNDAY), "DBL")
    friday, saturday = str(MONDAY + dt.timedelta(days=4)), str(MONDAY + dt.timedelta(days=5))
    assert dbl[friday] == dbl[saturday] == ("140.00", True)
    assert {night: value for night, value in dbl.items() if night not in (friday, saturday)} == {
        str(MONDAY + dt.timedelta(days=offset)): ("100.00", False) for offset in (0, 1, 2, 3, 6)
    }
    # The other room type is untouched.
    assert set(nights_of(calendar(api, hotel, MONDAY, SUNDAY), "STE").values()) == {
        ("250.00", False)
    }


def test_the_update_answers_with_the_calendar_over_the_changed_range(
    api: TestClient, hotel: str
) -> None:
    response = update(
        api, hotel, room_type_code="DBL", date_from=str(MONDAY), date_to=str(MONDAY), rate="90"
    )

    body = response.json()  # type: ignore[attr-defined]
    assert (body["date_from"], body["date_to"]) == (str(MONDAY), str(MONDAY))
    assert nights_of(body, "DBL") == {str(MONDAY): ("90.00", True)}


def test_setting_again_replaces_rather_than_duplicates(api: TestClient, hotel: str) -> None:
    for rate in ("120.00", "130.00"):
        update(
            api, hotel, room_type_code="DBL", date_from=str(MONDAY), date_to=str(MONDAY), rate=rate
        )

    assert nights_of(calendar(api, hotel, MONDAY, MONDAY), "DBL") == {str(MONDAY): ("130.00", True)}


def test_clearing_returns_nights_to_the_base_price(api: TestClient, hotel: str) -> None:
    update(api, hotel, room_type_code="DBL", date_from=str(MONDAY), date_to=str(SUNDAY), rate="140")
    response = update(
        api, hotel, room_type_code="DBL", date_from=str(MONDAY), date_to=str(MONDAY), rate=None
    )

    assert response.status_code == 200  # type: ignore[attr-defined]
    dbl = nights_of(calendar(api, hotel, MONDAY, SUNDAY), "DBL")
    assert dbl[str(MONDAY)] == ("100.00", False)
    assert dbl[str(SUNDAY)] == ("140.00", True)


@pytest.mark.parametrize(
    "body",
    [
        {"rate": "-1.00"},
        {"rate": "10.001"},
        {"weekdays": [7]},
        {"weekdays": []},
        {"date_to": "2031-03-01"},
        {"unexpected": True},
    ],
)
def test_an_invalid_update_is_a_422(api: TestClient, hotel: str, body: dict) -> None:
    payload = {
        "room_type_code": "DBL",
        "date_from": str(MONDAY),
        "date_to": str(SUNDAY),
        "rate": "100.00",
        **body,
    }

    assert update(api, hotel, **payload).status_code == 422  # type: ignore[attr-defined]


def test_more_than_a_year_in_one_update_is_a_422(api: TestClient, hotel: str) -> None:
    response = update(
        api,
        hotel,
        room_type_code="DBL",
        date_from=str(MONDAY),
        date_to=str(MONDAY + dt.timedelta(days=366)),
        rate="100.00",
    )

    assert response.status_code == 422  # type: ignore[attr-defined]


def test_an_unknown_room_type_is_a_404(api: TestClient, hotel: str) -> None:
    response = update(
        api, hotel, room_type_code="NOPE", date_from=str(MONDAY), date_to=str(MONDAY), rate="1"
    )

    assert response.status_code == 404  # type: ignore[attr-defined]


def test_staff_may_read_the_calendar_but_not_change_it(
    api: TestClient, hotel: str, engine: Engine
) -> None:
    staff = TestClient(api.app)
    token = register_and_login(staff, STAFF)
    grant_membership(engine, STAFF, hotel, "staff")
    staff.headers["Authorization"] = f"Bearer {token}"

    read = staff.get(
        f"/api/v1/hotels/{hotel}/rates",
        params={"date_from": str(MONDAY), "date_to": str(SUNDAY)},
    )
    change = staff.post(
        f"/api/v1/hotels/{hotel}/rates/updates",
        json={
            "room_type_code": "DBL",
            "date_from": str(MONDAY),
            "date_to": str(MONDAY),
            "rate": "1.00",
        },
    )

    assert read.status_code == 200
    assert change.status_code == 403


# --- what the calendar prices ---------------------------------------------------------------------


def test_a_new_booking_is_priced_from_the_calendar(api: TestClient, hotel: str) -> None:
    friday = MONDAY + dt.timedelta(days=4)
    update(api, hotel, room_type_code="DBL", date_from=str(friday), date_to=str(friday), rate="150")

    booking = book(api, hotel, "101", MONDAY + dt.timedelta(days=3), 2)

    rates = [night["rate"] for night in booking["rooms"][0]["nightly_rates"]]
    assert rates == ["100.00", "150.00"]
    assert booking["total_amount"] == "250.00"


def test_a_booking_keeps_the_rates_it_was_sold_at(api: TestClient, hotel: str) -> None:
    booking = book(api, hotel, "101", MONDAY, 1)
    update(api, hotel, room_type_code="DBL", date_from=str(MONDAY), date_to=str(MONDAY), rate="300")

    reread = api.get(f"/api/v1/hotels/{hotel}/bookings/{booking['public_id']}").json()

    assert reread["rooms"][0]["nightly_rates"][0]["rate"] == "100.00"
    assert reread["total_amount"] == "100.00"


def test_availability_quotes_the_stay_from_the_calendar(api: TestClient, hotel: str) -> None:
    saturday = MONDAY + dt.timedelta(days=5)
    update(
        api, hotel, room_type_code="DBL", date_from=str(saturday), date_to=str(saturday), rate="160"
    )

    response = api.get(
        f"/api/v1/hotels/{hotel}/availability",
        params={"check_in": str(MONDAY + dt.timedelta(days=4)), "check_out": str(SUNDAY)},
    )

    assert response.status_code == 200, response.text
    by_code = {entry["code"]: entry for entry in response.json()["room_types"]}
    assert by_code["DBL"]["stay_total"] == "260.00"
    assert by_code["DBL"]["average_nightly_rate"] == "130.00"
    assert by_code["STE"]["stay_total"] == "500.00"
    assert by_code["STE"]["average_nightly_rate"] == "250.00"


# --- suggestions ---------------------------------------------------------------------------------


def hotel_today() -> dt.date:
    return dt.datetime.now(ZoneInfo("Europe/Athens")).date()


def test_a_nearly_sold_out_night_is_suggested_a_raise(api: TestClient, hotel: str) -> None:
    night = hotel_today() + dt.timedelta(days=40)
    while night.weekday() in (4, 5):  # keep the weekend rule out of the way
        night += dt.timedelta(days=1)
    for room in ("101", "102", "103", "104"):
        book(api, hotel, room, night, 1)

    response = api.get(
        f"/api/v1/hotels/{hotel}/rates/suggestions",
        params={"date_from": str(night), "date_to": str(night)},
    )

    assert response.status_code == 200, response.text
    (suggestion,) = response.json()["suggestions"]
    assert suggestion["room_type_code"] == "DBL"
    assert suggestion["stay_date"] == str(night)
    assert (suggestion["current_rate"], suggestion["suggested_rate"]) == ("100.00", "120.00")
    assert suggestion["direction"] == "raise"
    assert (suggestion["rooms_sold"], suggestion["rooms_total"]) == (4, 4)
    assert suggestion["occupancy"] == "1.0000"
    assert suggestion["reason"].startswith("Nearly sold out")


def test_a_quiet_night_close_in_is_suggested_a_cut(api: TestClient, hotel: str) -> None:
    tomorrow = hotel_today() + dt.timedelta(days=1)

    response = api.get(
        f"/api/v1/hotels/{hotel}/rates/suggestions",
        params={"date_from": str(tomorrow), "date_to": str(tomorrow)},
    )

    by_code = {s["room_type_code"]: s for s in response.json()["suggestions"]}
    assert by_code["DBL"]["suggested_rate"] == "85.00"
    assert by_code["DBL"]["direction"] == "lower"
    assert by_code["STE"]["suggested_rate"] == "213.00"  # 212.50 rounds half up


def test_past_nights_get_no_suggestions(api: TestClient, hotel: str) -> None:
    last_week = hotel_today() - dt.timedelta(days=7)

    response = api.get(
        f"/api/v1/hotels/{hotel}/rates/suggestions",
        params={"date_from": str(last_week), "date_to": str(last_week + dt.timedelta(days=2))},
    )

    assert response.status_code == 200
    assert response.json()["suggestions"] == []


def test_applying_a_suggestion_makes_it_go_away(api: TestClient, hotel: str) -> None:
    tomorrow = hotel_today() + dt.timedelta(days=1)
    params = {"date_from": str(tomorrow), "date_to": str(tomorrow)}
    update(
        api, hotel, room_type_code="DBL", date_from=str(tomorrow), date_to=str(tomorrow), rate="85"
    )

    suggestions = api.get(f"/api/v1/hotels/{hotel}/rates/suggestions", params=params).json()

    assert "DBL" not in {s["room_type_code"] for s in suggestions["suggestions"]}


def test_suggestions_never_change_a_rate(api: TestClient, hotel: str) -> None:
    tomorrow = hotel_today() + dt.timedelta(days=1)
    api.get(
        f"/api/v1/hotels/{hotel}/rates/suggestions",
        params={"date_from": str(tomorrow), "date_to": str(tomorrow)},
    )

    assert nights_of(calendar(api, hotel, tomorrow, tomorrow), "DBL") == {
        str(tomorrow): ("100.00", False)
    }


def test_the_calendar_goes_with_its_room_type(api: TestClient, hotel: str, engine: Engine) -> None:
    update(api, hotel, room_type_code="STE", date_from=str(MONDAY), date_to=str(SUNDAY), rate="1")
    with sessionmaker(bind=engine, future=True)() as session:
        session.execute(sa.text("DELETE FROM rooms WHERE room_number = '501'"))
        session.execute(sa.text("DELETE FROM room_types WHERE code = 'STE'"))
        session.commit()
        remaining = session.execute(sa.text("SELECT count(*) FROM room_type_daily_rates")).scalar()

    assert remaining == 0


def test_a_rate_is_never_negative_in_the_database(
    engine: Engine, api: TestClient, hotel: str
) -> None:
    update(api, hotel, room_type_code="DBL", date_from=str(MONDAY), date_to=str(MONDAY), rate="10")
    with sessionmaker(bind=engine, future=True)() as session, pytest.raises(sa.exc.IntegrityError):
        session.execute(sa.text("UPDATE room_type_daily_rates SET rate = -1"))
        session.commit()


def test_the_rate_is_money(api: TestClient, hotel: str) -> None:
    update(
        api, hotel, room_type_code="DBL", date_from=str(MONDAY), date_to=str(MONDAY), rate="99.5"
    )

    rate, _ = nights_of(calendar(api, hotel, MONDAY, MONDAY), "DBL")[str(MONDAY)]
    assert Decimal(rate) == Decimal("99.50")
    assert rate == "99.50"
