"""R2.4 -- the 7-, 14- and 28-day demand models are served, one approved model per horizon.

What these tests pin, without a database:

* **The table.** Exactly three horizons, one model each. Since Stage SF they are the scale-free
  ``demand_baseline_v2``, ``demand_h14_v2`` and ``demand_h28_v2``, each carrying exactly the
  identity its committed Stage SF record holds (version, dataset checksum, canonical digest,
  columns, horizon, claims), and each reading the inputs its v1 predecessor read.
* **The inputs.** A horizon model's feature vector is the training contract's own row
  (:func:`app.ml.dataset.build_row`) restricted to the model's columns -- the same primitives,
  so serving and training cannot drift into two definitions. A gap in a rolling window is
  insufficient history, never a zero; on-the-books is required, and zero is a value.
* **The store.** Each model is loaded once and verified against its own identity and its own
  probe grid; a 14-day artifact presented as the 28-day model, or one whose claims were edited,
  is refused.
* **The refusals.** A horizon no model forecasts at is refused on the forecast path and on the
  accuracy path, with one message.
* **Accuracy and drift** see only the horizon they measure.
"""

from __future__ import annotations

import datetime as dt
import json
import uuid
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from app.core.errors import ValidationError
from app.ml import artifact_store
from app.ml.accuracy import ScoredCandidate
from app.ml.artifact_store import ArtifactLocation
from app.ml.dataset import HotelHistory, build_row
from app.ml.serving import (
    APPROVED_MODEL,
    APPROVED_MODEL_H14,
    APPROVED_MODEL_H28,
    APPROVED_MODELS,
    SCALE_FREE_CLAIMS,
    SERVED_HORIZONS,
    ApprovedModel,
    ArtifactRejectedError,
    InsufficientFeatureHistoryError,
    ServingError,
    UnservedHorizonError,
    approved_model_for,
    build_feature_values,
    feature_window,
)
from app.schemas.ml_serving import UNSERVED_HORIZON_MESSAGE
from app.services.ml_accuracy import DemandAccuracyService
from app.services.ml_performance import ForecastPerformanceService
from tests.artifact_builder import build_horizon_artifact, rewrite

ROOT = Path(__file__).resolve().parents[2]
TARGET = dt.date(2026, 9, 1)
HORIZON_MODELS = (APPROVED_MODEL_H14, APPROVED_MODEL_H28)

#: The record of the 28-day model R2.4 served, which ``build_production_horizon_artifact`` still
#: reproduces. Its refusal tests are held against this record, not the served one: a v2 record
#: handed to the v1 builder would be refused for its version alone, whatever else was edited.
V1_RECORD_H28 = ROOT / "ml" / "models" / "demand_h28_v1" / "artifact.json"


def committed_record(model: ApprovedModel) -> dict[str, Any]:
    path = ROOT / "ml" / "models" / model.model_version / "artifact.json"
    loaded: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return loaded


def flat_history(model: ApprovedModel, level: int = 120) -> dict[dt.date, int]:
    window = feature_window(TARGET, model=model)
    return {window.date_from + dt.timedelta(days=i): level for i in range(window.days)}


# --- the table ------------------------------------------------------------------------------------


def test_exactly_three_horizons_are_served_one_model_each() -> None:
    assert SERVED_HORIZONS == (7, 14, 28)
    assert {days: model.model_version for days, model in APPROVED_MODELS.items()} == {
        7: "demand_baseline_v2",
        14: "demand_h14_v2",
        28: "demand_h28_v2",
    }
    for days, model in APPROVED_MODELS.items():
        assert model.forecast_horizon_days == days


def test_the_7_day_model_reads_the_nine_inputs_served_since_stage_6_6() -> None:
    assert APPROVED_MODELS[7] is APPROVED_MODEL
    assert APPROVED_MODEL.canonical_model_digest == (
        "d4ac66ef47f3a199290d2c8c36c3fba0139706cde465e0d62b01425441812305"
    )
    assert len(APPROVED_MODEL.feature_columns) == 9
    assert APPROVED_MODEL.rolling_windows == ()
    assert APPROVED_MODEL.uses_on_books is False


def test_the_7_day_model_is_exactly_its_committed_record() -> None:
    record = committed_record(APPROVED_MODEL)
    assert record["model"]["model_version"] == APPROVED_MODEL.model_version
    assert record["model"]["forecast_horizon_days"] == 7
    assert record["dataset"]["dataset_sha256"] == APPROVED_MODEL.dataset_sha256
    assert record["dataset"]["feature_columns"] == list(APPROVED_MODEL.feature_columns)
    assert record["artifact"]["canonical_model_digest"] == APPROVED_MODEL.canonical_model_digest
    assert record["claims"] == dict(APPROVED_MODEL.expected_claims) == dict(SCALE_FREE_CLAIMS)


@pytest.mark.parametrize("model", HORIZON_MODELS, ids=lambda m: m.model_version)
def test_a_horizon_model_is_exactly_its_committed_record(model: ApprovedModel) -> None:
    record = committed_record(model)
    assert record["schema_version"] == model.schema_version
    assert record["model"]["model_name"] == model.model_name
    assert record["model"]["model_version"] == model.model_version
    assert record["model"]["forecast_horizon_days"] == model.forecast_horizon_days
    assert record["dataset"]["dataset_version"] == model.dataset_version
    assert record["dataset"]["feature_version"] == model.feature_version
    assert record["dataset"]["dataset_sha256"] == model.dataset_sha256
    assert record["dataset"]["feature_columns"] == list(model.feature_columns)
    assert record["artifact"]["canonical_model_digest"] == model.canonical_model_digest
    assert record["artifact"]["format"] == model.artifact_format
    assert record["claims"] == dict(model.expected_claims) == dict(SCALE_FREE_CLAIMS)
    assert all(value is False for value in model.expected_claims.values())
    assert model.uses_on_books
    assert "on_books_room_nights_at_cutoff" in model.feature_columns


def test_an_unserved_horizon_has_no_model() -> None:
    for days in (1, 10, 21, 30):
        with pytest.raises(UnservedHorizonError):
            approved_model_for(days)


# --- the feature window ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("model", "lookback", "cutoff"),
    [
        (APPROVED_MODEL, 28, dt.date(2026, 8, 25)),
        # The 28-day rolling window ends at the cutoff: 14 + 27 days back.
        (APPROVED_MODEL_H14, 41, dt.date(2026, 8, 18)),
        (APPROVED_MODEL_H28, 55, dt.date(2026, 8, 4)),
    ],
    ids=lambda value: getattr(value, "model_version", str(value)),
)
def test_the_window_reaches_the_longest_input_and_ends_at_the_cutoff(
    model: ApprovedModel, lookback: int, cutoff: dt.date
) -> None:
    assert model.lookback_days == lookback
    window = feature_window(TARGET, model=model)
    assert window.date_from == TARGET - dt.timedelta(days=lookback)
    assert window.date_to == cutoff
    assert window.cutoff == dt.datetime.combine(cutoff + dt.timedelta(days=1), dt.time(0), dt.UTC)


# --- the inputs -----------------------------------------------------------------------------------


@pytest.mark.parametrize("model", HORIZON_MODELS, ids=lambda m: m.model_version)
def test_serving_builds_the_training_contracts_own_row(model: ApprovedModel) -> None:
    """Not a second implementation: the same values the dataset builder would have produced."""
    demand = {
        day: 40 + (day.toordinal() * 7) % 90 for day in flat_history(model)
    }  # varied, so a wrong lag or window shows
    demand[TARGET] = 0  # build_row reads the target from the same series
    row = build_row(
        HotelHistory(
            hotel_public_id=uuid.uuid4(),
            demand_by_date=demand,
            on_books_by_date={TARGET: 37},
            rooms_existing_by_date={},
        ),
        TARGET,
        horizon_days=model.forecast_horizon_days,
        lag_days=model.lag_days,
        rolling_windows=model.rolling_windows,
    )
    served = build_feature_values(demand, TARGET, model=model, on_books_room_nights=37)

    assert tuple(served) == model.feature_columns
    assert served == {name: float(row.features[name]) for name in model.feature_columns}  # type: ignore[arg-type]


@pytest.mark.parametrize("model", HORIZON_MODELS, ids=lambda m: m.model_version)
def test_a_gap_in_a_rolling_window_is_insufficient_history(model: ApprovedModel) -> None:
    demand = flat_history(model)
    del demand[feature_window(TARGET, model=model).date_to - dt.timedelta(days=20)]
    with pytest.raises(InsufficientFeatureHistoryError):
        build_feature_values(demand, TARGET, model=model, on_books_room_nights=5)


@pytest.mark.parametrize("model", HORIZON_MODELS, ids=lambda m: m.model_version)
def test_on_the_books_is_required_and_zero_is_a_value(model: ApprovedModel) -> None:
    demand = flat_history(model)
    with pytest.raises(ServingError):
        build_feature_values(demand, TARGET, model=model)
    with pytest.raises(ServingError):
        build_feature_values(demand, TARGET, model=model, on_books_room_nights=-1)
    values = build_feature_values(demand, TARGET, model=model, on_books_room_nights=0)
    assert values["on_books_room_nights_at_cutoff"] == 0.0


def test_the_7_day_model_ignores_on_the_books() -> None:
    demand = flat_history(APPROVED_MODEL)
    assert build_feature_values(demand, TARGET) == build_feature_values(
        demand, TARGET, on_books_room_nights=99
    )


def test_the_shared_probe_grid_is_the_7_day_grid_on_its_columns() -> None:
    from ml.artifact import column_probe_matrix, probe_matrix

    assert column_probe_matrix(APPROVED_MODEL.feature_columns) == probe_matrix()


# --- the store ------------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def horizon_artifacts(
    tmp_path_factory: pytest.TempPathFactory,
) -> Iterator[dict[int, ArtifactLocation]]:
    """Both horizon models, built through the production image's own pipeline."""
    built = {
        model.forecast_horizon_days: build_horizon_artifact(
            tmp_path_factory.mktemp(f"h{model.forecast_horizon_days}"),
            model.forecast_horizon_days,
        )
        for model in HORIZON_MODELS
    }
    yield built
    for model in HORIZON_MODELS:
        artifact_store.configure(None, model=model)


def test_each_horizon_model_loads_once_and_predicts(
    horizon_artifacts: dict[int, ArtifactLocation],
) -> None:
    for model in HORIZON_MODELS:
        artifact_store.configure(horizon_artifacts[model.forecast_horizon_days], model=model)
    for model in HORIZON_MODELS:
        served = artifact_store.approved_model(model)
        assert served.model is model
        assert artifact_store.approved_model(model) is served
        value = artifact_store.predict_room_nights(
            served,
            hotel_public_id=uuid.uuid4(),
            target_date=TARGET,
            features=build_feature_values(
                flat_history(model), TARGET, model=model, on_books_room_nights=60
            ),
        )
        assert value > 0
    assert artifact_store.load_count() == 2


def test_a_14_day_artifact_is_refused_as_the_28_day_model(
    horizon_artifacts: dict[int, ArtifactLocation],
) -> None:
    artifact_store.configure(horizon_artifacts[14], model=APPROVED_MODEL_H28)
    with pytest.raises(ArtifactRejectedError):
        artifact_store.approved_model(APPROVED_MODEL_H28)


def test_a_horizon_artifact_with_an_edited_claim_is_refused(
    horizon_artifacts: dict[int, ArtifactLocation], tmp_path: Path
) -> None:
    edited = rewrite(horizon_artifacts[14], tmp_path, claims__business_value_established=True)
    artifact_store.configure(edited, model=APPROVED_MODEL_H14)
    with pytest.raises(ArtifactRejectedError):
        artifact_store.approved_model(APPROVED_MODEL_H14)


@pytest.mark.parametrize(
    ("block", "key", "value"),
    [
        ("artifact", "canonical_model_digest", "0" * 64),
        # An artifact claiming business value is one somebody edited. All six claims stay false.
        ("claims", "business_value_established", True),
    ],
    ids=["canonical-digest", "claims"],
)
def test_the_production_builder_refuses_a_record_it_does_not_reproduce(
    tmp_path: Path, block: str, key: str, value: object
) -> None:
    from ml.pipelines.build_production_artifact import ProductionArtifactError
    from ml.pipelines.build_production_horizon_artifact import build

    record = json.loads(V1_RECORD_H28.read_text(encoding="utf-8"))
    record[block][key] = value
    approved = tmp_path / "artifact.json"
    approved.write_text(json.dumps(record), encoding="utf-8")
    with pytest.raises(ProductionArtifactError):
        build(28, tmp_path / "out", approved)
    assert not (tmp_path / "out" / "model.pkl").exists()


@pytest.mark.parametrize(
    ("block", "key", "value"),
    [
        ("artifact", "canonical_model_digest", "0" * 64),
        # Stage SF's seventh claim: a forecast on a small hotel's own scale is not an accurate one.
        ("claims", "small_hotel_accuracy_established", True),
        ("model", "estimator_configuration", {"anchor": None}),
    ],
    ids=["canonical-digest", "claims", "configuration"],
)
def test_the_scale_free_builder_refuses_a_record_it_does_not_reproduce(
    tmp_path: Path, block: str, key: str, value: object
) -> None:
    from ml.pipelines.build_production_artifact import ProductionArtifactError
    from ml.pipelines.build_production_scale_free_artifact import build

    record = committed_record(APPROVED_MODEL_H28)
    record[block][key] = value
    approved = tmp_path / "artifact.json"
    approved.write_text(json.dumps(record), encoding="utf-8")
    with pytest.raises(ProductionArtifactError):
        build(28, tmp_path / "out", approved)
    assert not (tmp_path / "out" / "model.pkl").exists()


# --- the refusals ---------------------------------------------------------------------------------


class _Accuracy:
    def __init__(self) -> None:
        self.horizons: list[int] = []

    def evaluate(self, hotel_public_id: uuid.UUID, **kwargs: Any) -> Any:
        self.horizons.append(kwargs["horizon_days"])
        raise _StopError


class _StopError(Exception):
    pass


def test_the_accuracy_path_refuses_an_unserved_horizon_and_passes_a_served_one() -> None:
    accuracy = _Accuracy()
    service = ForecastPerformanceService(accuracy, object())  # type: ignore[arg-type]
    window = {"as_of_date": TARGET, "window_from": TARGET, "window_to": TARGET}

    with pytest.raises(ValidationError) as refused:
        service.forecast_accuracy(uuid.uuid4(), horizon_days=10, **window)
    assert refused.value.message == UNSERVED_HORIZON_MESSAGE
    assert accuracy.horizons == []

    for days in (14, 28):
        with pytest.raises(_StopError):
            service.forecast_accuracy(uuid.uuid4(), horizon_days=days, **window)
    assert accuracy.horizons == [14, 28]


# --- accuracy sees one horizon --------------------------------------------------------------------


def candidate(model: ApprovedModel, day: dt.date) -> ScoredCandidate:
    return ScoredCandidate(
        target_date=day,
        forecast_horizon_days=model.forecast_horizon_days,
        model_version=model.model_version,
        canonical_model_digest=model.canonical_model_digest,
        feature_digest="f" * 64,
        feature_values={"demand_lag_28": 100.0},
        predicted_room_nights=100.0,
    )


class _Predictions:
    def __init__(self, rows: list[ScoredCandidate]) -> None:
        self._rows = rows

    def scorable_predictions(self, hotel_id: int, date_from: dt.date, date_to: dt.date) -> Any:
        return list(self._rows)

    def unsettled_allocation_count(
        self, hotel_id: int, date_from: dt.date, date_to: dt.date
    ) -> int:
        return 0


class _Demand:
    def demand_by_date(self, hotel_id: int, date_from: dt.date, date_to: dt.date) -> Any:
        return {
            date_from + dt.timedelta(days=i): 100 for i in range((date_to - date_from).days + 1)
        }


class _Scope:
    def require_hotel(self, hotel_public_id: uuid.UUID) -> Any:
        class _Hotel:
            id = 1
            public_id = hotel_public_id

        return _Hotel()


@pytest.mark.parametrize("model", list(APPROVED_MODELS.values()), ids=lambda m: m.model_version)
def test_accuracy_scores_only_the_requested_horizons_predictions(model: ApprovedModel) -> None:
    day = dt.date(2026, 1, 10)
    rows = [candidate(each, day) for each in APPROVED_MODELS.values()]
    service = DemandAccuracyService(_Predictions(rows), _Demand(), _Scope())  # type: ignore[arg-type]

    evaluation = service.evaluate(
        uuid.uuid4(),
        as_of_date=dt.date(2026, 6, 1),
        window_from=day,
        window_to=day,
        horizon_days=model.forecast_horizon_days,
    )

    # One candidate -- this horizon's -- and nothing from the other two counted against it.
    assert evaluation.candidates == 1
    assert evaluation.out_of_scope_model_digest == 0
    assert [entry.model_version for entry in evaluation.by_model_version] == [model.model_version]


# --- drift observes the 7-day model only ----------------------------------------------------------


def test_drift_observes_only_the_7_day_models_predictions() -> None:
    """The 14- and 28-day rows are another population, not "out of scope" 7-day predictions."""
    from app.services.ml_drift import DemandDistributionService

    day = dt.date(2026, 1, 10)
    seven = ScoredCandidate(
        target_date=day,
        forecast_horizon_days=7,
        model_version=APPROVED_MODEL.model_version,
        canonical_model_digest=APPROVED_MODEL.canonical_model_digest,
        feature_digest="f" * 64,
        feature_values=dict.fromkeys(APPROVED_MODEL.feature_columns, 100.0),
        predicted_room_nights=100.0,
    )
    rows = [seven, candidate(APPROVED_MODEL_H14, day), candidate(APPROVED_MODEL_H28, day)]
    service = DemandDistributionService(_Predictions(rows), _Scope())  # type: ignore[arg-type]

    observed = service.observe(uuid.uuid4(), window_from=day, window_to=day).observed

    assert observed.candidates == 1
    assert observed.out_of_scope_model_digest == 0
    assert [entry.model_version for entry in observed.by_model_version] == [
        APPROVED_MODEL.model_version
    ]
