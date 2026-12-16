"""Booking and guest search, filters and sorting, and the desk-friendly booking create.

Against real PostgreSQL, because every behaviour here is a query: ``ILIKE`` with escaped
wildcards, an ``EXISTS`` over the guest, inclusive date bounds and the overlap rule that the
front desk's "in house on a night" view relies on.
"""

from __future__ import annotations

import datetime as dt
import re
from collections.abc import Iterator
from decimal import Decimal

import pytest
import sqlalchemy as sa
from fastapi.testclient import TestClient
from sqlalchemy.engine import Engine
from sqlalchemy.orm import sessionmaker

from tests.integration.conftest import authenticated_client, requires_postgres

pytestmark = requires_postgres

SUITE_EMAIL = "booking-search@example.test"


@pytest.fixture
def api(engine: Engine) -> Iterator[TestClient]:
    client = authenticated_client(engine, email=SUITE_EMAIL)
    yield client
    with sessionmaker(bind=engine, future=True)() as cleanup:
        cleanup.execute(sa.text("TRUNCATE hotels RESTART IDENTITY CASCADE"))
        cleanup.commit()


def build_hotel(api: TestClient) -> str:
    hotel = api.post(
        "/api/v1/hotels",
        json={
            "slug": "search-hotel",
            "name": "Search Hotel",
            "address_line1": "1 Ermou",
            "city": "Athens",
            "country_code": "GR",
            "timezone": "Europe/Athens",
            "currency": "EUR",
        },
    ).json()["public_id"]
    api.post(
        f"/api/v1/hotels/{hotel}/room-types",
        json={
            "code": "DBL",
            "name": "Double",
            "max_occupancy": 3,
            "standard_occupancy": 2,
            "bed_count": 1,
            "base_price": "100.00",
            "currency": "EUR",
        },
    )
    for number in ("101", "102", "103"):
        api.post(f"/api/v1/hotels/{hotel}/room-types/DBL/rooms", json={"room_number": number})
    return str(hotel)


def make_guest(api: TestClient, hotel: str, first: str, last: str, email: str | None) -> str:
    body: dict[str, object] = {"first_name": first, "last_name": last}
    if email is not None:
        body["email"] = email
    response = api.post(f"/api/v1/hotels/{hotel}/guests", json=body)
    assert response.status_code == 201, response.text
    return str(response.json()["public_id"])


def book(
    api: TestClient,
    hotel: str,
    guest: str,
    *,
    room: str,
    check_in: dt.date,
    nights: int,
    status: str = "confirmed",
    source: str = "direct",
    reference: str | None = None,
    channel_reference: str | None = None,
) -> dict[str, object]:
    body: dict[str, object] = {
        "guest_public_id": guest,
        "check_in_date": str(check_in),
        "check_out_date": str(check_in + dt.timedelta(days=nights)),
        "status": status,
        "source": source,
        "rooms": [
            {
                "room_number": room,
                "nights": [
                    {"stay_date": str(check_in + dt.timedelta(days=offset))}
                    for offset in range(nights)
                ],
            }
        ],
    }
    if reference is not None:
        body["reference"] = reference
    if channel_reference is not None:
        body["channel_reference"] = channel_reference
    response = api.post(f"/api/v1/hotels/{hotel}/bookings", json=body)
    assert response.status_code == 201, response.text
    return dict(response.json())


def references(api: TestClient, hotel: str, **params: object) -> list[str]:
    response = api.get(f"/api/v1/hotels/{hotel}/bookings", params=params)
    assert response.status_code == 200, response.text
    return [str(item["reference"]) for item in response.json()["items"]]


@pytest.fixture
def seeded(api: TestClient) -> tuple[str, dict[str, str]]:
    """Four bookings with distinct guests, statuses, sources and dates."""
    hotel = build_hotel(api)
    ada = make_guest(api, hotel, "Ada", "Lovelace", "ada@example.com")
    alan = make_guest(api, hotel, "Alan", "Turing", "alan@example.com")
    grace = make_guest(api, hotel, "Grace", "Hopper", None)
    book(
        api,
        hotel,
        ada,
        room="101",
        check_in=dt.date(2026, 5, 1),
        nights=3,
        reference="ADA-1",
        status="checked_out",
    )
    book(
        api,
        hotel,
        alan,
        room="102",
        check_in=dt.date(2026, 5, 2),
        nights=2,
        reference="TUR_50%",
        source="booking_com",
        channel_reference="BDC-777",
    )
    book(
        api,
        hotel,
        grace,
        room="103",
        check_in=dt.date(2026, 5, 10),
        nights=1,
        reference="HOP-9",
        status="pending",
    )
    book(
        api,
        hotel,
        ada,
        room="101",
        check_in=dt.date(2026, 5, 20),
        nights=2,
        reference="ADA-2",
        status="cancelled",
        source="phone",
    )
    return hotel, {"ada": ada, "alan": alan, "grace": grace}


def test_without_filters_the_list_is_every_booking_newest_arrival_first(
    api: TestClient, seeded: tuple[str, dict[str, str]]
) -> None:
    hotel, _ = seeded
    assert references(api, hotel) == ["ADA-2", "HOP-9", "TUR_50%", "ADA-1"]


def test_text_matches_the_guest_name_case_insensitively(
    api: TestClient, seeded: tuple[str, dict[str, str]]
) -> None:
    hotel, _ = seeded
    assert references(api, hotel, q="lovelace") == ["ADA-2", "ADA-1"]
    assert references(api, hotel, q="ada love") == ["ADA-2", "ADA-1"]


def test_text_matches_the_guest_email_reference_and_channel_reference(
    api: TestClient, seeded: tuple[str, dict[str, str]]
) -> None:
    hotel, _ = seeded
    assert references(api, hotel, q="alan@example") == ["TUR_50%"]
    assert references(api, hotel, q="hop-9") == ["HOP-9"]
    assert references(api, hotel, q="BDC-777") == ["TUR_50%"]


def test_like_wildcards_in_the_text_are_literal(
    api: TestClient, seeded: tuple[str, dict[str, str]]
) -> None:
    """``_`` and ``%`` are characters to find, not wildcards that match everything."""
    hotel, _ = seeded
    assert references(api, hotel, q="_50%") == ["TUR_50%"]
    assert references(api, hotel, q="%") == ["TUR_50%"]
    assert references(api, hotel, q="R_5") == ["TUR_50%"]
    assert references(api, hotel, q="A_A") == []


def test_statuses_and_sources_filter_and_repeat(
    api: TestClient, seeded: tuple[str, dict[str, str]]
) -> None:
    hotel, _ = seeded
    assert references(api, hotel, status="pending") == ["HOP-9"]
    assert references(api, hotel, status=["pending", "cancelled"]) == ["ADA-2", "HOP-9"]
    assert references(api, hotel, source="booking_com") == ["TUR_50%"]
    assert references(api, hotel, source=["phone", "booking_com"]) == ["ADA-2", "TUR_50%"]


def test_arrival_and_departure_bounds_are_inclusive(
    api: TestClient, seeded: tuple[str, dict[str, str]]
) -> None:
    hotel, _ = seeded
    assert references(api, hotel, check_in_from="2026-05-02", check_in_to="2026-05-10") == [
        "HOP-9",
        "TUR_50%",
    ]
    # ADA-1 leaves on 4 May, TUR_50% on 4 May as well.
    assert references(api, hotel, check_out_from="2026-05-04", check_out_to="2026-05-04") == [
        "TUR_50%",
        "ADA-1",
    ]


def test_a_stay_range_selects_bookings_occupying_a_night_in_it(
    api: TestClient, seeded: tuple[str, dict[str, str]]
) -> None:
    """The night of 3 May is occupied by ADA-1 (1-4 May) and TUR_50% (2-4 May); the night of
    4 May by nobody, because both check out that morning."""
    hotel, _ = seeded
    assert references(api, hotel, stay_from="2026-05-03", stay_to="2026-05-03") == [
        "TUR_50%",
        "ADA-1",
    ]
    assert references(api, hotel, stay_from="2026-05-04", stay_to="2026-05-04") == []


def test_filters_combine_and_the_total_counts_every_match(
    api: TestClient, seeded: tuple[str, dict[str, str]]
) -> None:
    hotel, _ = seeded
    response = api.get(
        f"/api/v1/hotels/{hotel}/bookings",
        params={"q": "ada", "status": "cancelled", "page_size": 1},
    )
    body = response.json()
    assert [item["reference"] for item in body["items"]] == ["ADA-2"]
    assert body["total"] == 1

    paged = api.get(f"/api/v1/hotels/{hotel}/bookings", params={"q": "ada", "page_size": 1})
    assert paged.json()["total"] == 2
    assert paged.json()["pages"] == 2


def test_sorting_by_arrival_ascending_and_by_booking_time(
    api: TestClient, seeded: tuple[str, dict[str, str]]
) -> None:
    hotel, _ = seeded
    assert references(api, hotel, sort="check_in_asc") == ["ADA-1", "TUR_50%", "HOP-9", "ADA-2"]
    # Booked in the order the fixture created them; the newest first.
    assert references(api, hotel, sort="booked_desc") == ["ADA-2", "HOP-9", "TUR_50%", "ADA-1"]


@pytest.mark.parametrize(
    ("start", "end"),
    [
        ("check_in_from", "check_in_to"),
        ("check_out_from", "check_out_to"),
        ("stay_from", "stay_to"),
    ],
)
def test_a_reversed_range_is_refused_rather_than_answered_empty(
    api: TestClient, seeded: tuple[str, dict[str, str]], start: str, end: str
) -> None:
    hotel, _ = seeded
    response = api.get(
        f"/api/v1/hotels/{hotel}/bookings", params={start: "2026-05-10", end: "2026-05-01"}
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_an_unknown_status_or_sort_is_refused(
    api: TestClient, seeded: tuple[str, dict[str, str]]
) -> None:
    hotel, _ = seeded
    assert (
        api.get(f"/api/v1/hotels/{hotel}/bookings", params={"status": "booked"}).status_code == 422
    )
    assert api.get(f"/api/v1/hotels/{hotel}/bookings", params={"sort": "price"}).status_code == 422


def test_every_booking_names_its_booker(
    api: TestClient, seeded: tuple[str, dict[str, str]]
) -> None:
    hotel, _ = seeded
    items = api.get(f"/api/v1/hotels/{hotel}/bookings", params={"q": "HOP-9"}).json()["items"]
    assert items[0]["guest_name"] == "Grace Hopper"


def test_search_is_scoped_to_the_hotel(api: TestClient, seeded: tuple[str, dict[str, str]]) -> None:
    hotel, _ = seeded
    other = api.post(
        "/api/v1/hotels",
        json={
            "slug": "other-hotel",
            "name": "Other",
            "address_line1": "2 Ermou",
            "city": "Athens",
            "country_code": "GR",
            "timezone": "Europe/Athens",
            "currency": "EUR",
        },
    ).json()["public_id"]
    assert references(api, str(other), q="lovelace") == []
    assert references(api, hotel, q="lovelace") == ["ADA-2", "ADA-1"]


# --- the desk-friendly create --------------------------------------------------------------


def test_a_booking_without_reference_total_or_currency_is_completed_by_the_server(
    api: TestClient,
) -> None:
    hotel = build_hotel(api)
    guest = make_guest(api, hotel, "Ada", "Lovelace", None)
    created = book(api, hotel, guest, room="101", check_in=dt.date(2026, 6, 1), nights=3)

    assert re.fullmatch(r"[0-9A-HJKMNP-TV-Z]{4}-[0-9A-HJKMNP-TV-Z]{4}", str(created["reference"]))
    assert created["currency"] == "EUR"
    # Three nights at the room type's base price of 100.00.
    assert Decimal(str(created["total_amount"])) == Decimal("300.00")
    assert created["guest_name"] == "Ada Lovelace"


def test_two_generated_references_differ(api: TestClient) -> None:
    hotel = build_hotel(api)
    guest = make_guest(api, hotel, "Ada", "Lovelace", None)
    first = book(api, hotel, guest, room="101", check_in=dt.date(2026, 6, 1), nights=1)
    second = book(api, hotel, guest, room="102", check_in=dt.date(2026, 6, 1), nights=1)
    assert first["reference"] != second["reference"]


def test_a_stated_total_and_reference_are_kept(api: TestClient) -> None:
    """A negotiated figure is still the contracted total (approved decision 10)."""
    hotel = build_hotel(api)
    guest = make_guest(api, hotel, "Ada", "Lovelace", None)
    response = api.post(
        f"/api/v1/hotels/{hotel}/bookings",
        json={
            "guest_public_id": guest,
            "reference": "DESK-1",
            "check_in_date": "2026-06-01",
            "check_out_date": "2026-06-03",
            "total_amount": "180.00",
            "rooms": [
                {
                    "room_number": "101",
                    "nights": [{"stay_date": "2026-06-01"}, {"stay_date": "2026-06-02"}],
                }
            ],
        },
    )
    assert response.status_code == 201, response.text
    assert response.json()["reference"] == "DESK-1"
    assert Decimal(response.json()["total_amount"]) == Decimal("180.00")


# --- guests ----------------------------------------------------------------------------------


def test_guests_are_searched_by_name_email_and_phone(api: TestClient) -> None:
    hotel = build_hotel(api)
    make_guest(api, hotel, "Ada", "Lovelace", "ada@example.com")
    make_guest(api, hotel, "Alan", "Turing", "alan@example.com")
    api.post(
        f"/api/v1/hotels/{hotel}/guests",
        json={"first_name": "Grace", "last_name": "Hopper", "phone": "+30 210 555 0101"},
    )

    def names(**params: object) -> list[str]:
        response = api.get(f"/api/v1/hotels/{hotel}/guests", params=params)
        assert response.status_code == 200, response.text
        return [item["last_name"] for item in response.json()["items"]]

    assert names() == ["Hopper", "Lovelace", "Turing"]
    assert names(q="ADA") == ["Lovelace"]
    assert names(q="alan turing") == ["Turing"]
    assert names(q="@example.com") == ["Lovelace", "Turing"]
    assert names(q="555 0101") == ["Hopper"]
    assert names(q="nobody") == []
    total = api.get(f"/api/v1/hotels/{hotel}/guests", params={"q": "a"}).json()["total"]
    assert total == 3
