"""Stage SF: the scale-free demand models (v2), measured beside the v1 models they replace.

## Why

Every served v1 model -- ``demand_baseline_v1`` at 7 days, ``demand_h14_v1`` and
``demand_h28_v1`` at 14 and 28 -- was fitted on two Portuguese hotels selling hundreds of room
nights a night, and reads its inputs as raw counts. A tree knows only the values it was split
on, so every history below the smallest the training data held lands in the same leaves: a
hotel selling one room night a night and one selling forty got the same forecast, about 166 room
nights at 7 days, 44 at 14 and 56 at 28 (``docs/ml-model-card.md`` §14). The application's own
demo hotels have fifteen and ten rooms.

## What changes, and what does not

The inputs, the datasets, the training partition and the estimator's hyper-parameters are the
v1 models' own, unchanged. What changes is the arithmetic around the trees
(:class:`ml.models.LevelScaledRegressor`): each row is divided by its own level -- the mean of
its demand-valued inputs -- the trees learn the target in level units relative to an anchor, and
the forecast is ``max(0, anchor + level * g)``. Multiplying a hotel's demand by ``c`` multiplies
its forecast by ``c``. The anchor is the seasonal-naive lag at 7 days, where the model reads no
bookings, and the room nights already on the books at 14 and 28 days, where it does.

## How the variant was chosen, stated plainly

This stage did not pre-register its design. Several level-scaled variants were measured on the
public data before one was chosen, and every one of them is recomputed and recorded here
(:attr:`ScaleFreeSpec.variants`), with its backtest and held-out errors beside the chosen one's:
an unweighted ratio fit was tried first at 7 days and was clearly worse than the seasonal-naive
baseline. The rule then applied is mechanical -- the lowest pooled MAE on the rolling-origin
backtest, the project's measurement of record -- and :func:`selected_variant` re-derives it on
every run; a test holds the result to the served configuration. Because the rule was chosen after
the numbers were seen, the chosen variant's figures carry selection bias and are not an unbiased
estimate of anything. The held-out partitions were seen during that exploration too, so they are
not an independent confirmation either.

## What the record says, and what it does not

For each horizon, ``ml/models/<v2 version>/evaluation.json`` holds the variants, the backtest
and the held-out comparison of v2, v1 and the seasonal-naive baseline on exactly the same rows,
the equivariance check, and a probe of flat small histories through both models; ``artifact.json``
beside it describes the fitted v2 model in the ``artifact_v1`` schema the serving loader reads.
The v1 model is refitted here and its canonical digest is required to equal the approved one
before any comparison is made, so "v1" means the model that was served.

On the two public hotels v2 is less accurate than v1 -- slightly at 7 days, by roughly a half at
14 and 28 -- and the records say so; it stays well ahead of the seasonal-naive baseline at 14 and
28 days and level with it at 7. That accuracy is what v1 gained from knowing those two hotels'
absolute scale, which is the same property that made it answer 166 for a ten-room hotel. How v2
does on genuinely small hotels is **not** established by anything here: no public dataset of
small hotels was found (R2.4's feasibility record), and the only evidence at small scale is the
thinning diagnostic in :mod:`ml.scale_diagnostic` -- the same two hotels' bookings, thinned.
Every claim stays false, one more is added (``small_hotel_accuracy_established``), and serving is
still authorised only by ``APPROVED_MODELS`` in ``backend/app/ml/serving.py``.
"""

from __future__ import annotations

import datetime as dt
import platform
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy
import scipy
import sklearn

from app.ml.dataset import calendar_features
from ml.artifact import (
    ARTIFACT_FORMAT,
    ARTIFACT_SCHEMA_VERSION,
    HELD_OUT_PARTITIONS,
    PICKLE_PROTOCOL,
    PROBE_DIGITS,
    PROBE_ROWS,
    TRAINING_PARTITION,
    TRAINING_ROW_ORDER,
    assert_all_finite,
    assert_no_held_out_row,
    column_probe_matrix,
    column_probe_predictions,
    serialise_model,
    train_artifact,
    training_rows,
)
from ml.artifact import canonical_model_digest as v1_canonical_digest
from ml.evaluation import (
    DEFAULT_MINIMUM_TRAIN_DAYS,
    EvaluationResult,
    RollingOriginPolicy,
    evaluate,
)
from ml.horizons import canonical_model_digest as horizon_canonical_digest
from ml.horizons import spec_for, train_horizon_artifact
from ml.loading import (
    REPOSITORY_ROOT,
    ProcessedDataset,
    ProcessedRow,
    load_dataset_manifest,
    load_processed_dataset,
    require_versions,
    verify_against_manifest,
)
from ml.manifests import serialise
from ml.metrics import METRIC_DEFINITIONS, MetricSet, difference, metric_set
from ml.models import (
    ON_BOOKS_FEATURE,
    WEIGHT_NONE,
    EstimatorConfig,
    LearnedModel,
    LevelScaledConfig,
    ModelConfig,
    demand_valued,
    design_matrix,
    seasonal_naive_predictions,
    select_model_features,
)
from ml.pipelines.offline_demand import sha256_hex
from ml.registry import configuration_checksum

STAGE = "SF"
PROTOCOL_VERSION = "scale_free_v1"
EVALUATION_SCHEMA_VERSION = "scale_free_evaluation_v1"
STATUS = "offline_research_candidate"
DATASET_VERSION = "v1"
FEATURE_VERSION = "v1"

#: Every claim is false. The first six are the horizon models' own; the seventh is this stage's:
#: forecasting on a small hotel's own scale is not the same as forecasting it accurately, and no
#: real small-hotel data has measured the second.
CLAIMS: Mapping[str, bool] = {
    "production_ready": False,
    "production_accuracy_established": False,
    "cross_hotel_generalisation_established": False,
    "business_value_established": False,
    "serving_enabled": False,
    "uncertainty_quantified": False,
    "small_hotel_accuracy_established": False,
}

#: The flat histories the small-history probe feeds both models, in room nights a night.
PROBE_LEVELS: tuple[int, ...] = (0, 1, 3, 5, 10, 15, 40, 60, 100, 200)

#: The target dates of that probe: one in each season, and Christmas Eve.
PROBE_DATES: tuple[dt.date, ...] = (
    dt.date(2026, 1, 14),
    dt.date(2026, 4, 15),
    dt.date(2026, 8, 31),
    dt.date(2026, 10, 14),
    dt.date(2026, 12, 24),
)

#: The scale factors of the equivariance check. Powers of two, so that scaling is exact in binary
#: floating point and "the same forecast, scaled" can be required bit for bit.
EQUIVARIANCE_FACTORS: tuple[float, ...] = (2.0**-6, 2.0**-3, 2.0**3)

SELECTION_RULE = (
    "among the variants recorded for a horizon, the one with the lowest pooled MAE on that "
    "horizon's rolling-origin backtest (paired with its seasonal-naive baseline); ties go to the "
    "earlier variant. Applied after every variant had been measured, so it is a disclosed choice, "
    "not a pre-registered one."
)
COMPARISON_RULE = (
    "v2, v1 and the seasonal-naive baseline are compared on the rows where all three produced a "
    "forecast. Differences are v2 minus the other (negative = smaller v2 error). No threshold is "
    "applied and no number is a verdict."
)
PROBE_RULE = (
    "a flat history: every lag and rolling mean equal to the level, and on-the-books (where the "
    "model reads it) half of it, rounded down. Calendar features from the probe date. Synthetic "
    "inputs, not data: the probe shows what each model computes, not how accurate it is."
)

LIMITATIONS: tuple[str, ...] = (
    "Not pre-registered: the variants were measured on the public data before one was chosen, and "
    "the held-out partitions were among the numbers seen. The chosen variant's figures carry "
    "selection bias.",
    "Same two hotels: every figure here comes from the two Portuguese hotels of 2015-2017 that the "
    "models were fitted on. Nothing here establishes generalisation to other hotels.",
    "Small hotels unmeasured: no target in the public data is anywhere near a ten-room hotel. "
    "Scale-equivariance makes the forecast proportionate, not accurate; the thinning diagnostic "
    "is the only evidence at small scale, and it is synthetic.",
    "Capacity unknown: the model never sees a hotel's room count, so a forecast can still exceed "
    "it. The server reports when it does and alters nothing.",
    "Point forecasts only: no interval, no uncertainty quantification.",
)


class ScaleFreeError(Exception):
    """A dataset, predecessor or record that is not the one this stage describes."""


# --- the three models ----------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class ScaleFreeSpec:
    """One served horizon: the v1 model it replaces, its data, and the variants measured for it."""

    horizon_days: int
    model_name: str
    model_version: str
    predecessor_version: str
    predecessor_digest: str
    dataset_name: str
    dataset_sha256: str
    dataset_horizon_days: int
    feature_columns: tuple[str, ...]
    baseline_lag_days: int
    served: LevelScaledConfig
    variants: tuple[tuple[str, LevelScaledConfig], ...]

    def __post_init__(self) -> None:
        if self.served not in [config for _, config in self.variants]:
            raise ScaleFreeError(f"{self.model_version}: the served configuration is not a variant")
        anchors = [config.anchor for _, config in self.variants if config.anchor is not None]
        unknown = [name for name in anchors if name not in self.feature_columns]
        if unknown:
            raise ScaleFreeError(f"{self.model_version}: anchors {unknown} are not model inputs")

    @property
    def dataset_path(self) -> Path:
        return REPOSITORY_ROOT / "ml" / "data" / "processed" / f"{self.dataset_name}.csv"

    @property
    def manifest_path(self) -> Path:
        return REPOSITORY_ROOT / "ml" / "manifests" / f"{self.dataset_name}.json"

    @property
    def model_directory(self) -> Path:
        return REPOSITORY_ROOT / "ml" / "models" / self.model_version

    @property
    def baseline_method(self) -> str:
        return f"seasonal_naive_{self.baseline_lag_days}"

    @property
    def rolling_origin(self) -> RollingOriginPolicy:
        """Stage 6.3's rule at this horizon: 365 training days, evaluation windows that tile."""
        return RollingOriginPolicy(
            horizon_days=self.horizon_days,
            minimum_train_days=DEFAULT_MINIMUM_TRAIN_DAYS,
            step_days=self.horizon_days,
        )

    def as_dict(self) -> dict[str, object]:
        return {
            "horizon_days": self.horizon_days,
            "model_name": self.model_name,
            "model_version": self.model_version,
            "predecessor_version": self.predecessor_version,
            "predecessor_canonical_model_digest": self.predecessor_digest,
            "dataset_name": self.dataset_name,
            "dataset_sha256": self.dataset_sha256,
            "dataset_horizon_days": self.dataset_horizon_days,
            "feature_columns": list(self.feature_columns),
            "baseline_method": self.baseline_method,
            "rolling_origin": self.rolling_origin.as_dict(),
            "served_configuration": self.served.as_dict(),
            "variants": [
                {"label": label, "configuration": config.as_dict()}
                for label, config in self.variants
            ],
        }


_CALENDAR = ("day_of_week", "day_of_month", "month", "week_of_year", "day_of_year", "is_weekend")
_ROLLING = ("demand_rolling_mean_7", "demand_rolling_mean_14", "demand_rolling_mean_28")

#: The 7-day model: ``demand_baseline_v1``'s nine inputs, anchored on last week's demand.
SEVEN_DAY = ScaleFreeSpec(
    horizon_days=7,
    model_name="demand_baseline",
    model_version="demand_baseline_v2",
    predecessor_version="demand_baseline_v1",
    predecessor_digest="436bf6b3cc5f1a2cc1a2e7fa5e971cedcd0405aa5b7f07a84967b293118a8f70",
    dataset_name="demand_daily_v1",
    dataset_sha256="904b819f84f252350ad3387db60fa8fb18f56771447b2c369f3741f65f57095d",
    dataset_horizon_days=1,
    feature_columns=(*_CALENDAR, "demand_lag_7", "demand_lag_14", "demand_lag_28"),
    baseline_lag_days=7,
    served=LevelScaledConfig(anchor="demand_lag_7"),
    variants=(
        ("ratio, unweighted", LevelScaledConfig(anchor=None, weighting=WEIGHT_NONE)),
        ("ratio, level-squared weights", LevelScaledConfig(anchor=None)),
        (
            "anchored on demand_lag_7, unweighted",
            LevelScaledConfig(anchor="demand_lag_7", weighting=WEIGHT_NONE),
        ),
        (
            "anchored on demand_lag_7, level-squared weights",
            LevelScaledConfig(anchor="demand_lag_7"),
        ),
    ),
)

#: The 14-day model: ``demand_h14_v1``'s twelve inputs, anchored on the room nights on the books.
FOURTEEN_DAY = ScaleFreeSpec(
    horizon_days=14,
    model_name="demand_horizon",
    model_version="demand_h14_v2",
    predecessor_version="demand_h14_v1",
    predecessor_digest="37296b0aa1c1a79bf3bb275c8e6f6103240d4588775510a9bdf0300c9cb115cc",
    dataset_name="demand_daily_h14_v1",
    dataset_sha256="56f9dfcce9d0ed685d7d24174f22a76efa180d71da8d3eb4604deea352e80fef",
    dataset_horizon_days=14,
    feature_columns=(*_CALENDAR, "demand_lag_14", "demand_lag_28", *_ROLLING, ON_BOOKS_FEATURE),
    baseline_lag_days=14,
    served=LevelScaledConfig(anchor=ON_BOOKS_FEATURE),
    variants=(
        (
            "anchored on demand_lag_14, level-squared weights",
            LevelScaledConfig(anchor="demand_lag_14"),
        ),
        ("ratio, level-squared weights", LevelScaledConfig(anchor=None)),
        (
            "anchored on on-the-books, level-squared weights",
            LevelScaledConfig(anchor=ON_BOOKS_FEATURE),
        ),
    ),
)

#: The 28-day model: ``demand_h28_v1``'s eleven inputs, anchored on the room nights on the books.
TWENTY_EIGHT_DAY = ScaleFreeSpec(
    horizon_days=28,
    model_name="demand_horizon",
    model_version="demand_h28_v2",
    predecessor_version="demand_h28_v1",
    predecessor_digest="2c716f3386207a8cfc4edc881bf3d6c244a3b6e8fb8bc32b4924963f3b1c2782",
    dataset_name="demand_daily_h28_v1",
    dataset_sha256="61c51f4fe068bc3d52292cff659a1d32b88ab7794317b010f745364a1a139e11",
    dataset_horizon_days=28,
    feature_columns=(*_CALENDAR, "demand_lag_28", *_ROLLING, ON_BOOKS_FEATURE),
    baseline_lag_days=28,
    served=LevelScaledConfig(anchor=ON_BOOKS_FEATURE),
    variants=(
        (
            "anchored on demand_lag_28, level-squared weights",
            LevelScaledConfig(anchor="demand_lag_28"),
        ),
        ("ratio, level-squared weights", LevelScaledConfig(anchor=None)),
        (
            "anchored on on-the-books, level-squared weights",
            LevelScaledConfig(anchor=ON_BOOKS_FEATURE),
        ),
    ),
)

#: The three, in the one order every record and report uses.
SPECS: tuple[ScaleFreeSpec, ...] = (SEVEN_DAY, FOURTEEN_DAY, TWENTY_EIGHT_DAY)


def spec_for_horizon(horizon_days: int) -> ScaleFreeSpec:
    for spec in SPECS:
        if spec.horizon_days == horizon_days:
            return spec
    raise ScaleFreeError(f"no scale-free model is defined at {horizon_days} days")


def protocol_settings() -> dict[str, object]:
    """Everything ``scale_free_v1`` fixes, as data."""
    return {
        "protocol_version": PROTOCOL_VERSION,
        "stage": STAGE,
        "models": [spec.as_dict() for spec in SPECS],
        "selection_rule": SELECTION_RULE,
        "comparison_rule": COMPARISON_RULE,
        "probe_rule": PROBE_RULE,
        "probe_levels": list(PROBE_LEVELS),
        "probe_dates": [day.isoformat() for day in PROBE_DATES],
        "equivariance_factors": list(EQUIVARIANCE_FACTORS),
        "held_out_partitions": list(HELD_OUT_PARTITIONS),
        "metrics": dict(METRIC_DEFINITIONS),
        "limitations": list(LIMITATIONS),
        "claims": dict(CLAIMS),
    }


def protocol_digest() -> str:
    return sha256_hex(serialise(protocol_settings()))


#: ``scale_free_v1``'s checksum. Pinned AFTER the exploratory measurements, not before: it
#: guards the record against a silent change to a variant, a rule or a claim, and it
#: pre-registers nothing.
PROTOCOL_SHA256 = "01ed17b5c214d65717ca9c4406e9355e5a82c67b36a4ec77d72cb0052076fb5f"


def assert_protocol_pinned() -> None:
    computed = protocol_digest()
    if computed != PROTOCOL_SHA256:
        raise ScaleFreeError(
            f"{PROTOCOL_VERSION} hashes to {computed}, not the pinned {PROTOCOL_SHA256}; a "
            "variant, rule, limitation or claim changed"
        )


# --- data ----------------------------------------------------------------------------------------


def load_spec_dataset(spec: ScaleFreeSpec) -> ProcessedDataset:
    """The committed dataset of this horizon, verified by digest and manifest before any use."""
    manifest = load_dataset_manifest(spec.manifest_path)
    require_versions(manifest, dataset_version=DATASET_VERSION, feature_version=FEATURE_VERSION)
    dataset = load_processed_dataset(spec.dataset_path)
    verify_against_manifest(dataset, manifest)
    if dataset.sha256 != spec.dataset_sha256:
        raise ScaleFreeError(
            f"{dataset.path.name} hashes to {dataset.sha256}, not {spec.dataset_sha256}"
        )
    selection = select_model_features(
        dataset.feature_names,
        horizon_days=spec.horizon_days,
        dataset_horizon_days=spec.dataset_horizon_days,
    )
    if selection.selected != spec.feature_columns:
        raise ScaleFreeError(
            f"{spec.model_version}: the admissible columns are {list(selection.selected)}, not "
            f"{list(spec.feature_columns)}"
        )
    return dataset


# --- measurement ---------------------------------------------------------------------------------


def backtest(
    spec: ScaleFreeSpec, dataset: ProcessedDataset, config: ModelConfig
) -> EvaluationResult:
    """The rolling-origin backtest at this horizon, on this horizon's dataset, with its baseline."""
    return evaluate(
        dataset.rows,
        policy=spec.rolling_origin,
        config=config,
        feature_names=dataset.feature_names,
        dataset_horizon_days=spec.dataset_horizon_days,
        baseline_lag_days=spec.baseline_lag_days,
    )


def _round(value: float | None, digits: int = 6) -> float | None:
    return None if value is None else round(value, digits)


def _metrics(actuals: Sequence[float], forecasts: Sequence[float]) -> dict[str, object]:
    return metric_set(actuals, forecasts).as_dict()


def _three_way(
    actuals: Sequence[float],
    v2: Sequence[float],
    v1: Sequence[float],
    baseline: Sequence[float],
) -> dict[str, object]:
    """The three methods' metrics on one paired set, and v2's differences from the other two."""
    sets: dict[str, MetricSet] = {
        "v2": metric_set(actuals, v2),
        "v1": metric_set(actuals, v1),
        "baseline": metric_set(actuals, baseline),
    }
    return {
        "paired_observations": len(actuals),
        "mean_actual_room_nights": _round(sum(actuals) / len(actuals)) if actuals else None,
        **{name: metrics.as_dict() for name, metrics in sets.items()},
        "v2_minus_v1": {
            name: _round(difference(getattr(sets["v2"], name), getattr(sets["v1"], name)))
            for name in ("mae", "rmse", "smape")
        },
        "v2_minus_baseline": {
            name: _round(difference(getattr(sets["v2"], name), getattr(sets["baseline"], name)))
            for name in ("mae", "rmse", "smape")
        },
    }


def paired_backtest(v2: EvaluationResult, v1: EvaluationResult) -> dict[str, object]:
    """v2, v1 and the baseline on the backtest rows where all three forecast, pooled and by hotel.

    The two backtests ran on the same rows under the same origins, so their predictions pair up
    one for one; that is checked rather than assumed, together with the baseline being the same
    number in both.
    """
    keyed = {(p.fold_index, p.hotel_key, p.target_date): p for p in v1.predictions}
    if len(keyed) != len(v2.predictions):
        raise ScaleFreeError("the v1 and v2 backtests did not evaluate the same rows")
    groups: dict[str, list[tuple[float, float, float, float]]] = {"pooled": []}
    for prediction in v2.predictions:
        other = keyed.get((prediction.fold_index, prediction.hotel_key, prediction.target_date))
        if other is None or other.actual != prediction.actual:
            raise ScaleFreeError("the v1 and v2 backtests did not evaluate the same rows")
        if other.baseline != prediction.baseline:
            raise ScaleFreeError("the baseline differs between two backtests of the same rows")
        if None in (prediction.learned, other.learned, prediction.baseline):
            continue
        assert prediction.learned is not None and other.learned is not None
        assert prediction.baseline is not None
        entry = (float(prediction.actual), prediction.learned, other.learned, prediction.baseline)
        groups["pooled"].append(entry)
        groups.setdefault(prediction.hotel_key, []).append(entry)
    return {
        name: _three_way(
            [a for a, _, _, _ in rows],
            [b for _, b, _, _ in rows],
            [c for _, _, c, _ in rows],
            [d for _, _, _, d in rows],
        )
        for name, rows in sorted(groups.items())
    }


def held_out_rows(dataset: ProcessedDataset, partition: str) -> tuple[ProcessedRow, ...]:
    rows = tuple(
        sorted(
            (row for row in dataset.rows if row.partition == partition),
            key=lambda row: (row.target_date, row.hotel_key),
        )
    )
    if not rows:
        raise ScaleFreeError(f"{dataset.path.name} has no {partition!r} rows")
    return rows


def held_out_comparison(
    spec: ScaleFreeSpec,
    dataset: ProcessedDataset,
    v2: LearnedModel,
    v1: LearnedModel,
) -> dict[str, object]:
    """The training-partition fits of v2 and v1, scored on each held-out partition, paired."""
    out: dict[str, object] = {}
    for partition in HELD_OUT_PARTITIONS:
        rows = held_out_rows(dataset, partition)
        learned = v2.predict(rows)
        previous = v1.predict(rows)
        baseline = seasonal_naive_predictions(
            rows, lag_days=spec.baseline_lag_days, horizon_days=spec.horizon_days
        )
        triples = [
            (float(row.target_room_nights), a, b, c)
            for row, a, b, c in zip(rows, learned, previous, baseline, strict=True)
            if a is not None and b is not None and c is not None
        ]
        out[partition] = {
            "start": rows[0].target_date.isoformat(),
            "end": rows[-1].target_date.isoformat(),
            "rows": len(rows),
            **_three_way(
                [t[0] for t in triples],
                [t[1] for t in triples],
                [t[2] for t in triples],
                [t[3] for t in triples],
            ),
        }
    return out


def variant_held_out(
    spec: ScaleFreeSpec, dataset: ProcessedDataset, model: LearnedModel
) -> dict[str, object]:
    """One variant's MAE on each held-out partition, beside the baseline on the same rows."""
    out: dict[str, object] = {}
    for partition in HELD_OUT_PARTITIONS:
        rows = held_out_rows(dataset, partition)
        learned = model.predict(rows)
        baseline = seasonal_naive_predictions(
            rows, lag_days=spec.baseline_lag_days, horizon_days=spec.horizon_days
        )
        pairs = [
            (float(row.target_room_nights), a, b)
            for row, a, b in zip(rows, learned, baseline, strict=True)
            if a is not None and b is not None
        ]
        actuals = [a for a, _, _ in pairs]
        out[partition] = {
            "paired_observations": len(pairs),
            "learned": _metrics(actuals, [b for _, b, _ in pairs]),
            "baseline": _metrics(actuals, [c for _, _, c in pairs]),
        }
    return out


def selected_variant(results: Sequence[tuple[str, float]]) -> str:
    """:data:`SELECTION_RULE`, as code: the lowest pooled backtest MAE, ties to the earlier."""
    if not results:
        raise ScaleFreeError("there are no variants to select from")
    best_label, best_mae = results[0]
    for label, mae in results[1:]:
        if mae < best_mae:
            best_label, best_mae = label, mae
    return best_label


# --- the fitted models ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class ScaleFreeArtifact:
    """A v2 model fitted once on its dataset's declared training partition."""

    spec: ScaleFreeSpec
    model: LearnedModel
    training_start: dt.date
    training_end: dt.date
    partition_rows: int
    fitted_rows: int
    held_out_for_missing_features: int
    training_hotels: tuple[str, ...]
    dataset_sha256: str

    @property
    def estimator(self) -> Any:
        return self.model.estimator


def train_scale_free_artifact(spec: ScaleFreeSpec, dataset: ProcessedDataset) -> ScaleFreeArtifact:
    """Stage 6.5's training rules -- declared partition, no held-out row, finite inputs."""
    if dataset.sha256 != spec.dataset_sha256:
        raise ScaleFreeError(f"{spec.model_version} is fitted only on {spec.dataset_sha256}")
    rows = training_rows(dataset)
    assert_no_held_out_row(rows, dataset)
    assert_all_finite(rows, spec.feature_columns)
    matrix = design_matrix(rows, spec.feature_columns)
    if not matrix.features:
        raise ScaleFreeError(f"no {TRAINING_PARTITION!r} row has every selected feature")
    fitted = [rows[index] for index in matrix.used]
    model = LearnedModel.fit(rows, spec.feature_columns, spec.served)
    return ScaleFreeArtifact(
        spec=spec,
        model=model,
        training_start=min(row.target_date for row in fitted),
        training_end=max(row.target_date for row in fitted),
        partition_rows=len(rows),
        fitted_rows=len(fitted),
        held_out_for_missing_features=len(matrix.skipped),
        training_hotels=tuple(sorted({row.hotel_key for row in fitted})),
        dataset_sha256=dataset.sha256,
    )


def predecessor_model(spec: ScaleFreeSpec, dataset: ProcessedDataset) -> LearnedModel:
    """The v1 model this one replaces, refitted -- and refused unless it is the approved one."""
    if spec.horizon_days == SEVEN_DAY.horizon_days:
        trained = train_artifact(
            dataset, dataset_version=DATASET_VERSION, feature_version=FEATURE_VERSION
        )
        digest = v1_canonical_digest(trained)
        model = trained.model
    else:
        horizon = train_horizon_artifact(spec_for(spec.horizon_days), dataset)
        digest = horizon_canonical_digest(horizon)
        model = horizon.model
    if digest != spec.predecessor_digest:
        raise ScaleFreeError(
            f"the refitted {spec.predecessor_version} hashes to {digest}, not the approved "
            f"{spec.predecessor_digest}; no comparison is made against another model"
        )
    if model.feature_names != spec.feature_columns:
        raise ScaleFreeError(
            f"{spec.predecessor_version} does not read {spec.model_version}'s inputs"
        )
    return model


def canonical_model_digest(artifact: ScaleFreeArtifact) -> str:
    """What the model computes, as a digest: Stage 6.5's definition, over this model's grid."""
    payload = {
        "canonical_digest_version": ARTIFACT_SCHEMA_VERSION,
        "feature_columns": list(artifact.spec.feature_columns),
        "estimator_configuration": artifact.spec.served.as_dict(),
        "forecast_horizon_days": artifact.spec.horizon_days,
        "training_row_count": artifact.fitted_rows,
        "training_start_date": artifact.training_start.isoformat(),
        "training_end_date": artifact.training_end.isoformat(),
        "probe_rows": PROBE_ROWS,
        "probe_digits": PROBE_DIGITS,
        "probe_predictions": list(
            column_probe_predictions(artifact.estimator, artifact.spec.feature_columns)
        ),
    }
    return sha256_hex(serialise(payload))


def model_payload(artifact: ScaleFreeArtifact) -> bytes:
    return serialise_model(artifact.estimator)


# --- the scale checks ----------------------------------------------------------------------------


def _flat_row(spec: ScaleFreeSpec, day: dt.date, level: int) -> list[float]:
    calendar = calendar_features(day)
    row: list[float] = []
    for name in spec.feature_columns:
        if not demand_valued(name):
            row.append(float(calendar[name]))
        elif name == ON_BOOKS_FEATURE:
            row.append(float(level // 2))
        else:
            row.append(float(level))
    return row


def small_history_probe(spec: ScaleFreeSpec, v2: Any, v1: Any) -> list[dict[str, object]]:
    """Both models' forecasts for flat histories of every :data:`PROBE_LEVELS` level."""
    out: list[dict[str, object]] = []
    for day in PROBE_DATES:
        rows = [_flat_row(spec, day, level) for level in PROBE_LEVELS]
        new = v2.predict(rows)
        old = v1.predict(rows)
        out.append(
            {
                "target_date": day.isoformat(),
                "forecasts": [
                    {
                        "level_room_nights": level,
                        "v2": round(float(a), 2),
                        "v1": round(float(b), 2),
                    }
                    for level, a, b in zip(PROBE_LEVELS, new, old, strict=True)
                ],
            }
        )
    return out


def equivariance_check(spec: ScaleFreeSpec, estimator: Any) -> dict[str, object]:
    """Scale every demand input of the probe grid by a power of two; the forecast must follow.

    Bit for bit: doubling is exact in binary floating point, so the scaled inputs the trees see
    are the same numbers and the forecast is the same number times the factor. Also checked:
    an all-zero history forecasts exactly zero, and no forecast on the grid is negative.
    """
    grid = numpy.asarray(column_probe_matrix(spec.feature_columns), dtype=float)
    positions = [index for index, name in enumerate(spec.feature_columns) if demand_valued(name)]
    base = numpy.asarray(estimator.predict(grid), dtype=float)
    factors: list[dict[str, object]] = []
    for factor in EQUIVARIANCE_FACTORS:
        scaled = grid.copy()
        scaled[:, positions] = grid[:, positions] * factor
        moved = numpy.asarray(estimator.predict(scaled), dtype=float)
        factors.append(
            {
                "factor": factor,
                "rows": len(grid),
                "exact": bool(numpy.array_equal(moved, base * factor)),
            }
        )
    empty = grid.copy()
    empty[:, positions] = 0.0
    zero = numpy.asarray(estimator.predict(empty), dtype=float)
    return {
        "factors": factors,
        "empty_history_forecasts_zero": bool(numpy.all(zero == 0.0)),
        "never_negative_on_grid": bool(numpy.all(base >= 0.0)),
    }


# --- records -------------------------------------------------------------------------------------


def _generation(pipeline: str) -> dict[str, object]:
    return {
        "note": "Wall-clock and toolchain metadata, outside the content checksum.",
        "created_at": dt.datetime.now(dt.UTC).isoformat(),
        "created_by": pipeline,
        "environment": {
            "python": sys.version.split()[0],
            "platform": platform.system(),
            "scikit_learn": sklearn.__version__,
            "numpy": numpy.__version__,
            "scipy": scipy.__version__,
        },
    }


@dataclass(frozen=True, slots=True)
class ScaleFreeRun:
    """Everything one horizon's measurement produced, before anything is written."""

    spec: ScaleFreeSpec
    artifact: ScaleFreeArtifact
    evaluation: dict[str, object]


def run_spec(spec: ScaleFreeSpec, dataset: ProcessedDataset) -> ScaleFreeRun:
    """Measure every variant, choose by the rule, compare the chosen one with v1, and fit it."""
    variants: list[dict[str, object]] = []
    backtests: dict[str, EvaluationResult] = {}
    scores: list[tuple[str, float]] = []
    for label, config in spec.variants:
        result = backtest(spec, dataset, config)
        backtests[label] = result
        pooled_mae = result.learned_pooled.mae
        if pooled_mae is None:
            raise ScaleFreeError(f"{spec.model_version}: variant {label!r} forecast nothing")
        scores.append((label, pooled_mae))
        model = LearnedModel.fit(training_rows(dataset), spec.feature_columns, config)
        variants.append(
            {
                "label": label,
                "configuration": config.as_dict(),
                "backtest": _comparison(result),
                "held_out": variant_held_out(spec, dataset, model),
                "served": config == spec.served,
            }
        )
    chosen = selected_variant(scores)
    served_label = next(label for label, config in spec.variants if config == spec.served)
    if chosen != served_label:
        raise ScaleFreeError(
            f"{spec.model_version}: the selection rule picks {chosen!r}, but {served_label!r} is "
            "the served configuration"
        )

    served = backtests[served_label]
    again = backtest(spec, dataset, spec.served)
    if [p.learned for p in again.predictions] != [p.learned for p in served.predictions]:
        raise ScaleFreeError(f"{spec.model_version}: two backtests disagree on a prediction")
    previous = backtest(spec, dataset, EstimatorConfig())

    artifact = train_scale_free_artifact(spec, dataset)
    v1 = predecessor_model(spec, dataset)
    evaluation: dict[str, object] = {
        "schema_version": EVALUATION_SCHEMA_VERSION,
        "stage": STAGE,
        "protocol_version": PROTOCOL_VERSION,
        "protocol_sha256": protocol_digest(),
        "model": {
            "model_version": spec.model_version,
            "model_name": spec.model_name,
            "forecast_horizon_days": spec.horizon_days,
            "status": STATUS,
            "configuration": spec.served.as_dict(),
            "configuration_sha256": configuration_checksum(spec.served.as_dict()),
            "canonical_model_digest": canonical_model_digest(artifact),
        },
        "predecessor": {
            "model_version": spec.predecessor_version,
            "canonical_model_digest": spec.predecessor_digest,
            "verified": "refitted here; its canonical digest equals the approved one",
            "configuration": EstimatorConfig().as_dict(),
        },
        "dataset": {
            "name": spec.dataset_name,
            "dataset_sha256": dataset.sha256,
            "dataset_horizon_days": spec.dataset_horizon_days,
            "feature_columns": list(spec.feature_columns),
            "rows": len(dataset.rows),
        },
        "selection": {
            "rule": SELECTION_RULE,
            "selected": served_label,
            "variants": variants,
        },
        "backtest": {
            "protocol": spec.rolling_origin.as_dict(),
            "baseline_method": spec.baseline_method,
            "folds": len(served.folds),
            "comparison_rule": COMPARISON_RULE,
            "determinism": "the chosen variant's backtest ran twice and agreed on every forecast",
            **paired_backtest(served, previous),
        },
        "held_out": {
            "partitions": list(HELD_OUT_PARTITIONS),
            "note": (
                "Both models fitted once on the training partition -- v2 is the artifact, v1 the "
                "approved model refitted -- and scored on each held-out partition."
            ),
            **held_out_comparison(spec, dataset, artifact.model, v1),
        },
        "scale": {
            "equivariance": equivariance_check(spec, artifact.estimator),
            "small_history_probe": {
                "rule": PROBE_RULE,
                "dates": small_history_probe(spec, artifact.estimator, v1.estimator),
            },
        },
        "limitations": list(LIMITATIONS),
        "claims": dict(CLAIMS),
        "generation": _generation("ml/pipelines/build_scale_free_models.py"),
    }
    return ScaleFreeRun(spec=spec, artifact=artifact, evaluation=evaluation)


def _comparison(result: EvaluationResult) -> dict[str, object]:
    baseline = result.baseline_pooled
    learned = result.learned_pooled
    return {
        "folds": len(result.folds),
        "learned": learned.as_dict(),
        "baseline": baseline.as_dict(),
        "learned_minus_baseline_mae": _round(difference(learned.mae, baseline.mae)),
    }


def artifact_record(
    artifact: ScaleFreeArtifact, *, payload: bytes, evaluation_sha256: str
) -> dict[str, object]:
    """``artifact.json``, in the ``artifact_v1`` schema the serving loader already reads."""
    spec = artifact.spec
    configuration = spec.served.as_dict()
    return {
        "schema_version": ARTIFACT_SCHEMA_VERSION,
        "model": {
            "model_version": spec.model_version,
            "model_name": spec.model_name,
            "status": STATUS,
            "forecast_horizon_days": spec.horizon_days,
            "estimator_configuration": configuration,
            "estimator_configuration_sha256": configuration_checksum(configuration),
            "predictions": "room nights on the hotel's own scale; floored at zero, never capped",
            "replaces": spec.predecessor_version,
        },
        "artifact": {
            "format": ARTIFACT_FORMAT,
            "filename": "model.pkl",
            "sha256": sha256_hex(payload),
            "bytes": len(payload),
            "committed": False,
            "committed_note": (
                "The payload is generated, not committed: model weights are never committed and "
                "a pickle is arbitrary code on load. The production image regenerates it in a "
                "disposable build stage and refuses the build unless it matches this record."
            ),
            "canonical_model_digest": canonical_model_digest(artifact),
            "canonical_digest_note": (
                "sha256 over the feature columns, estimator configuration, training extent and the "
                "model's predictions on a fixed synthetic probe grid over this model's own "
                f"columns, each formatted to {PROBE_DIGITS} decimal places."
            ),
            "probe_rows": PROBE_ROWS,
            "probe_digits": PROBE_DIGITS,
            "probe_predictions": list(
                column_probe_predictions(artifact.estimator, spec.feature_columns)
            ),
        },
        "dataset": {
            "name": spec.dataset_name,
            "dataset_version": DATASET_VERSION,
            "feature_version": FEATURE_VERSION,
            "dataset_sha256": artifact.dataset_sha256,
            "dataset_horizon_days": spec.dataset_horizon_days,
            "feature_columns": list(spec.feature_columns),
        },
        "training": {
            "partition": TRAINING_PARTITION,
            "partition_rows": artifact.partition_rows,
            "training_row_count": artifact.fitted_rows,
            "held_out_for_missing_features": artifact.held_out_for_missing_features,
            "training_start_date": artifact.training_start.isoformat(),
            "training_end_date": artifact.training_end.isoformat(),
            "training_hotels": list(artifact.training_hotels),
            "held_out_partitions": list(HELD_OUT_PARTITIONS),
            "row_order": list(TRAINING_ROW_ORDER),
        },
        "protocol": {
            "stage": STAGE,
            "protocol_version": PROTOCOL_VERSION,
            "protocol_sha256": protocol_digest(),
            "evaluation_record_sha256": evaluation_sha256,
        },
        "claims": dict(CLAIMS),
        "generation": {
            **_generation("ml/pipelines/build_scale_free_models.py"),
            "pickle_protocol": PICKLE_PROTOCOL,
        },
    }


__all__ = [
    "CLAIMS",
    "FOURTEEN_DAY",
    "PROTOCOL_SHA256",
    "PROTOCOL_VERSION",
    "SEVEN_DAY",
    "SPECS",
    "STAGE",
    "TWENTY_EIGHT_DAY",
    "ScaleFreeArtifact",
    "ScaleFreeError",
    "ScaleFreeRun",
    "ScaleFreeSpec",
    "artifact_record",
    "assert_protocol_pinned",
    "backtest",
    "canonical_model_digest",
    "equivariance_check",
    "load_spec_dataset",
    "model_payload",
    "predecessor_model",
    "protocol_digest",
    "run_spec",
    "selected_variant",
    "small_history_probe",
    "spec_for_horizon",
    "train_scale_free_artifact",
]
