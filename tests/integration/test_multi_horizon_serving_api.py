"""R2.4 against PostgreSQL: the 14- and 28-day models served through the real API.

Two claims need a database, and both are here:

1. **On-the-books parity.** Stage 7.14 fitted these models on an offline reconstruction of
   ``on_books_room_nights_at_cutoff`` (day resolution, from lead times) and recorded that a model
   fitted on it "is not one that could be served against production data unchanged". R2.4
   serves it against the production reconstruction -- the timestamped query in
   :meth:`MlDemandRepository.on_books_room_nights_by_date` -- so the two must count the same
   nights. The parity test below holds the production query against the offline audit's OWN
   rule (:func:`ml.pipelines.audit_horizon_on_books.recount`) on every boundary that rule
   defines: a booking entered on the cutoff day counts and one entered the day after does not;
   a cancellation on or before the cutoff day takes the night off the books and one after does
   not -- at both ends of the UTC day. What stays different, and is documented rather than
   tested away: the production cutoff is a UTC midnight, the offline one was the hotel's local
   day (docs/ml-serving.md).
2. **The served path.** A 14- and a 28-day request return the model's own number from the
   hotel's own history and on-the-books count, record one row at that horizon, and a horizon no
   model forecasts at is a 422. Accuracy is measured per horizon.

All data here is test fixture data, in the disposable database this suite is given.
"""

from __future__ import annotations

import datetime as dt
import uuid
from collections.abc import Iterator

import pytest
import sqlalchemy as sa
from fastapi.testclient import TestClient
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.ml import artifact_store
from app.ml.serving import (
    APPROVED_MODEL_H14,
    APPROVED_MODEL_H28,
    ApprovedModel,
    build_feature_values,
    feature_window,
)
from app.models.hotel import Hotel
from app.models.room import Room
from app.repositories.ml_demand import MlDemandRepository
from app.schemas.ml_serving import UNSERVED_HORIZON_MESSAGE
from ml.pipelines.audit_horizon_on_books import Booking as OfflineBooking
from ml.pipelines.audit_horizon_on_books import recount
from tests.artifact_builder import build_horizon_artifact
from tests.integration.conftest import (
    allocate_room,
    authenticated_client,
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

SUITE_EMAIL = "ml-horizons@example.test"
TARGET = dt.date(2026, 9, 1)
NIGHT = dt.date(2026, 6, 30)
HORIZON_MODELS = (APPROVED_MODEL_H14, APPROVED_MODEL_H28)
ROOMS = 60


def utc(day: dt.date, hour: int, minute: int = 0) -> dt.datetime:
    return dt.datetime.combine(day, dt.time(hour, minute), tzinfo=dt.UTC)


def stay(
    session: Session,
    hotel: Hotel,
    room: Room,
    *,
    first: dt.date,
    nights: int,
    booked_at: dt.datetime,
    cancelled_at: dt.datetime | None = None,
) -> None:
    """One booking on *room*, with ``booked_at`` and ``cancelled_at`` under the test's control."""
    guest = make_guest(session, hotel)
    booking = make_booking(
        session,
        hotel,
        guest,
        check_in=first,
        check_out=first + dt.timedelta(days=nights),
        status="checked_out" if cancelled_at is None else "cancelled",
    )
    booking.booked_at = booked_at
    if cancelled_at is not None:
        booking.cancelled_at = cancelled_at
    session.flush()
    allocation = allocate_room(session, booking, room)
    price_nights(session, allocation, ["100.00"] * nights)


# --- 1. on-the-books parity -----------------------------------------------------------------------

#: (booked: days relative to the cutoff day, hour, minute; cancelled: same, or None).
BOUNDARIES = [
    pytest.param((0, 0, 0), None, id="booked-at-the-start-of-the-cutoff-day"),
    pytest.param((0, 23, 59), None, id="booked-at-the-end-of-the-cutoff-day"),
    pytest.param((1, 0, 0), None, id="booked-the-day-after"),
    pytest.param((-30, 12, 0), (0, 0, 0), id="cancelled-at-the-start-of-the-cutoff-day"),
    pytest.param((-30, 12, 0), (0, 23, 59), id="cancelled-at-the-end-of-the-cutoff-day"),
    pytest.param((-30, 12, 0), (1, 0, 0), id="cancelled-the-day-after"),
    pytest.param((-30, 12, 0), None, id="booked-long-before-never-cancelled"),
]


@pytest.mark.parametrize("model", HORIZON_MODELS, ids=lambda m: m.model_version)
@pytest.mark.parametrize(("booked", "cancelled"), BOUNDARIES)
def test_the_production_on_the_books_count_is_the_offline_rule(
    session: Session,
    model: ApprovedModel,
    booked: tuple[int, int, int],
    cancelled: tuple[int, int, int] | None,
) -> None:
    horizon = model.forecast_horizon_days
    cutoff_day = NIGHT - dt.timedelta(days=horizon)
    booked_at = utc(cutoff_day + dt.timedelta(days=booked[0]), booked[1], booked[2])
    cancelled_at = (
        None
        if cancelled is None
        else utc(cutoff_day + dt.timedelta(days=cancelled[0]), cancelled[1], cancelled[2])
    )

    hotel = make_hotel(session)
    room = make_room(session, hotel, make_room_type(session, hotel), number="301")
    stay(
        session,
        hotel,
        room,
        first=NIGHT,
        nights=1,
        booked_at=booked_at,
        cancelled_at=cancelled_at,
    )
    production = MlDemandRepository(session).on_books_room_nights_by_date(
        hotel.id, NIGHT, NIGHT, horizon
    )

    offline_booking = OfflineBooking(
        hotel="hotel",
        arrival=NIGHT,
        nights=1,
        booked=booked_at.date(),
        status="Check-Out" if cancelled_at is None else "Canceled",
        status_date=NIGHT if cancelled_at is None else cancelled_at.date(),
    )
    offline, _ = recount([offline_booking], horizon)

    assert production.get(NIGHT, 0) == offline.get(("hotel", NIGHT), 0)


# --- 2. the served path ---------------------------------------------------------------------------


@pytest.fixture(scope="module", autouse=True)
def horizon_artifacts(tmp_path_factory: pytest.TempPathFactory) -> Iterator[None]:
    """Both horizon models, built through the production image's own pipeline."""
    for model in HORIZON_MODELS:
        location = build_horizon_artifact(
            tmp_path_factory.mktemp(model.model_version), model.forecast_horizon_days
        )
        artifact_store.configure(location, model=model)
    yield
    for model in HORIZON_MODELS:
        artifact_store.configure(None, model=model)


#: On-the-books for TARGET at the 14- and 28-day cutoffs: rooms booked long before either.
BOOKED_FOR_TARGET = 3
#: One more room booked for TARGET ten days ahead: on the books at a 7-day cutoff, not at a
#: 14- or 28-day one -- so a model read at the wrong horizon's cutoff gets 4, not 3.
LATE_BOOKING_DAYS = 10


@pytest.fixture
def hotel(session: Session) -> Hotel:
    """Flat demand across the 28-day model's whole window, plus rooms booked for TARGET.

    Three were booked 60 days ahead and one ten days ahead (see ``LATE_BOOKING_DAYS``).
    Committed: the API reads through its own session.
    """
    hotel = make_hotel(session, slug="ml-horizons")
    room_type = make_room_type(session, hotel)
    window = feature_window(TARGET, model=APPROVED_MODEL_H28)
    first, nights = window.date_from, (TARGET - window.date_from).days
    for index in range(ROOMS):
        room = make_room(session, hotel, room_type, number=f"{101 + index}")
        stay(
            session,
            hotel,
            room,
            first=first,
            nights=nights,
            booked_at=utc(first - dt.timedelta(days=90), 12),
        )
        if index < BOOKED_FOR_TARGET:
            stay(
                session,
                hotel,
                room,
                first=TARGET,
                nights=1,
                booked_at=utc(TARGET - dt.timedelta(days=60), 12),
            )
        elif index == BOOKED_FOR_TARGET:
            stay(
                session,
                hotel,
                room,
                first=TARGET,
                nights=1,
                booked_at=utc(TARGET - dt.timedelta(days=LATE_BOOKING_DAYS), 12),
            )
    observe(session, hotel, first, TARGET)
    session.commit()
    return hotel


@pytest.fixture
def api(engine: Engine, hotel: Hotel) -> TestClient:
    client = authenticated_client(engine, email=SUITE_EMAIL)
    grant_membership(engine, SUITE_EMAIL, str(hotel.public_id), "owner")
    return client


def forecast_url(hotel: Hotel) -> str:
    return f"/api/v1/hotels/{hotel.public_id}/ml/demand-forecast"


def expected(model: ApprovedModel) -> float:
    """The model's own number for this hotel's history, computed beside the API."""
    window = feature_window(TARGET, model=model)
    demand = {window.date_from + dt.timedelta(days=offset): ROOMS for offset in range(window.days)}
    return artifact_store.predict_room_nights(
        artifact_store.approved_model(model),
        hotel_public_id=uuid.uuid4(),
        target_date=TARGET,
        features=build_feature_values(
            demand, TARGET, model=model, on_books_room_nights=BOOKED_FOR_TARGET
        ),
    )


@pytest.mark.parametrize("model", HORIZON_MODELS, ids=lambda m: m.model_version)
def test_a_horizon_request_is_served_by_that_horizons_model(
    api: TestClient, hotel: Hotel, engine: Engine, model: ApprovedModel
) -> None:
    horizon = model.forecast_horizon_days
    response = api.get(
        forecast_url(hotel), params={"target_date": str(TARGET), "horizon_days": horizon}
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["forecast_horizon_days"] == horizon
    assert body["cutoff_date"] == str(TARGET - dt.timedelta(days=horizon))
    assert body["model"]["model_version"] == model.model_version
    assert body["model"]["model_name"] == "demand_horizon"
    assert body["model"]["production_ready"] is False
    assert body["model"]["methodology"] == model.methodology
    assert body["features_used"] == list(model.feature_columns)
    assert body["predicted_room_nights"] == expected(model)
    # The capacity rule is the 7-day model's: reported beside the number, never applied to it.
    assert body["available_room_nights"] == ROOMS
    assert body["exceeds_capacity"] is (body["predicted_room_nights"] > ROOMS)

    with engine.connect() as connection:
        rows = connection.execute(
            sa.text(
                "SELECT forecast_horizon_days, model_version, canonical_model_digest,"
                " feature_values FROM demand_predictions WHERE hotel_id = :hotel"
            ),
            {"hotel": hotel.id},
        ).all()
    assert len(rows) == 1
    stored = rows[0]
    assert stored.forecast_horizon_days == horizon
    assert stored.model_version == model.model_version
    assert stored.canonical_model_digest == model.canonical_model_digest
    assert stored.feature_values["on_books_room_nights_at_cutoff"] == BOOKED_FOR_TARGET


def test_a_horizon_no_model_forecasts_at_is_refused_and_records_nothing(
    api: TestClient, hotel: Hotel, engine: Engine
) -> None:
    response = api.get(forecast_url(hotel), params={"target_date": str(TARGET), "horizon_days": 10})

    assert response.status_code == 422, response.text
    assert response.json()["error"]["message"] == UNSERVED_HORIZON_MESSAGE
    with engine.connect() as connection:
        count = connection.execute(
            sa.text("SELECT count(*) FROM demand_predictions WHERE hotel_id = :hotel"),
            {"hotel": hotel.id},
        ).scalar_one()
    assert count == 0


def test_accuracy_is_measured_one_horizon_at_a_time(api: TestClient, hotel: Hotel) -> None:
    for horizon in (7, 14, 28):
        api.get(forecast_url(hotel), params={"target_date": str(TARGET), "horizon_days": horizon})
    accuracy = f"/api/v1/hotels/{hotel.public_id}/ml/forecast-accuracy"
    window = {"as_of_date": "2027-01-01", "window_from": str(TARGET), "window_to": str(TARGET)}

    for model in HORIZON_MODELS:
        response = api.get(accuracy, params={**window, "horizon_days": model.forecast_horizon_days})
        assert response.status_code == 200, response.text
        body = response.json()
        assert body["candidates"] == 1
        assert body["out_of_scope_model_digest"] == 0
        assert [entry["model_version"] for entry in body["by_model_version"]] == [
            model.model_version
        ]

    refused = api.get(accuracy, params={**window, "horizon_days": 10})
    assert refused.status_code == 422, refused.text
