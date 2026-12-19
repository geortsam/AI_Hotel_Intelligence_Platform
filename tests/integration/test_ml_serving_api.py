"""The demand-model endpoint against real PostgreSQL, where the claims can be attacked.

The pure rules -- feature order, artifact refusals, load-once, no training -- are in
``tests/backend/test_ml_serving.py`` and need no database. What needs one is everything this
file covers, and none of it could be checked honestly against SQLite:

* **Tenant isolation.** Two hotels hold history over the SAME dates in the SAME tables. One
  hotel's prediction must not move when the other's history is enlarged, and a hotel with no
  history of its own must be refused rather than answered from its neighbour's rows.
* **Authorization.** A non-member and an unknown hotel must produce the same 404, byte for
  byte, or the endpoint becomes an existence oracle for the whole estate.
* **Leakage.** A prediction is taken, bookings are then created *inside the horizon* -- on the
  target day itself and on the six days before it -- and the same prediction is taken again. It
  must be identical, while a query proves the writes really happened.
* **Feature acquisition.** One grouped query for a 22-day window, counted at the driver, not
  twenty-two.
* **Observation** (migration 0016). A lag day inside a declared span with no occupied nights is
  an observed zero and is scored; a lag day outside every span is unknown and refused. Both
  ends of a span are inclusive, and one day short at either end is a refusal.

**All data here is test fixture data**, created in the disposable database this suite is given
and truncated with it. The Stage 5.17 guard refuses an unsafe target before a statement runs.
"""

from __future__ import annotations

import datetime as dt
import uuid
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
import sqlalchemy as sa
from fastapi.testclient import TestClient
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.ml import artifact_store
from app.ml.artifact_store import ArtifactLocation
from app.ml.serving import APPROVED_MODEL, build_feature_values
from app.models.hotel import Hotel
from app.models.room import Room, RoomType
from tests.artifact_builder import build_artifact, rewrite
from tests.integration.conftest import (
    allocate_room,
    authenticated_client,
    create_test_app,
    declare_observation,
    grant_membership,
    make_booking,
    make_guest,
    make_hotel,
    make_room,
    make_room_type,
    observe,
    price_nights,
    requires_postgres,
)

pytestmark = requires_postgres

SUITE_EMAIL = "ml-serving@example.test"
OTHER_EMAIL = "ml-serving-other@example.test"

#: A fixed anchor, so every date below is arithmetic rather than "whatever today is".
TARGET = dt.date(2026, 6, 1)
#: The window the model's three lags reach across: 28 days back, ending at the cutoff.
FIRST_NIGHT = TARGET - dt.timedelta(days=28)
LAST_NIGHT = TARGET - dt.timedelta(days=7)
NIGHTS = (LAST_NIGHT - FIRST_NIGHT).days + 1

#: Two occupancy levels the model scores DIFFERENTLY, which is what lets a leak be detected.
#:
#: The model served until Stage SF binned its features on a training set whose daily demand runs
#: to the hundreds, so everything from 1 to roughly 40 room nights a night scored identically and
#: a suite seeded at 5 against 40 would have compared two equal numbers. The scale-free model
#: answers on each hotel's own scale
#: (``tests/backend/test_ml_serving.py::test_the_model_answers_on_each_hotels_own_scale``), but
#: the isolation test below still asserts the two levels differ before it asserts anything else:
#: that is the precondition of the comparison, whichever model is served.
QUIET_ROOMS = 5
BUSY_ROOMS = 60


# --- the artifact -------------------------------------------------------------------------------


@pytest.fixture(scope="module", autouse=True)
def serving_artifact(tmp_path_factory: pytest.TempPathFactory) -> Iterator[ArtifactLocation]:
    """One real artifact for the module, built rather than read from the working tree.

    Module-scoped and NOT reconfigured per test, so ``load_count`` means what it says: the
    number of times this process has actually read and deserialised an artifact.
    """
    location = build_artifact(tmp_path_factory.mktemp("serving-artifact"))
    artifact_store.configure(location)
    yield location
    artifact_store.configure(None)


# --- seeding ------------------------------------------------------------------------------------


def occupy(
    session: Session,
    hotel: Hotel,
    room: Room,
    *,
    first: dt.date,
    nights: int,
) -> None:
    """One complete booking occupying *room* for *nights* consecutive nights.

    One booking per room rather than one per night: the night rows are what the target counts,
    and a booking that covers a whole span produces them in a single insert batch. Complete on
    purpose -- migration 0004's deferred trigger refuses a booking whose night set has a hole,
    so a gap in a hotel's history is made by leaving a gap BETWEEN bookings.
    """
    guest = make_guest(session, hotel)
    booking = make_booking(
        session,
        hotel,
        guest,
        check_in=first,
        check_out=first + dt.timedelta(days=nights),
        status="checked_out",
    )
    # Long before the cutoff, so nothing here depends on when the fixture happened to run.
    booking.booked_at = dt.datetime.combine(
        first - dt.timedelta(days=90), dt.time(12), tzinfo=dt.UTC
    )
    session.flush()
    allocation = allocate_room(session, booking, room)
    price_nights(session, allocation, ["100.00"] * nights)


#: The span every seeded hotel declares unless a test says otherwise: complete from the first
#: night through the target itself, so the horizon is observed too and the leakage test below
#: proves the cutoff -- not a missing declaration -- keeps those nights out.
OBSERVED = (FIRST_NIGHT, TARGET)


def seed_hotel(
    session: Session,
    *,
    slug: str,
    rooms: int,
    spans: list[tuple[dt.date, int]] | None = None,
    observed: list[tuple[dt.date, dt.date]] | None = None,
) -> Hotel:
    """A hotel with *rooms* rooms occupied across every span, its *observed* spans declared,
    committed.

    Committed rather than flushed: the API under test reads through its own session, and a
    write that is only flushed is invisible to it.
    """
    hotel = make_hotel(session, slug=slug)
    room_type = make_room_type(session, hotel)
    for index in range(rooms):
        room = make_room(session, hotel, room_type, number=f"{101 + index}")
        for first, nights in spans or [(FIRST_NIGHT, NIGHTS)]:
            occupy(session, hotel, room, first=first, nights=nights)
    for observed_from, observed_to in [OBSERVED] if observed is None else observed:
        observe(session, hotel, observed_from, observed_to)
    session.commit()
    return hotel


def member_client(engine: Engine, hotel: Hotel, *, email: str, role: str = "owner") -> TestClient:
    client = authenticated_client(engine, email=email)
    grant_membership(engine, email, str(hotel.public_id), role)
    return client


def url(hotel: Hotel | uuid.UUID) -> str:
    public_id = hotel.public_id if isinstance(hotel, Hotel) else hotel
    return f"/api/v1/hotels/{public_id}/ml/demand-forecast"


def params(**overrides: object) -> dict[str, object]:
    return {"target_date": str(TARGET), **overrides}


def expected_prediction(level: int) -> float:
    """What the approved model returns for a flat history at *level* rooms per night.

    Computed here through the same artifact the API holds, from features built by hand. It is
    the independent half of the isolation claim: the API's number must equal the number this
    hotel's OWN history produces, not merely differ from its neighbour's.
    """
    history = {TARGET - dt.timedelta(days=offset): level for offset in range(7, 7 + NIGHTS)}
    return artifact_store.predict_room_nights(
        artifact_store.approved_model(),
        hotel_public_id=uuid.uuid4(),
        target_date=TARGET,
        features=build_feature_values(history, TARGET),
    )


# --- fixtures -----------------------------------------------------------------------------------


@pytest.fixture
def quiet(session: Session) -> Hotel:
    return seed_hotel(session, slug="ml-quiet", rooms=QUIET_ROOMS)


@pytest.fixture
def api(engine: Engine, quiet: Hotel) -> TestClient:
    return member_client(engine, quiet, email=SUITE_EMAIL)


# --- the happy path -----------------------------------------------------------------------------


def test_a_member_gets_a_prediction_with_its_full_provenance(api: TestClient, quiet: Hotel) -> None:
    response = api.get(url(quiet), params=params())

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["hotel_public_id"] == str(quiet.public_id)
    assert body["target_date"] == str(TARGET)
    assert body["forecast_horizon_days"] == 7
    assert body["cutoff_date"] == str(LAST_NIGHT)
    assert body["prediction_cutoff"] == "2026-05-26T00:00:00Z"
    assert isinstance(body["predicted_room_nights"], float)
    assert body["features_used"] == list(APPROVED_MODEL.feature_columns)
    assert body["model"] == {
        "model_name": "demand_baseline",
        "model_version": "demand_baseline_v2",
        "feature_version": "v1",
        "dataset_version": "v1",
        "status": "offline_research_candidate",
        "production_ready": False,
        "methodology": body["model"]["methodology"],
    }
    assert "gradient" in body["model"]["methodology"].lower()


def test_the_number_is_the_one_this_hotels_own_history_produces(
    api: TestClient, quiet: Hotel
) -> None:
    """Not "a number": the number. Computed independently from the seeded level."""
    body = api.get(url(quiet), params=params()).json()

    assert body["predicted_room_nights"] == expected_prediction(QUIET_ROOMS)


def test_an_estimate_above_the_rooms_in_service_is_flagged_and_the_number_is_unchanged(
    engine: Engine, session: Session
) -> None:
    """The capacity report (docs/ml-serving.md §9). A hotel that has taken three of its five rooms
    out of service still has five rooms' worth of history, which is what the model reads, so the
    estimate is above the two rooms it can now sell. The response says so; the number, and the
    stored row, do not move -- the model is uncapped by contract, whichever model is served."""
    hotel = seed_hotel(session, slug="ml-retiring", rooms=QUIET_ROOMS)
    retired = session.execute(
        sa.select(Room).where(Room.hotel_id == hotel.id).order_by(Room.room_number).limit(3)
    ).scalars()
    for room in retired:
        room.is_active = False
    session.commit()
    client = member_client(engine, hotel, email="retiring@example.test")

    body = client.get(url(hotel), params=params()).json()

    assert body["available_room_nights"] == QUIET_ROOMS - 3
    assert body["predicted_room_nights"] == expected_prediction(QUIET_ROOMS)
    assert body["predicted_room_nights"] > QUIET_ROOMS - 3
    assert body["exceeds_capacity"] is True
    stored = session.execute(
        sa.text(
            "SELECT predicted_room_nights FROM demand_predictions "
            "WHERE target_date = :t AND hotel_id = :hotel"
        ),
        {"t": TARGET, "hotel": hotel.id},
    ).scalar_one()
    assert stored == body["predicted_room_nights"]


def test_a_small_hotel_is_forecast_on_its_own_scale(api: TestClient, quiet: Hotel) -> None:
    """The Stage SF fix, through the API: five rooms full every night forecasts about five --
    not the ~166 the v1 model answered for any history this small."""
    body = api.get(url(quiet), params=params()).json()

    assert body["predicted_room_nights"] == expected_prediction(QUIET_ROOMS)
    assert QUIET_ROOMS / 2 < body["predicted_room_nights"] < QUIET_ROOMS * 2


def test_capacity_is_the_active_rooms_and_a_larger_hotel_is_within_it(
    engine: Engine, session: Session
) -> None:
    """Idle active rooms count, an inactive room does not -- the analytics layer's own rule."""
    hotel = seed_hotel(session, slug="ml-roomy", rooms=BUSY_ROOMS)
    idle = make_room_type(session, hotel, code="IDL")
    for index in range(150):
        make_room(session, hotel, idle, number=f"9{index:03d}")
    retired = make_room(session, hotel, idle, number="RETIRED")
    retired.is_active = False
    session.commit()
    client = member_client(engine, hotel, email="roomy@example.test")

    body = client.get(url(hotel), params=params()).json()

    assert body["available_room_nights"] == BUSY_ROOMS + 150
    assert body["predicted_room_nights"] == expected_prediction(BUSY_ROOMS)
    assert body["predicted_room_nights"] <= BUSY_ROOMS + 150
    assert body["exceeds_capacity"] is False


def test_the_response_carries_no_internal_identifier(api: TestClient, quiet: Hotel) -> None:
    response = api.get(url(quiet), params=params())
    body = response.json()

    assert set(body) == {
        "hotel_public_id",
        "target_date",
        "forecast_horizon_days",
        "cutoff_date",
        "prediction_cutoff",
        "predicted_room_nights",
        "available_room_nights",
        "exceeds_capacity",
        "model",
        "features_used",
    }
    assert [key for key in body if key.endswith("_id")] == ["hotel_public_id"]
    assert body["hotel_public_id"] == str(quiet.public_id)
    for banned in ("hotel_id", "guest_id", "booking_id", "room_id", '"id"'):
        assert banned not in response.text, banned


def test_a_viewer_may_read_the_forecast(engine: Engine, quiet: Hotel) -> None:
    """The lowest role is enough. This is a read of the hotel's own operational data, on the
    same footing as the analytics and intelligence routes beside it."""
    viewer = member_client(engine, quiet, email=OTHER_EMAIL, role="viewer")

    assert viewer.get(url(quiet), params=params()).status_code == 200


# --- authorization and tenant isolation -----------------------------------------------------------


def test_an_unauthenticated_request_is_refused(engine: Engine, quiet: Hotel) -> None:
    anonymous = TestClient(create_test_app(engine))

    response = anonymous.get(url(quiet), params=params())

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "INVALID_TOKEN"


def test_a_non_member_and_an_unknown_hotel_are_indistinguishable(
    engine: Engine, quiet: Hotel
) -> None:
    """A 403 for a non-member would confirm the property exists, which is the one thing hotel
    isolation may never do."""
    stranger = authenticated_client(engine, email=OTHER_EMAIL)

    refused = stranger.get(url(quiet), params=params())
    unknown = stranger.get(url(uuid.uuid4()), params=params())

    assert refused.status_code == unknown.status_code == 404
    assert refused.json() == unknown.json()
    assert refused.json()["error"]["message"] == "Hotel not found."


def test_a_member_of_one_hotel_cannot_reach_another(
    engine: Engine, session: Session, quiet: Hotel
) -> None:
    busy = seed_hotel(session, slug="ml-busy", rooms=BUSY_ROOMS)
    client = member_client(engine, quiet, email=SUITE_EMAIL)

    assert client.get(url(quiet), params=params()).status_code == 200
    assert client.get(url(busy), params=params()).status_code == 404


def test_a_hotel_with_no_history_is_refused_while_its_neighbour_has_plenty(
    engine: Engine, session: Session
) -> None:
    """The sharpest isolation test available: the two hotels share the tables and the dates,
    and one of them must still be unanswerable. The empty hotel declares nothing, so none of its
    dates is observed -- and its neighbour's declaration is not borrowed either."""
    seed_hotel(session, slug="ml-neighbour", rooms=BUSY_ROOMS)
    empty = make_hotel(session, slug="ml-empty")
    make_room_type(session, empty)
    session.commit()
    client = member_client(engine, empty, email=SUITE_EMAIL)

    response = client.get(url(empty), params=params())

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "INSUFFICIENT_HISTORY"


def test_one_hotels_history_never_reaches_anothers_prediction(
    engine: Engine, session: Session, quiet: Hotel
) -> None:
    """Each hotel's number is the one its own history produces, and neither is the other's."""
    busy = seed_hotel(session, slug="ml-busy", rooms=BUSY_ROOMS)
    client = member_client(engine, quiet, email=SUITE_EMAIL)
    grant_membership(engine, SUITE_EMAIL, str(busy.public_id), "owner")

    quiet_value = client.get(url(quiet), params=params()).json()["predicted_room_nights"]
    busy_value = client.get(url(busy), params=params()).json()["predicted_room_nights"]

    assert expected_prediction(QUIET_ROOMS) != expected_prediction(BUSY_ROOMS), (
        "the two seeded levels score identically, so this test could not detect a leak"
    )
    assert quiet_value == expected_prediction(QUIET_ROOMS)
    assert busy_value == expected_prediction(BUSY_ROOMS)


def test_enlarging_one_hotel_does_not_move_anothers_prediction(
    engine: Engine, session: Session, quiet: Hotel
) -> None:
    before_neighbour = member_client(engine, quiet, email=SUITE_EMAIL)
    before = before_neighbour.get(url(quiet), params=params()).content

    busy = seed_hotel(session, slug="ml-loud", rooms=BUSY_ROOMS)
    after = before_neighbour.get(url(quiet), params=params()).content

    written = session.execute(
        sa.text("SELECT count(*) FROM booking_room_nights WHERE hotel_id = :hotel"),
        {"hotel": busy.id},
    ).scalar_one()

    assert written > 0, "the neighbour's history was never written, so this proves nothing"
    assert after == before


# --- leakage --------------------------------------------------------------------------------------


def test_bookings_inside_the_horizon_cannot_change_the_prediction(
    api: TestClient, session: Session, quiet: Hotel
) -> None:
    """Writes on the target day and on every day between the cutoff and it. None may be read.

    The rooms added to hold those bookings DO change the capacity report, as they should: it is
    the hotel's current active rooms, reported beside the prediction and never an input to it.
    Everything else in the response must be byte-for-byte what it was."""
    capacity_report = ("available_room_nights", "exceeds_capacity")
    first = api.get(url(quiet), params=params()).json()
    before = {k: v for k, v in first.items() if k not in capacity_report}

    room_type = session.execute(
        sa.select(RoomType).where(RoomType.hotel_id == quiet.id)
    ).scalar_one()
    for index in range(3):
        room = make_room(session, quiet, room_type, number=f"9{index:02d}")
        occupy(session, quiet, room, first=LAST_NIGHT + dt.timedelta(days=1), nights=7)
    session.commit()

    written = session.execute(
        sa.text(
            "SELECT count(*) FROM booking_room_nights "
            "WHERE hotel_id = :hotel AND stay_date > :cutoff"
        ),
        {"hotel": quiet.id, "cutoff": LAST_NIGHT},
    ).scalar_one()

    assert written == 21, "the horizon was not populated, so this proves nothing"
    after = api.get(url(quiet), params=params()).json()
    assert {k: v for k, v in after.items() if k not in capacity_report} == before
    assert first["available_room_nights"] == QUIET_ROOMS
    assert after["available_room_nights"] == QUIET_ROOMS + 3


def test_the_cutoff_is_seven_days_before_the_target_and_is_utc(
    api: TestClient, quiet: Hotel
) -> None:
    body = api.get(url(quiet), params=params()).json()

    cutoff = dt.datetime.fromisoformat(body["prediction_cutoff"])
    assert cutoff.utcoffset() == dt.timedelta(0)
    assert dt.date.fromisoformat(body["cutoff_date"]) == TARGET - dt.timedelta(days=7)
    assert cutoff.date() == TARGET - dt.timedelta(days=6)


# --- determinism and concurrency ------------------------------------------------------------------


def test_repeated_requests_are_byte_identical(api: TestClient, quiet: Hotel) -> None:
    bodies = {api.get(url(quiet), params=params()).content for _ in range(6)}

    assert len(bodies) == 1


def test_concurrent_requests_agree_and_load_the_artifact_once(
    engine: Engine, api: TestClient, quiet: Hotel
) -> None:
    """A synchronous endpoint runs in FastAPI's threadpool, so concurrency here is real.

    Each thread gets its own client over its own application instance, which is the harsher
    arrangement: the artifact cache is process-wide, so one load must still serve all of them.
    """
    token = api.headers["Authorization"]
    artifact_store.reset()

    def ask(_: int) -> bytes:
        client = TestClient(create_test_app(engine), headers={"Authorization": token})
        return client.get(url(quiet), params=params()).content

    with ThreadPoolExecutor(max_workers=8) as pool:
        bodies = set(pool.map(ask, range(8)))

    assert len(bodies) == 1
    assert artifact_store.load_count() == 1


def test_the_artifact_is_not_reloaded_per_request(api: TestClient, quiet: Hotel) -> None:
    artifact_store.reset()

    for _ in range(10):
        assert api.get(url(quiet), params=params()).status_code == 200

    assert artifact_store.load_count() == 1


def test_a_request_never_trains(
    api: TestClient, quiet: Hotel, monkeypatch: pytest.MonkeyPatch
) -> None:
    from sklearn.ensemble import HistGradientBoostingRegressor

    def explode(*args: object, **kwargs: object) -> None:
        raise AssertionError("a request called a training method")

    for name in ("fit", "fit_predict", "partial_fit"):
        if hasattr(HistGradientBoostingRegressor, name):
            monkeypatch.setattr(HistGradientBoostingRegressor, name, explode, raising=False)

    assert api.get(url(quiet), params=params()).status_code == 200


# --- feature acquisition --------------------------------------------------------------------------


def test_feature_acquisition_is_one_query_for_the_whole_window(
    engine: Engine, api: TestClient, quiet: Hotel
) -> None:
    """Twenty-two days, one grouped scan. Three single-date lookups would be the shape that
    becomes N, and a per-date correlated count would be N already."""
    statements: list[str] = []

    def record(conn: object, cursor: object, statement: str, *rest: object) -> None:
        statements.append(statement)

    sa.event.listen(engine, "before_cursor_execute", record)
    try:
        assert api.get(url(quiet), params=params()).status_code == 200
    finally:
        sa.event.remove(engine, "before_cursor_execute", record)

    night_queries = [text for text in statements if "booking_room_nights" in text]
    assert len(night_queries) == 1, night_queries
    # Migration 0016: the declared spans are one more statement, once per request.
    span_queries = [text for text in statements if "demand_observation_periods" in text]
    assert len(span_queries) == 1, span_queries
    assert len(statements) <= 7, statements


GAP_DAY = TARGET - dt.timedelta(days=14)
#: Occupied on every night of the window except GAP_DAY, the fourteen-day lag.
GAPPED_SPANS = [
    (FIRST_NIGHT, (GAP_DAY - FIRST_NIGHT).days),
    (GAP_DAY + dt.timedelta(days=1), (LAST_NIGHT - GAP_DAY).days),
]


def nights_on(session: Session, hotel: Hotel, day: dt.date) -> int:
    return int(
        session.execute(
            sa.text(
                "SELECT count(*) FROM booking_room_nights "
                "WHERE hotel_id = :hotel AND stay_date = :day"
            ),
            {"hotel": hotel.id, "day": day},
        ).scalar_one()
    )


def test_an_unobserved_day_in_the_history_is_refused_rather_than_filled(
    engine: Engine, session: Session
) -> None:
    """The fourteen-day lag has no nights AND is left out of the declared spans: unknown, so the
    request is refused and nothing invents a value for it."""
    hotel = seed_hotel(
        session,
        slug="ml-gap",
        rooms=QUIET_ROOMS,
        spans=GAPPED_SPANS,
        observed=[
            (FIRST_NIGHT, GAP_DAY - dt.timedelta(days=1)),
            (GAP_DAY + dt.timedelta(days=1), TARGET),
        ],
    )
    client = member_client(engine, hotel, email=SUITE_EMAIL)

    response = client.get(url(hotel), params=params())

    assert nights_on(session, hotel, GAP_DAY) == 0, "the gap was not created"
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "INSUFFICIENT_HISTORY"


def test_an_observed_day_without_occupied_nights_is_scored_as_zero(
    engine: Engine, session: Session
) -> None:
    """The same bookings, the empty day declared observed: the lag is a real 0, and the number
    is exactly what the model returns for that history with a 0 in it."""
    hotel = seed_hotel(session, slug="ml-zero", rooms=QUIET_ROOMS, spans=GAPPED_SPANS)
    client = member_client(engine, hotel, email=SUITE_EMAIL)

    response = client.get(url(hotel), params=params())

    assert nights_on(session, hotel, GAP_DAY) == 0, "the gap was not created"
    assert response.status_code == 200, response.text
    history = {TARGET - dt.timedelta(days=offset): QUIET_ROOMS for offset in range(7, 7 + NIGHTS)}
    history[GAP_DAY] = 0
    features = build_feature_values(history, TARGET)
    assert features["demand_lag_14"] == 0
    assert response.json()["predicted_room_nights"] == artifact_store.predict_room_nights(
        artifact_store.approved_model(),
        hotel_public_id=uuid.uuid4(),
        target_date=TARGET,
        features=features,
    )


def test_a_hotel_with_no_bookings_but_a_declared_span_is_forecast_from_zeros(
    engine: Engine, session: Session
) -> None:
    """Observed and empty is a history -- of zeros -- not an absence of one.

    The model served until Stage SF never saw a zero lag in training and answered the same ~166
    room nights it answered for five a night. The scale-free model reads a history of zeros as a
    hotel at zero: the forecast is exactly zero, within the capacity of a hotel with no rooms."""
    hotel = seed_hotel(session, slug="ml-observed-empty", rooms=0)
    client = member_client(engine, hotel, email=SUITE_EMAIL)

    response = client.get(url(hotel), params=params())

    assert response.status_code == 200, response.text
    body = response.json()

    def model_output(level: int) -> float:
        flat = {TARGET - dt.timedelta(days=offset): level for offset in range(7, 7 + NIGHTS)}
        return artifact_store.predict_room_nights(
            artifact_store.approved_model(),
            hotel_public_id=uuid.uuid4(),
            target_date=TARGET,
            features=build_feature_values(flat, TARGET),
        )

    assert body["predicted_room_nights"] == model_output(0) == 0.0
    assert model_output(5) > 0.0
    assert body["available_room_nights"] == 0
    assert body["exceeds_capacity"] is False


@pytest.mark.parametrize(
    ("observed_from_offset", "observed_to_offset", "status"),
    [
        (28, 7, 200),  # exactly the three lag days' reach: both ends inclusive
        (27, 7, 422),  # one day short at the start: the 28-day lag is unknown
        (28, 8, 422),  # one day short at the end: the 7-day lag is unknown
    ],
)
def test_both_ends_of_the_declared_span_are_inclusive(
    engine: Engine,
    session: Session,
    observed_from_offset: int,
    observed_to_offset: int,
    status: int,
) -> None:
    hotel = seed_hotel(session, slug="ml-bounds", rooms=QUIET_ROOMS, observed=[])
    declare_observation(
        engine,
        str(hotel.public_id),
        TARGET - dt.timedelta(days=observed_from_offset),
        TARGET - dt.timedelta(days=observed_to_offset),
    )
    assert sorted(APPROVED_MODEL.lag_days) == [7, 14, 28]
    client = member_client(engine, hotel, email=SUITE_EMAIL)

    response = client.get(url(hotel), params=params())

    assert response.status_code == status, response.text
    if status == 422:
        assert response.json()["error"]["code"] == "INSUFFICIENT_HISTORY"


# --- the request contract -------------------------------------------------------------------------


#: Horizons NO served model forecasts at. 14 and 28 are served since R2.4, by their own models
#: (tests/integration/test_multi_horizon_serving_api.py), so they are no longer refused.
@pytest.mark.parametrize("horizon", [1, 6, 8, 13, 15, 27, 29, 90])
def test_a_horizon_this_model_does_not_forecast_is_refused(
    api: TestClient, quiet: Hotel, horizon: int
) -> None:
    response = api.get(url(quiet), params=params(horizon_days=horizon))

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


@pytest.mark.parametrize("horizon", [0, -1, 91, "seven"])
def test_a_horizon_outside_the_bounds_never_reaches_the_service(
    api: TestClient, quiet: Hotel, horizon: object
) -> None:
    response = api.get(url(quiet), params=params(horizon_days=horizon))

    assert response.status_code == 422


def test_the_served_horizon_is_accepted_explicitly(api: TestClient, quiet: Hotel) -> None:
    stated = api.get(url(quiet), params=params(horizon_days=7))
    implied = api.get(url(quiet), params=params())

    assert stated.status_code == 200
    assert stated.content == implied.content


@pytest.mark.parametrize("value", ["not-a-date", "2026-13-01", "", "2026-06-01T12:00:00"])
def test_a_target_date_that_is_not_a_date_is_refused(
    api: TestClient, quiet: Hotel, value: str
) -> None:
    response = api.get(url(quiet), params={"target_date": value})

    assert response.status_code == 422


def test_the_target_date_is_required(api: TestClient, quiet: Hotel) -> None:
    assert api.get(url(quiet)).status_code == 422


@pytest.mark.parametrize(
    "extra", [{"artifact_path": "/etc/passwd"}, {"model_version": "v9"}, {"hotel_id": "1"}]
)
def test_an_unknown_query_parameter_changes_nothing(
    api: TestClient, quiet: Hotel, extra: dict[str, str]
) -> None:
    """FastAPI ignores unknown query parameters, so the claim worth asserting is that ignoring
    them is harmless: the response is the one the legitimate parameters alone produce."""
    baseline = api.get(url(quiet), params=params()).content

    assert api.get(url(quiet), params=params(**extra)).content == baseline


# --- the model being unavailable ------------------------------------------------------------------


@pytest.fixture
def restore_artifact(serving_artifact: ArtifactLocation) -> Iterator[ArtifactLocation]:
    yield serving_artifact
    artifact_store.configure(serving_artifact)


def test_an_absent_artifact_is_a_503_that_describes_nothing(
    api: TestClient,
    quiet: Hotel,
    restore_artifact: ArtifactLocation,
    tmp_path: Path,
) -> None:
    artifact_store.configure(
        ArtifactLocation(payload=tmp_path / "gone.pkl", metadata=restore_artifact.metadata)
    )

    response = api.get(url(quiet), params=params())

    assert response.status_code == 503
    error = response.json()["error"]
    assert error["code"] == "MODEL_UNAVAILABLE"
    for leak in ("pkl", "artifact.json", "sklearn", "pickle", str(tmp_path)):
        assert leak not in error["message"]


def test_an_artifact_that_is_not_the_approved_model_is_the_same_503(
    api: TestClient,
    quiet: Hotel,
    restore_artifact: ArtifactLocation,
    tmp_path: Path,
) -> None:
    """A swapped model and a missing one look identical from outside. Which it was is an
    operator's question, and it is answered in the log rather than in the response.

    The swap is to ``demand_baseline_v1``: since Stage SF that is the retired model, so a payload
    claiming to be it is exactly the "not the approved model" case."""
    artifact_store.configure(
        rewrite(restore_artifact, tmp_path, model__model_version="demand_baseline_v1")
    )

    response = api.get(url(quiet), params=params())

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "MODEL_UNAVAILABLE"


def test_the_model_being_unavailable_does_not_leak_the_hotels_existence(
    engine: Engine,
    quiet: Hotel,
    restore_artifact: ArtifactLocation,
    tmp_path: Path,
) -> None:
    """Authorization still runs first. A stranger gets 404, not 503 -- otherwise the error code
    alone would answer "does this hotel exist?" whenever the model happened to be down."""
    artifact_store.configure(
        ArtifactLocation(payload=tmp_path / "gone.pkl", metadata=restore_artifact.metadata)
    )
    stranger = authenticated_client(engine, email=OTHER_EMAIL)

    assert stranger.get(url(quiet), params=params()).status_code == 404


# --- error hygiene --------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "request_params",
    [{"target_date": str(TARGET), "horizon_days": 10}, {"target_date": "nonsense"}, {}],
)
def test_no_error_body_leaks_sql_a_driver_or_a_path(
    api: TestClient, quiet: Hotel, request_params: dict[str, object]
) -> None:
    body = api.get(url(quiet), params=request_params).text.lower()

    for leak in (
        "select ",
        "psycopg",
        "sqlalchemy",
        "sklearn",
        "traceback",
        "booking_room_nights",
        "/usr/",
        ".pkl",
        "artifact",
        "23505",
    ):
        assert leak not in body, leak
