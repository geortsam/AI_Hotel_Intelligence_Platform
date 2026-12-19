"""Stage 6.8: the prediction record, its identity, and the serving-attempt event.

Everything here runs without a database. What needs one -- rows actually written, the unique
constraint actually enforcing, concurrency actually racing, refusals actually writing nothing --
is in ``tests/integration/test_prediction_persistence_api.py`` against real PostgreSQL, because
those are the claims SQLite or a mock could not honestly make.

The service is exercised here with stub collaborators. That is not a substitute for the
integration suite; it is how the OUTCOME MAPPING gets tested cheaply and exhaustively, one
branch per refusal, with the log records captured rather than the source read.
"""

from __future__ import annotations

import ast
import datetime as dt
import logging
import re
import uuid
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import UniqueConstraint

from app.core.config import Settings
from app.core.errors import InsufficientHistoryError, ModelUnavailableError, ValidationError
from app.db.base import Base
from app.main import create_app
from app.ml import artifact_store
from app.ml.artifact_store import ArtifactLocation
from app.ml.serving import (
    APPROVED_MODEL,
    FEATURE_DIGITS,
    ServingError,
    build_feature_values,
    feature_digest,
)
from app.models.prediction import (
    IDENTITY_COLUMNS,
    IDENTITY_CONSTRAINT,
)
from app.services.ml_serving import DemandPredictionService
from tests.artifact_builder import build_artifact

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
MIGRATION = (
    REPOSITORY_ROOT / "database" / "migrations" / "versions" / "20260920_0010_demand_predictions.py"
).read_text(encoding="utf-8")

#: The table as the metadata holds it. `DemandPrediction.__table__` is typed as a FromClause,
#: which carries no `constraints` or `indexes`; this is the same object, fully typed.
TABLE = Base.metadata.tables["demand_predictions"]

CANONICAL_DIGEST = "d4ac66ef47f3a199290d2c8c36c3fba0139706cde465e0d62b01425441812305"
TARGET = dt.date(2026, 6, 1)


def history(level: int = 40) -> dict[dt.date, int]:
    return {TARGET - dt.timedelta(days=offset): level for offset in range(7, 29)}


#: The span a declared observation period must cover for TARGET's lags to be observed.
OBSERVED_WINDOW = (TARGET - dt.timedelta(days=28), TARGET - dt.timedelta(days=7))


# --- the feature digest ---------------------------------------------------------------------


def test_the_digest_is_reproducible_from_the_values_alone() -> None:
    """The property that lets a stored row be checked by hand rather than only by its writer."""
    values = build_feature_values(history(), TARGET)

    assert feature_digest(values) == feature_digest(dict(values))
    assert len(feature_digest(values)) == 64
    assert re.fullmatch(r"[0-9a-f]{64}", feature_digest(values))


def test_the_digest_follows_the_documented_rule() -> None:
    """Recomputed here from the written-down rule, not by calling the function twice."""
    import hashlib
    import json

    values = build_feature_values(history(), TARGET)
    pairs = [[name, format(float(values[name]), f".{FEATURE_DIGITS}f")] for name in values]
    expected = hashlib.sha256(
        json.dumps(pairs, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    ).hexdigest()

    assert feature_digest(values) == expected


def test_a_changed_input_changes_the_digest() -> None:
    moved = history()
    moved[TARGET - dt.timedelta(days=7)] = 41

    assert feature_digest(build_feature_values(moved, TARGET)) != feature_digest(
        build_feature_values(history(), TARGET)
    )


def test_the_digest_is_order_sensitive() -> None:
    """The estimator consumes its columns positionally, so order is part of the inputs."""
    values = build_feature_values(history(), TARGET)
    reversed_order = dict(reversed(list(values.items())))

    with pytest.raises(ServingError):
        feature_digest(reversed_order)


def test_a_difference_below_the_recorded_precision_does_not_move_the_digest() -> None:
    """Six decimals: coarse enough that a last-bit difference cannot move it."""
    values = dict(build_feature_values(history(), TARGET))
    nudged = dict(values)
    nudged["demand_lag_7"] = values["demand_lag_7"] + 1e-12

    assert feature_digest(nudged) == feature_digest(values)


# --- the table ---------------------------------------------------------------------------------


def test_the_row_carries_exactly_the_defined_fields() -> None:
    """Fifteen at Stage 6.8, sixteen since Stage 6.11 added the public handle.

    The set is still exact rather than a minimum: a column arriving without a stage behind it
    fails here, which is the whole point of writing the names out.
    """
    columns = {column.name for column in TABLE.columns}

    assert columns == {
        "id",
        # Stage 6.11. Withheld by Stage 6.8 because nothing addressed a prediction, and added
        # by migration 0011 when the read API gave it something to address.
        "public_id",
        "hotel_id",
        "target_date",
        "forecast_horizon_days",
        "prediction_cutoff",
        "predicted_room_nights",
        "model_name",
        "model_version",
        "feature_version",
        "dataset_version",
        "canonical_model_digest",
        "feature_values",
        "feature_digest",
        "request_id",
        "generated_at",
    }


@pytest.mark.parametrize("absent", ["updated_at", "actor_user_id", "user_id", "artifact_sha256"])
def test_the_deliberately_absent_fields_are_absent(absent: str) -> None:
    """Each was considered and rejected in the design; this is what keeps them rejected.

    ``public_id`` was on this list and is deliberately off it now. Stage 6.8 did not reject the
    column outright -- it wrote down a condition: "A future read API adds the column in its own
    migration rather than this stage guessing the shape of one." Stage 6.11 is that read API and
    migration 0011 is that migration, so the condition was met rather than the rule relaxed. The
    other four were rejected without a condition and stay rejected.
    """
    assert absent not in {column.name for column in TABLE.columns}


def test_the_public_handle_arrived_with_its_own_stage_and_its_own_migration() -> None:
    """What replaces the removed ``public_id`` row above, so nothing is merely dropped.

    A surrogate, not a fingerprint: database-defaulted, so no caller chooses it, and unique, so
    it can address exactly one row. It is deliberately NOT part of the Stage 6.8 identity --
    adding it there would make every repeat a new row and destroy the idempotency that stage
    exists to provide.
    """
    column = TABLE.columns["public_id"]

    assert column.nullable is False
    assert column.server_default is not None
    assert "public_id" not in IDENTITY_COLUMNS
    assert "uq_demand_predictions_public_id" in {
        constraint.name for constraint in TABLE.constraints if constraint.name
    }


def test_the_identity_is_the_five_columns_including_the_inputs() -> None:
    constraint = next(
        c
        for c in TABLE.constraints
        if isinstance(c, UniqueConstraint) and c.name == IDENTITY_CONSTRAINT
    )

    assert tuple(column.name for column in constraint.columns) == IDENTITY_COLUMNS
    assert "feature_digest" in IDENTITY_COLUMNS, "the inputs must be part of the identity"


def test_the_tenant_column_is_not_nullable_and_restricts_deletion() -> None:
    hotel_id = TABLE.columns["hotel_id"]
    foreign_key = next(iter(hotel_id.foreign_keys))

    assert hotel_id.nullable is False
    assert foreign_key.column.table.name == "hotels"
    assert foreign_key.ondelete == "RESTRICT"


def test_generated_at_is_defaulted_by_the_database() -> None:
    """So no caller can influence it, and a repeat cannot move it."""
    assert TABLE.columns["generated_at"].server_default is not None


def test_the_indexes_serve_the_two_documented_reads() -> None:
    indexes = {
        index.name: tuple(column.name for column in index.columns) for index in TABLE.indexes
    }

    assert indexes == {
        "ix_demand_predictions_hotel_id_target_date": ("hotel_id", "target_date"),
        "ix_demand_predictions_model_version_generated_at": ("model_version", "generated_at"),
    }


# --- the migration -------------------------------------------------------------------------------


def test_the_migration_is_the_tenth_and_follows_the_ninth() -> None:
    assert 'revision: str = "0010_demand_predictions"' in MIGRATION
    assert 'down_revision: str | None = "0009_audit_booking_deleted"' in MIGRATION


def test_the_migration_creates_one_table_and_alters_none() -> None:
    """Strictly additive. An ALTER on an existing table would be outside the approved scope."""
    assert MIGRATION.count("CREATE TABLE") == 1
    assert "demand_predictions" in MIGRATION
    for forbidden in ("ALTER TABLE", "DROP COLUMN", "ADD COLUMN"):
        assert forbidden not in MIGRATION, forbidden


def test_the_migration_drops_only_its_own_table() -> None:
    assert MIGRATION.count("DROP TABLE") == 1
    assert "DROP TABLE IF EXISTS demand_predictions" in MIGRATION


def test_the_migration_declares_the_identity_constraint_the_repository_names() -> None:
    """The constraint name is handed to ON CONFLICT, so the two must not drift."""
    assert IDENTITY_CONSTRAINT in MIGRATION
    repository = (
        REPOSITORY_ROOT / "backend" / "app" / "repositories" / "ml_prediction.py"
    ).read_text(encoding="utf-8")
    assert "IDENTITY_CONSTRAINT" in repository


# --- the repository writes one statement, and never commits ---------------------------------------


def test_the_insert_is_race_safe_by_construction() -> None:
    """Not SELECT-then-INSERT. The database evaluates the constraint as part of the write.

    The forbidden list is checked against CALLS rather than against the text, because this
    module's docstring explains at length that it neither commits nor rolls back -- and a
    substring search would read that explanation as the thing it rules out.

    Scoped to ``record`` rather than to the module, which is what it was always about. Stage
    6.9 added two read methods to the same repository, and they legitimately issue ``select``;
    the claim being defended here is that the WRITE is one statement with no read in front of
    it, not that the file contains no query at all.
    """
    source = (REPOSITORY_ROOT / "backend" / "app" / "repositories" / "ml_prediction.py").read_text(
        encoding="utf-8"
    )
    record = next(
        node
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.FunctionDef) and node.name == "record"
    )
    calls = {ast.unparse(node.func) for node in ast.walk(record) if isinstance(node, ast.Call)}

    assert "on_conflict_do_nothing" in source
    assert "constraint=IDENTITY_CONSTRAINT" in source
    for forbidden in ("self._session.commit", "self._session.rollback", "select"):
        assert forbidden not in calls, forbidden


def test_the_service_owns_the_transaction_boundary() -> None:
    source = (REPOSITORY_ROOT / "backend" / "app" / "services" / "ml_serving.py").read_text(
        encoding="utf-8"
    )

    assert "self._session.commit()" in source
    assert "self._session.rollback()" in source


# --- the serving-attempt event, with stub collaborators -------------------------------------------


@dataclass
class FakeHotel:
    id: int
    public_id: uuid.UUID


class FakeSession:
    def __init__(self) -> None:
        self.commits = 0
        self.rollbacks = 0

    def commit(self) -> None:
        self.commits += 1

    def rollback(self) -> None:
        self.rollbacks += 1


class FakeDemand:
    def __init__(self, level: int | None) -> None:
        self._level = level

    def demand_by_date(self, hotel_id: int, date_from: dt.date, date_to: dt.date) -> dict:
        if self._level is None:
            return {}
        return history(self._level)


class FakePredictions:
    def __init__(self) -> None:
        self.recorded: list[dict[str, Any]] = []

    def record(self, **row: Any) -> bool:
        self.recorded.append(row)
        return True


class FakeRooms:
    """The one method the service reads from the analytics repository."""

    def __init__(self, count: int) -> None:
        self.count = count
        self.asked: list[int] = []

    def active_room_count(self, hotel_id: int) -> int:
        self.asked.append(hotel_id)
        return self.count


class FakeObservation:
    """The declared observation spans the service reads. By default the whole feature window."""

    def __init__(self, spans: tuple[tuple[dt.date, dt.date], ...] | None = None) -> None:
        self.spans = list(spans) if spans is not None else [OBSERVED_WINDOW]

    def periods(self, hotel_id: int) -> list[tuple[dt.date, dt.date]]:
        return self.spans


class FakeScope:
    def __init__(self, hotel: FakeHotel) -> None:
        self._hotel = hotel

    def require_hotel(self, hotel_public_id: uuid.UUID) -> FakeHotel:
        return self._hotel


@pytest.fixture(scope="module")
def artifact(tmp_path_factory: pytest.TempPathFactory) -> ArtifactLocation:
    return build_artifact(tmp_path_factory.mktemp("persistence-artifact"))


@pytest.fixture(autouse=True)
def isolated_store() -> Iterator[None]:
    artifact_store.configure(None)
    yield
    artifact_store.configure(None)


def build_service(
    *, level: int | None = 40, predictions: FakePredictions | None = None, rooms: int = 1000
) -> tuple[DemandPredictionService, FakeSession, FakePredictions]:
    session = FakeSession()
    recorder = predictions or FakePredictions()
    service = DemandPredictionService(
        session,  # type: ignore[arg-type]
        FakeDemand(level),  # type: ignore[arg-type]
        recorder,  # type: ignore[arg-type]
        FakeScope(FakeHotel(id=7, public_id=uuid.uuid4())),  # type: ignore[arg-type]
        FakeRooms(rooms),  # type: ignore[arg-type]
        FakeObservation(() if level is None else None),  # type: ignore[arg-type]
    )
    return service, session, recorder


class RecordingHandler(logging.Handler):
    """Collects records instead of formatting them."""

    def __init__(self) -> None:
        super().__init__(level=logging.DEBUG)
        self.records: list[logging.LogRecord] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.records.append(record)


@pytest.fixture
def events() -> Iterator[RecordingHandler]:
    """Everything `app.services.ml_serving` logs, captured at the source.

    Not caplog: it listens on root, and `configure_logging` replaces root's handlers the first
    time any test starts an application. This attaches to the module's own logger, so neither
    root's handlers nor propagation can make it miss a record.
    """
    handler = RecordingHandler()
    logger = logging.getLogger("app.services.ml_serving")
    previous = logger.level
    logger.setLevel(logging.DEBUG)
    logger.addHandler(handler)
    try:
        yield handler
    finally:
        logger.removeHandler(handler)
        logger.setLevel(previous)


def field(record: logging.LogRecord, name: str) -> Any:
    """One of the structured fields this stage attaches through ``extra``.

    Read from ``__dict__`` rather than as an attribute: they are added at emit time, so neither
    mypy nor a linter can know they are there, and spelling that out once is better than an
    ignore comment on every assertion.
    """
    return record.__dict__[name]


#: Field names on a record that this stage did not put there.
#:
#: The standard library's own set, read from a real record rather than hand-listed so a future
#: Python that adds one cannot quietly turn the leakage test into a check on logging's
#: bookkeeping -- plus ``request_id``, which `RequestIdFilter` stamps on every record as it
#: passes the SHARED console handler. That one is not this stage's field and its presence here
#: is not even stable: the filter mutates the same record object our handler already holds, so
#: whether it has arrived depends on whether some earlier test in the session called
#: `configure_logging`. Excluding it is what makes these assertions order-independent.
FIELDS_NOT_ATTACHED_BY_THIS_STAGE = frozenset(
    logging.LogRecord("n", logging.INFO, "p", 1, "m", None, None).__dict__
) | {"message", "asctime", "request_id"}


def attached(record: logging.LogRecord) -> dict[str, object]:
    """Only what this stage put on the record through ``extra``.

    The whole ``__dict__`` is the wrong thing to scan. It carries ``pathname``, which on a Linux
    CI runner is an absolute source path containing the substring ``/app/`` -- so a check for a
    leaked container path failed on the test's own source location, while Windows separators hid
    it locally. What this stage is answerable for is the message and the fields it attaches.
    """
    return {k: v for k, v in record.__dict__.items() if k not in FIELDS_NOT_ATTACHED_BY_THIS_STAGE}


def outcomes(records: list[logging.LogRecord]) -> list[str]:
    return [str(field(record, "outcome")) for record in records if hasattr(record, "outcome")]


def test_a_served_prediction_emits_one_event_and_records_one_row(
    artifact: ArtifactLocation, events: RecordingHandler
) -> None:
    artifact_store.configure(artifact)
    service, session, recorder = build_service()

    response = service.forecast_demand(uuid.uuid4(), TARGET, 7)

    assert outcomes(events.records) == ["served"]
    assert len(recorder.recorded) == 1
    assert session.commits == 1
    row = recorder.recorded[0]
    assert row["predicted_room_nights"] == response.predicted_room_nights
    assert row["canonical_model_digest"] == CANONICAL_DIGEST
    assert row["model_version"] == "demand_baseline_v2"
    assert row["feature_version"] == "v1"
    assert row["dataset_version"] == "v1"
    assert row["forecast_horizon_days"] == 7
    assert row["target_date"] == TARGET
    assert row["prediction_cutoff"] == response.prediction_cutoff
    assert set(row["feature_values"]) == set(APPROVED_MODEL.feature_columns)
    assert row["feature_digest"] == feature_digest(row["feature_values"])


def test_the_event_carries_the_four_approved_fields(
    artifact: ArtifactLocation, events: RecordingHandler
) -> None:
    artifact_store.configure(artifact)
    service, _, _ = build_service()

    service.forecast_demand(uuid.uuid4(), TARGET, 7)

    event = next(record for record in events.records if hasattr(record, "outcome"))
    assert field(event, "outcome") == "served"
    assert field(event, "model_version") == "demand_baseline_v2"
    assert field(event, "forecast_horizon_days") == 7
    assert isinstance(field(event, "duration_ms"), float)

    # Four, and only four. This is also what keeps `test_the_event_names_nothing_a_hotel_owns`
    # honest: that test scans exactly these fields, so if the set ever emptied it would pass
    # by having nothing left to look at.
    assert set(attached(event)) == {
        "outcome",
        "model_version",
        "forecast_horizon_days",
        "duration_ms",
    }


@pytest.mark.parametrize(
    ("level", "horizon", "error", "expected"),
    [
        # 10, not 14: since R2.4, 14 is a served horizon.
        (40, 10, ValidationError, "invalid_request"),
        (None, 7, InsufficientHistoryError, "insufficient_history"),
    ],
)
def test_each_refusal_reports_its_own_outcome_and_records_nothing(
    artifact: ArtifactLocation,
    events: RecordingHandler,
    level: int | None,
    horizon: int,
    error: type[Exception],
    expected: str,
) -> None:
    artifact_store.configure(artifact)
    service, session, recorder = build_service(level=level)

    with pytest.raises(error):
        service.forecast_demand(uuid.uuid4(), TARGET, horizon)

    assert outcomes(events.records) == [expected]
    assert recorder.recorded == []
    assert session.commits == 0


def test_an_unavailable_model_reports_its_outcome_and_records_nothing(
    tmp_path: Path, artifact: ArtifactLocation, events: RecordingHandler
) -> None:
    artifact_store.configure(
        ArtifactLocation(payload=tmp_path / "gone.pkl", metadata=artifact.metadata)
    )
    service, session, recorder = build_service()

    with pytest.raises(ModelUnavailableError):
        service.forecast_demand(uuid.uuid4(), TARGET, 7)

    assert outcomes(events.records) == ["model_unavailable"]
    assert recorder.recorded == []
    assert session.commits == 0


def test_the_event_names_nothing_a_hotel_owns(
    artifact: ArtifactLocation, events: RecordingHandler
) -> None:
    """Captured records, not a source scan: the message AND the attached fields are checked."""
    artifact_store.configure(artifact)
    hotel = FakeHotel(id=424242, public_id=uuid.uuid4())
    session = FakeSession()
    service = DemandPredictionService(
        session,  # type: ignore[arg-type]
        FakeDemand(40),  # type: ignore[arg-type]
        FakePredictions(),  # type: ignore[arg-type]
        FakeScope(hotel),  # type: ignore[arg-type]
        FakeRooms(1000),  # type: ignore[arg-type]
        FakeObservation(),  # type: ignore[arg-type]
    )

    response = service.forecast_demand(uuid.uuid4(), TARGET, 7)

    assert events.records, "nothing was captured -- the assertion below would be vacuous"
    rendered = "\n".join(f"{record.getMessage()} {attached(record)!r}" for record in events.records)
    for forbidden in (
        str(response.predicted_room_nights),
        str(hotel.public_id),
        str(hotel.id),
        CANONICAL_DIGEST,
        "demand_lag_7",
        "/app/",
        "model.pkl",
    ):
        assert forbidden not in rendered, forbidden


def test_the_serving_path_logs_no_secret_or_sql(
    artifact: ArtifactLocation, events: RecordingHandler
) -> None:
    artifact_store.configure(artifact)
    service, _, _ = build_service()

    service.forecast_demand(uuid.uuid4(), TARGET, 7)

    assert events.records, "nothing was captured -- the assertion below would be vacuous"
    rendered = "\n".join(record.getMessage() for record in events.records).lower()
    for forbidden in ("select ", "insert ", "password", "secret", "constraint", "sqlstate"):
        assert forbidden not in rendered, forbidden


# --- the contract is unchanged ------------------------------------------------------


def test_the_api_surface_is_the_one_stage_73_published() -> None:
    """Stage 6.8 added no route; later stages added three, taking 51 / 83 to 54 / 86.

    Persistence itself is still invisible from outside -- the test below pins the serving
    response's exact field set, which is what this stage was actually required not to move.
    """
    schema = create_app(Settings(environment="test", debug=True)).openapi()
    methods = {"get", "post", "put", "patch", "delete", "head", "options"}

    # Stage 7.7 added POST .../copilot/ask: 54 / 86 -> 55 / 87.
    # Stage 7.9 added the knowledge documents and their search: 55 / 87 -> 60 / 93.
    # Stage 7.11 added the copilot conversations: 60 / 93 -> 63 / 98.
    # Stage 7.12 added the attention list: 63 / 98 -> 64 / 99.
    # Issue H2 added the early departure and its preview: 64 / 99 -> 65 / 101.
    # R1.1 added the cookie session's three routes, reaching no model: 65 / 101 -> 68 / 104.
    # Stage MR added the rate calendar (3) and the password reset (2): 68 / 104 -> 73 / 109.
    assert len(schema["paths"]) == 73
    assert sum(len([m for m in spec if m in methods]) for spec in schema["paths"].values()) == 109


def test_the_response_schema_gained_nothing() -> None:
    """Persistence is invisible from outside. No field, no parameter, no status code.

    The two capacity fields were added later, for the Analytics screen, and are not persisted --
    listed here so this test still proves persistence itself added nothing."""
    schemas = create_app(Settings(environment="test", debug=True)).openapi()["components"][
        "schemas"
    ]

    assert set(schemas["DemandPredictionResponse"]["properties"]) == {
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
    for banned in ("generated_at", "feature_digest", "prediction_id", "id"):
        assert banned not in schemas["DemandPredictionResponse"]["properties"], banned


def test_no_accuracy_claim_was_introduced() -> None:
    """Persisting predictions does not establish accuracy, and the documentation still says so.

    The three sentences below are the load-bearing ones. If a later stage ever does establish
    production accuracy, this test is what makes removing them a deliberate act.
    """
    docs = REPOSITORY_ROOT / "docs"
    card = (docs / "ml-model-card.md").read_text(encoding="utf-8")
    serving = (docs / "ml-serving.md").read_text(encoding="utf-8")
    runtime = (docs / "ml-production-runtime.md").read_text(encoding="utf-8")
    design = (docs / "ml-prediction-persistence-design.md").read_text(encoding="utf-8")

    assert "| Production accuracy established | **No** |" in card
    assert "No production accuracy is established" in serving
    assert "Production accuracy is not established" in runtime
    assert "Stage 6.8 makes no" in design and "accuracy claim" in design

    # And the artifact still says it in machine-readable form -- since Stage SF, with one more
    # claim beside it: a forecast on a small hotel's own scale is not an accurate one.
    assert APPROVED_MODEL.model_version == "demand_baseline_v2"
    assert APPROVED_MODEL.expected_claims["production_accuracy_established"] is False
    assert APPROVED_MODEL.expected_claims["small_hotel_accuracy_established"] is False


# --- the capacity report: beside the prediction, never applied to it ------------------------


def with_rooms(rooms: int) -> tuple[DemandPredictionService, FakePredictions, FakeRooms]:
    session = FakeSession()
    recorder = FakePredictions()
    counter = FakeRooms(rooms)
    service = DemandPredictionService(
        session,  # type: ignore[arg-type]
        FakeDemand(40),  # type: ignore[arg-type]
        recorder,  # type: ignore[arg-type]
        FakeScope(FakeHotel(id=7, public_id=uuid.uuid4())),  # type: ignore[arg-type]
        counter,  # type: ignore[arg-type]
        FakeObservation(),  # type: ignore[arg-type]
    )
    return service, recorder, counter


def model_answers(monkeypatch: pytest.MonkeyPatch, value: float) -> None:
    """Pin what the model returns, so each boundary is exact rather than approximate."""
    monkeypatch.setattr(
        "app.services.ml_serving.predict_room_nights", lambda *_args, **_kwargs: value
    )


@pytest.mark.parametrize(
    ("value", "rooms", "exceeds"),
    [
        (14.99, 15, False),  # below capacity
        (15.0, 15, False),  # exactly at capacity: a possible occupancy
        (15.01, 15, True),  # above capacity
        (165.88738625163177, 15, True),  # the demo harbour hotel's case under the v1 model
        (0.0, 0, False),  # no active rooms, and nothing predicted
        (0.5, 0, True),  # no active rooms: any occupancy exceeds them
    ],
)
def test_the_capacity_report_compares_one_day_strictly_and_changes_nothing(
    artifact: ArtifactLocation,
    monkeypatch: pytest.MonkeyPatch,
    value: float,
    rooms: int,
    exceeds: bool,
) -> None:
    """Strictly greater, as the occupancy forecast's `capacity_clamped` is. Zero rooms follows the
    same rule: occupied cannot exceed available, so any positive estimate exceeds none."""
    artifact_store.configure(artifact)
    model_answers(monkeypatch, value)
    service, recorder, _ = with_rooms(rooms)

    response = service.forecast_demand(uuid.uuid4(), TARGET, 7)

    assert response.available_room_nights == rooms
    assert response.exceeds_capacity is exceeds
    # The model's number, untouched, in the response and in the stored row.
    assert response.predicted_room_nights == value
    assert recorder.recorded[0]["predicted_room_nights"] == value
    assert "available_room_nights" not in recorder.recorded[0]
    assert "exceeds_capacity" not in recorder.recorded[0]


def test_capacity_never_moves_the_real_models_number(artifact: ArtifactLocation) -> None:
    """The same history scored for a 1-room and a 1000-room hotel: one number, two reports."""
    artifact_store.configure(artifact)
    tiny, _, _ = with_rooms(1)
    large, _, _ = with_rooms(1000)

    small_report = tiny.forecast_demand(uuid.uuid4(), TARGET, 7)
    large_report = large.forecast_demand(uuid.uuid4(), TARGET, 7)

    assert small_report.predicted_room_nights == large_report.predicted_room_nights
    assert small_report.predicted_room_nights > 1
    assert small_report.exceeds_capacity is True
    assert large_report.exceeds_capacity is False


def test_capacity_is_counted_for_the_scoped_hotel_once(artifact: ArtifactLocation) -> None:
    artifact_store.configure(artifact)
    service, _, counter = with_rooms(15)

    service.forecast_demand(uuid.uuid4(), TARGET, 7)

    assert counter.asked == [7]


def test_a_refusal_reads_no_capacity_and_reports_none(artifact: ArtifactLocation) -> None:
    """The error paths are unchanged: a refused forecast never gets as far as capacity."""
    artifact_store.configure(artifact)
    session = FakeSession()
    counter = FakeRooms(15)
    service = DemandPredictionService(
        session,  # type: ignore[arg-type]
        FakeDemand(None),  # type: ignore[arg-type]
        FakePredictions(),  # type: ignore[arg-type]
        FakeScope(FakeHotel(id=7, public_id=uuid.uuid4())),  # type: ignore[arg-type]
        counter,  # type: ignore[arg-type]
        FakeObservation(()),  # type: ignore[arg-type]
    )

    with pytest.raises(InsufficientHistoryError):
        service.forecast_demand(uuid.uuid4(), TARGET, 7)

    assert counter.asked == []
