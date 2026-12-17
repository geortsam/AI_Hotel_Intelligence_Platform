"""A guest is checked in, or recorded as a no-show, on the arrival day or after it (Stage MR).

Both moves say what happened on that day, so neither can be said before it. Checked in early, a
stay would sit in the front desk's in-house list while its room may still be another guest's;
marked a no-show early, a guest who may yet arrive loses the room. ``confirmed -> checked_in``
and ``confirmed -> no_show`` are refused with 409 before the arrival day, in the hotel's own
calendar (Europe/Athens here), read through the booking service's clock, which these tests fix
at an instant. Every other move, and every move on or after the arrival day, is as it was.
"""

from __future__ import annotations

import datetime as dt
import uuid
from collections.abc import Iterator

import pytest
import sqlalchemy as sa
from fastapi.testclient import TestClient
from httpx import Response
from sqlalchemy.engine import Engine
from sqlalchemy.orm import sessionmaker

import app.services.booking as booking_module
from tests.integration.conftest import authenticated_client, requires_postgres

pytestmark = requires_postgres

SUITE_EMAIL = "arrival-day@example.test"
D = dt.date

#: 22:30 UTC on 20 September is 01:30 on 21 September in Athens (UTC+3 in summer): the hotel's
#: today is the 21st while UTC's is still the 20th.
INSTANT = dt.datetime(2026, 9, 20, 22, 30, tzinfo=dt.UTC)
TODAY = D(2026, 9, 21)
TOMORROW = TODAY + dt.timedelta(days=1)
YESTERDAY = TODAY - dt.timedelta(days=1)
#: The two moves the arrival day governs.
ARRIVAL_MOVES = ["checked_in", "no_show"]


def days(first: dt.date, nights: int) -> list[dt.date]:
    return [first + dt.timedelta(days=n) for n in range(nights)]


# --- setup -----------------------------------------------------------------------------------


@pytest.fixture(autouse=True)
def hotel_today(monkeypatch: pytest.MonkeyPatch) -> None:
    """Every request's booking service reads this instant as "now"."""
    monkeypatch.setattr(booking_module, "utc_now", lambda: INSTANT)


@pytest.fixture
def api(engine: Engine) -> Iterator[TestClient]:
    client = authenticated_client(engine, email=SUITE_EMAIL)
    yield client
    with sessionmaker(bind=engine, future=True)() as cleanup:
        cleanup.execute(sa.text("TRUNCATE hotels RESTART IDENTITY CASCADE"))
        cleanup.execute(sa.text("TRUNCATE users RESTART IDENTITY CASCADE"))
        cleanup.commit()


@pytest.fixture
def hotel(api: TestClient) -> str:
    hotel = str(
        api.post(
            "/api/v1/hotels",
            json={
                "slug": "arrival-day",
                "name": "Arrival Day",
                "address_line1": "1 Ermou",
                "city": "Athens",
                "country_code": "GR",
                "timezone": "Europe/Athens",
                "currency": "EUR",
            },
        ).json()["public_id"]
    )
    created = api.post(
        f"/api/v1/hotels/{hotel}/room-types",
        json={
            "code": "DLX",
            "name": "Deluxe",
            "max_occupancy": 4,
            "standard_occupancy": 2,
            "bed_count": 1,
            "base_price": "120.00",
            "currency": "EUR",
        },
    )
    assert created.status_code == 201, created.text
    room = api.post(f"/api/v1/hotels/{hotel}/room-types/DLX/rooms", json={"room_number": "101"})
    assert room.status_code == 201, room.text
    return hotel


def book(
    api: TestClient, hotel: str, check_in: dt.date, nights: int = 3, *, status: str = "confirmed"
) -> str:
    guest = api.post(
        f"/api/v1/hotels/{hotel}/guests", json={"first_name": "Ada", "last_name": "Lovelace"}
    ).json()["public_id"]
    response = api.post(
        f"/api/v1/hotels/{hotel}/bookings",
        json={
            "guest_public_id": guest,
            "reference": f"BK-{uuid.uuid4().hex[:8].upper()}",
            "check_in_date": str(check_in),
            "check_out_date": str(check_in + dt.timedelta(days=nights)),
            "status": status,
            "total_amount": "360.00",
            "currency": "EUR",
            "rooms": [
                {
                    "room_number": "101",
                    "nights": [{"stay_date": str(day)} for day in days(check_in, nights)],
                }
            ],
        },
    )
    assert response.status_code == 201, response.text
    return str(response.json()["public_id"])


def url(hotel: str, booking: str) -> str:
    return f"/api/v1/hotels/{hotel}/bookings/{booking}"


def move(api: TestClient, hotel: str, booking: str, status: str) -> Response:
    return api.patch(url(hotel, booking), json={"status": status})


def status_of(api: TestClient, hotel: str, booking: str) -> str:
    return str(api.get(url(hotel, booking)).json()["status"])


# --- before the arrival day ------------------------------------------------------------------


@pytest.mark.parametrize("status", ARRIVAL_MOVES)
def test_a_stay_arriving_tomorrow_cannot_be_moved_today(
    api: TestClient, hotel: str, status: str
) -> None:
    booking = book(api, hotel, TOMORROW)

    response = move(api, hotel, booking, status)

    assert response.status_code == 409, response.text
    assert response.json()["error"]["message"].startswith(
        f"This stay arrives on {TOMORROW.isoformat()}, after the hotel's today "
        f"({TODAY.isoformat()});"
    )
    assert status_of(api, hotel, booking) == "confirmed"


def test_the_refusal_names_the_move_it_refused(api: TestClient, hotel: str) -> None:
    booking = book(api, hotel, TOMORROW)

    checked_in = move(api, hotel, booking, "checked_in").json()["error"]["message"]
    no_show = move(api, hotel, booking, "no_show").json()["error"]["message"]

    assert "it can be checked in from that day on." in checked_in
    assert "it can be recorded as a no-show from that day on." in no_show
    assert checked_in.endswith("For an earlier arrival, change the stay's dates first.")


def test_a_refused_arrival_records_nothing(api: TestClient, hotel: str, engine: Engine) -> None:
    booking = book(api, hotel, TOMORROW)

    assert move(api, hotel, booking, "checked_in").status_code == 409

    with sessionmaker(bind=engine, future=True)() as session:
        changed = session.scalar(
            sa.text("SELECT count(*) FROM audit_events WHERE action = 'booking.status_changed'")
        )
    assert changed == 0


# --- on and after it -------------------------------------------------------------------------


@pytest.mark.parametrize("status", ARRIVAL_MOVES)
def test_the_arrival_day_is_the_hotels_not_utcs(api: TestClient, hotel: str, status: str) -> None:
    """At this instant UTC is still on the 20th; the hotel is on the 21st, the arrival day."""
    booking = book(api, hotel, TODAY)

    response = move(api, hotel, booking, status)

    assert response.status_code == 200, response.text
    assert response.json()["status"] == status


@pytest.mark.parametrize("status", ARRIVAL_MOVES)
def test_a_late_arrival_is_as_it_was(api: TestClient, hotel: str, status: str) -> None:
    booking = book(api, hotel, YESTERDAY)

    assert move(api, hotel, booking, status).status_code == 200
    assert status_of(api, hotel, booking) == status


# --- what the rule does not touch ------------------------------------------------------------


def test_confirming_and_cancelling_a_stay_ahead_are_as_they_were(
    api: TestClient, hotel: str
) -> None:
    booking = book(api, hotel, TOMORROW, status="pending")

    assert move(api, hotel, booking, "confirmed").status_code == 200
    assert move(api, hotel, booking, "confirmed").status_code == 200  # the idempotent no-op
    assert move(api, hotel, booking, "cancelled").status_code == 200


def test_bringing_the_stay_forward_makes_it_due(api: TestClient, hotel: str) -> None:
    """What the refusal says to do: give the stay today's date, then check the guest in."""
    booking = book(api, hotel, TOMORROW)
    assert move(api, hotel, booking, "checked_in").status_code == 409

    moved = api.patch(
        f"{url(hotel, booking)}/stay",
        json={
            "check_in_date": str(TODAY),
            "check_out_date": str(TODAY + dt.timedelta(days=3)),
            "rooms": [
                {"room_number": "101", "nights": [{"stay_date": str(d)} for d in days(TODAY, 3)]}
            ],
        },
    )
    assert moved.status_code == 200, moved.text

    assert move(api, hotel, booking, "checked_in").status_code == 200
    assert status_of(api, hotel, booking) == "checked_in"
