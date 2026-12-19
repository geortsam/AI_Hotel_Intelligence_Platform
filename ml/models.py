"""The two forecasters Stage 6.3 measures, and the rule that decides what either may look at.

Two methods, evaluated on exactly the same observations:

* **`seasonal_naive_7`** -- demand on the target date is forecast as the demand seven days
  earlier. Deterministic, explainable in one sentence, and it is the thing a learned model has
  to beat to have earned its dependency.
* **`hist_gradient_boosting`** -- ``HistGradientBoostingRegressor``, the smallest conventional
  learned regressor that handles a small tabular panel without a preprocessing pipeline.

## The horizon decides the features, not taste

The Stage 6.2 dataset was built at ``horizon_days = 1``: every feature in it is guaranteed
knowable one day before its target date, and some of them are knowable *only* one day before.
Stage 6.3 forecasts at **seven** days. That is not a free change of a number -- at a seven-day
horizon, ``demand_lag_1`` reads a day the forecaster has not lived through yet.

So admissibility is computed from the horizon (:func:`feature_lead_days`,
:func:`select_model_features`) rather than listed by hand, and a feature whose name this module
does not recognise is **refused** instead of assumed safe. The exclusions at seven days are
``demand_lag_1``, all three rolling means (their windows end the day before the target) and
``on_books_room_nights_at_cutoff`` (reconstructed at the same one-day cutoff).

## Capacity, which is absent rather than zero

``rooms_existing_at_cutoff`` is ``None`` on every row of the offline dataset: the published
source carries no room inventory. Stage 6.3 takes the explicit decision to **exclude it from
the model feature matrix while leaving the Stage 6.1 contract untouched** -- option (A). The
alternative, feeding it to the estimator as a missing value, would mean training on a column
that is *entirely* missing offline and *entirely* present in production, which is not a missing
value at all but a different feature wearing the same name.

## Scale, which the first models never saw (Stage SF)

Every input of the v1 models that is not a calendar field is a count of room nights, and so is
the target. The trees learned those counts on two hotels selling hundreds of room nights a
night, and a tree only knows the values it was split on: any history smaller than the smallest
the training data held falls into the same bin, so a hotel selling one room night a night and one
selling forty were given the same forecast (``docs/ml-model-card.md`` §14).

:class:`LevelScaledRegressor` is the v2 answer, and it changes the arithmetic, not the inputs.
Each row's *level* is the mean of its own demand-valued inputs (:func:`demand_valued`); the
trees see every demand input divided by that level, and they learn the target in level units
relative to one *anchor* input. The forecast is ``anchor + level * g``, floored at zero. Multiply
every demand input by ``c > 0`` and the forecast is multiplied by ``c``: the model is
scale-equivariant by construction, so a hotel's forecast is on that hotel's own scale.
:class:`LevelScaledConfig` describes one such model as data, the way :class:`EstimatorConfig`
describes the estimator inside it.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

import numpy
from sklearn.ensemble import HistGradientBoostingRegressor

from ml.loading import ProcessedRow

MODEL_NAME = "demand_baseline"
MODEL_VERSION = "demand_baseline_v1"

BASELINE_METHOD = "seasonal_naive_7"
LEARNED_METHOD = "hist_gradient_boosting"

#: The seasonal reference: same weekday, one week earlier. Seven because hotel demand is
#: weekly-periodic -- Stage 6.1's V1 baseline reaches for the same period, from the same
#: reasoning, and using a different one here would make the two incomparable.
SEASONAL_NAIVE_LAG_DAYS = 7

#: Features derived from the target date alone. Knowable at any horizon, including infinite.
CALENDAR_FEATURES: tuple[str, ...] = (
    "day_of_week",
    "day_of_month",
    "month",
    "week_of_year",
    "day_of_year",
    "is_weekend",
)

#: Present in the Stage 6.1 contract, absent from every offline row. Excluded by name and for a
#: stated reason, not by happening to be missing.
OFFLINE_UNAVAILABLE_FEATURES: Mapping[str, str] = {
    "rooms_existing_at_cutoff": (
        "the published source carries no room inventory, so the column is None on every "
        "offline row; excluded from the model matrix rather than fabricated or imputed"
    ),
}

_LAG = re.compile(r"^demand_lag_(\d+)$")
_ROLLING = re.compile(r"^demand_rolling_mean_(\d+)$")

#: Features reconstructed at the dataset's own cutoff, one day before the target date.
_CUTOFF_FEATURES: frozenset[str] = frozenset(
    {"on_books_room_nights_at_cutoff", "rooms_existing_at_cutoff"}
)

#: The room nights already booked for the target date at the cutoff: a count, like a lag.
ON_BOOKS_FEATURE = "on_books_room_nights_at_cutoff"


class ModelContractError(Exception):
    """A configuration that would let a forecaster see something it cannot have seen."""


def feature_lead_days(name: str, *, dataset_horizon_days: int = 1) -> int | None:
    """How many days before its target date a feature's value is knowable.

    ``None`` means unbounded -- a calendar feature is derivable from the date itself, so no
    horizon can make it unavailable.

    ``dataset_horizon_days`` is the horizon the DATASET was built at (Stage 7.14). Rolling means
    and the cutoff features are reconstructed at that dataset's own cutoff, ``target_date -
    dataset_horizon_days``, so that is how far ahead they are knowable. A lag is relative to the
    target date and does not depend on it. The default, one, is the Stage 6.2 dataset, and with
    it this function answers exactly what it always has.

    An unrecognised name raises. That is the whole value of this function: a feature added
    later without a lead time recorded here must stop the evaluation rather than be quietly
    admitted at every horizon.
    """
    if dataset_horizon_days < 1:
        raise ModelContractError(
            f"dataset_horizon_days must be at least 1, got {dataset_horizon_days}"
        )
    if name in CALENDAR_FEATURES:
        return None
    lag = _LAG.match(name)
    if lag:
        return int(lag.group(1))
    if _ROLLING.match(name):
        # The window ends at cutoff_date, which is dataset_horizon_days before the target date.
        return dataset_horizon_days
    if name in _CUTOFF_FEATURES:
        return dataset_horizon_days
    raise ModelContractError(
        f"no lead time is recorded for feature {name!r}; add one rather than assuming it is "
        "safe at every horizon"
    )


@dataclass(frozen=True, slots=True)
class FeatureSelection:
    """What the model may use at this horizon, and what it may not, with reasons."""

    horizon_days: int
    selected: tuple[str, ...]
    excluded: tuple[tuple[str, str], ...]

    def as_dict(self) -> dict[str, object]:
        return {
            "horizon_days": self.horizon_days,
            "selected": list(self.selected),
            "excluded": [{"feature": name, "reason": reason} for name, reason in self.excluded],
        }


def select_model_features(
    available: Sequence[str], *, horizon_days: int, dataset_horizon_days: int = 1
) -> FeatureSelection:
    """The admissible feature subset for a forecast made *horizon_days* ahead.

    Order follows the dataset's own column order, which Stage 6.1 fixed, so the design matrix
    columns mean the same thing on every run. ``dataset_horizon_days`` is passed straight to
    :func:`feature_lead_days`; its default reproduces Stage 6.3 exactly.
    """
    if horizon_days < 1:
        raise ModelContractError(f"horizon_days must be at least 1, got {horizon_days}")

    selected: list[str] = []
    excluded: list[tuple[str, str]] = []
    for name in available:
        unavailable = OFFLINE_UNAVAILABLE_FEATURES.get(name)
        if unavailable is not None:
            excluded.append((name, unavailable))
            continue
        lead = feature_lead_days(name, dataset_horizon_days=dataset_horizon_days)
        if lead is None or lead >= horizon_days:
            selected.append(name)
        else:
            excluded.append(
                (
                    name,
                    f"knowable only {lead} day(s) before the target date, which is inside a "
                    f"{horizon_days}-day forecast horizon",
                )
            )
    if not selected:
        raise ModelContractError(
            f"no feature in {list(available)} is knowable {horizon_days} day(s) ahead"
        )
    return FeatureSelection(horizon_days, tuple(selected), tuple(excluded))


def demand_valued(name: str) -> bool:
    """Whether a model input is a count of room nights, and so grows with the hotel.

    The lags, the rolling means and the room nights on the books are; the six calendar fields are
    not. A feature that can never be a model input is refused rather than classified, and so is a
    name this module does not know -- for the reason :func:`feature_lead_days` refuses one: a
    feature added later must be classified on purpose, not by falling through.
    """
    if name in CALENDAR_FEATURES:
        return False
    if name in OFFLINE_UNAVAILABLE_FEATURES:
        raise ModelContractError(f"{name!r} is never a model input, so it has no scale")
    if _LAG.match(name) or _ROLLING.match(name) or name == ON_BOOKS_FEATURE:
        return True
    raise ModelContractError(
        f"{name!r} is not classified as calendar or demand-valued; classify it rather than "
        "assuming it does not scale with the hotel"
    )


# --- seasonal-naive baseline -------------------------------------------------------------------


def seasonal_naive_prediction(
    row: ProcessedRow, *, lag_days: int = SEASONAL_NAIVE_LAG_DAYS, horizon_days: int
) -> float | None:
    """Realised demand *lag_days* before the target date, or ``None`` when it does not exist.

    The value is read from the dataset's own ``demand_lag_{k}`` column rather than looked up in
    a second index built here. That is deliberate: a separate lookup would be a second
    definition of "demand seven days ago", and two definitions of one quantity drift. A test
    checks this column against an independently reconstructed history.

    ``None`` is returned, not zero and not the series mean: a week with no recorded predecessor
    is a prediction the baseline cannot make, and saying so is the whole point of the rule.
    """
    if lag_days < horizon_days:
        raise ModelContractError(
            f"a {lag_days}-day seasonal reference is not knowable {horizon_days} day(s) ahead"
        )
    return row.features.get(f"demand_lag_{lag_days}")


def seasonal_naive_predictions(
    rows: Sequence[ProcessedRow],
    *,
    lag_days: int = SEASONAL_NAIVE_LAG_DAYS,
    horizon_days: int,
) -> tuple[float | None, ...]:
    return tuple(
        seasonal_naive_prediction(row, lag_days=lag_days, horizon_days=horizon_days) for row in rows
    )


# --- learned model -------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class EstimatorConfig:
    """Every hyper-parameter that is not a scikit-learn default, written down once.

    ``loss`` and ``early_stopping`` are fixed rather than configurable, and the second one
    matters: ``early_stopping="auto"`` -- which is what this estimator does by default once the
    training set passes 10,000 rows -- carves out an internal validation split *at random*.
    A random split of a time series is exactly the thing this stage exists not to do, and it
    would also make the fit non-reproducible from the seed alone. It is switched off, always,
    and the number of boosting iterations is fixed instead.
    """

    max_iter: int = 200
    learning_rate: float = 0.05
    max_leaf_nodes: int = 31
    min_samples_leaf: int = 20
    l2_regularization: float = 0.0
    max_bins: int = 255
    random_state: int = 0

    #: Fixed, not tunable. See the class docstring.
    loss: str = field(default="squared_error", init=False)
    early_stopping: bool = field(default=False, init=False)

    def build(self) -> HistGradientBoostingRegressor:
        return HistGradientBoostingRegressor(
            loss=self.loss,
            max_iter=self.max_iter,
            learning_rate=self.learning_rate,
            max_leaf_nodes=self.max_leaf_nodes,
            min_samples_leaf=self.min_samples_leaf,
            l2_regularization=self.l2_regularization,
            max_bins=self.max_bins,
            early_stopping=self.early_stopping,
            random_state=self.random_state,
        )

    def build_for(self, feature_names: Sequence[str]) -> HistGradientBoostingRegressor:
        """The estimator for these columns. The v1 estimator reads raw counts and ignores them."""
        return self.build()

    def as_dict(self) -> dict[str, object]:
        return {
            "estimator": "sklearn.ensemble.HistGradientBoostingRegressor",
            "loss": self.loss,
            "max_iter": self.max_iter,
            "learning_rate": self.learning_rate,
            "max_leaf_nodes": self.max_leaf_nodes,
            "min_samples_leaf": self.min_samples_leaf,
            "l2_regularization": self.l2_regularization,
            "max_bins": self.max_bins,
            "early_stopping": self.early_stopping,
            "random_state": self.random_state,
        }


# --- the scale-equivariant model (Stage SF) ------------------------------------------------------

#: How a row's level is computed. Written once, recorded in every v2 configuration.
LEVEL_DEFINITION = "arithmetic mean of the row's demand-valued inputs"

#: ``level_squared`` weights each training row by its level squared, which makes the fit minimise
#: squared error in room nights -- ``sum(level**2 * ((y - anchor) / level - g)**2)`` is
#: ``sum((y - forecast)**2)`` -- the objective the v1 models minimise. ``none`` weights every row
#: equally in level units. Only the first is served; the second is one of the variants Stage SF
#: measured and recorded.
WEIGHT_LEVEL_SQUARED = "level_squared"
WEIGHT_NONE = "none"
WEIGHTINGS: tuple[str, ...] = (WEIGHT_LEVEL_SQUARED, WEIGHT_NONE)


class LevelScaledRegressor:
    """A forecaster that answers on the scale of the hotel it is asked about.

    A row's *level* is the mean of its demand-valued inputs. The wrapped estimator sees each of
    those inputs divided by the level -- the calendar fields unchanged -- and is fitted to
    ``(target - anchor) / level``, so what it learns is dimensionless: how far above or below the
    anchor the target sits, in units of the hotel's own level. The forecast is
    ``max(0, anchor + level * g)``.

    Three consequences, each asserted by a test:

    * **Scale-equivariance.** Multiplying every demand input by ``c > 0`` multiplies the forecast
      by ``c``, because the scaled inputs -- and so ``g`` -- do not change. For a power of two this
      holds bit for bit, since doubling is exact in binary floating point; for any other factor,
      up to the last bit of a division, which can in rare cases move a value across a split.
    * **An empty history forecasts zero.** Demand inputs are counts, so a level of zero means every
      one of them is zero, the anchor included, and ``0 + 0 * g`` is zero. No special case is
      written for it; the division uses 1 in place of a zero level only so that no NaN reaches the
      estimator.
    * **Never negative.** ``anchor + level * g`` can dip below zero on an input pattern the
      training data never held, and a negative count of room nights is not a forecast. The floor
      is part of the model -- inside ``predict``, so inside every probe prediction and so inside
      the canonical digest -- not a correction the server applies. ``max(0, c * x)`` is
      ``c * max(0, x)`` for ``c > 0``, so the floor keeps the equivariance.

    Fitting refuses a training row whose level is zero: it carries no scale to learn from, and no
    row of the public datasets has one.
    """

    def __init__(
        self,
        estimator: Any,
        *,
        demand_positions: Sequence[int],
        anchor_position: int | None,
        weighting: str,
    ) -> None:
        if not demand_positions:
            raise ModelContractError("a level-scaled model needs at least one demand-valued input")
        if anchor_position is not None and anchor_position not in demand_positions:
            raise ModelContractError("the anchor must be one of the demand-valued inputs")
        if weighting not in WEIGHTINGS:
            raise ModelContractError(
                f"unknown weighting {weighting!r}; expected one of {list(WEIGHTINGS)}"
            )
        self.estimator = estimator
        self.demand_positions = tuple(demand_positions)
        self.anchor_position = anchor_position
        self.weighting = weighting

    def _components(self, rows: Any) -> tuple[Any, Any, Any]:
        """The scaled matrix, each row's level, and each row's anchor value."""
        matrix = numpy.asarray(rows, dtype=float)
        if matrix.ndim != 2:
            raise ModelContractError("a level-scaled model scores a two-dimensional feature matrix")
        positions = list(self.demand_positions)
        demand = matrix[:, positions]
        if numpy.any(demand < 0.0):
            raise ModelContractError("demand-valued inputs are counts and cannot be negative")
        level = demand.mean(axis=1)
        divisor = numpy.where(level > 0.0, level, 1.0)
        scaled = matrix.copy()
        scaled[:, positions] = demand / divisor[:, None]
        if self.anchor_position is None:
            anchor = numpy.zeros(len(matrix))
        else:
            anchor = matrix[:, self.anchor_position]
        return scaled, level, anchor

    def fit(self, rows: Any, targets: Any) -> LevelScaledRegressor:
        scaled, level, anchor = self._components(rows)
        if numpy.any(level <= 0.0):
            raise ModelContractError(
                "a training row whose every demand input is zero carries no scale to learn from"
            )
        relative = (numpy.asarray(targets, dtype=float) - anchor) / level
        weights = level**2 if self.weighting == WEIGHT_LEVEL_SQUARED else None
        self.estimator.fit(scaled, relative, sample_weight=weights)
        return self

    def predict(self, rows: Any) -> Any:
        scaled, level, anchor = self._components(rows)
        return numpy.maximum(anchor + level * self.estimator.predict(scaled), 0.0)


@dataclass(frozen=True, slots=True)
class LevelScaledConfig:
    """One level-scaled model written down as data: its anchor, its weighting, its estimator.

    The estimator's hyper-parameters are :class:`EstimatorConfig`'s, unchanged. Stage SF changed
    what the trees are fitted to, not how they are grown.
    """

    anchor: str | None
    weighting: str = WEIGHT_LEVEL_SQUARED
    estimator: EstimatorConfig = field(default_factory=EstimatorConfig)

    def __post_init__(self) -> None:
        if self.weighting not in WEIGHTINGS:
            raise ModelContractError(
                f"unknown weighting {self.weighting!r}; expected one of {list(WEIGHTINGS)}"
            )
        if self.anchor is not None and not demand_valued(self.anchor):
            raise ModelContractError(f"the anchor {self.anchor!r} is not a count of room nights")

    @property
    def random_state(self) -> int:
        """The inner estimator's seed: the only source of randomness the model has."""
        return self.estimator.random_state

    def build_for(self, feature_names: Sequence[str]) -> LevelScaledRegressor:
        names = list(feature_names)
        positions = tuple(index for index, name in enumerate(names) if demand_valued(name))
        anchor: int | None = None
        if self.anchor is not None:
            if self.anchor not in names:
                raise ModelContractError(f"the anchor {self.anchor!r} is not one of {names}")
            anchor = names.index(self.anchor)
        return LevelScaledRegressor(
            self.estimator.build(),
            demand_positions=positions,
            anchor_position=anchor,
            weighting=self.weighting,
        )

    def as_dict(self) -> dict[str, object]:
        return {
            "estimator": "ml.models.LevelScaledRegressor",
            "level": LEVEL_DEFINITION,
            "anchor": self.anchor,
            "weighting": self.weighting,
            "floor_room_nights": 0.0,
            "inner_estimator": self.estimator.as_dict(),
        }


#: Either kind of model configuration. Both build an estimator for a column list and describe
#: themselves as a dictionary, which is all :class:`LearnedModel` and the records need.
ModelConfig = EstimatorConfig | LevelScaledConfig


@dataclass(frozen=True, slots=True)
class DesignMatrix:
    """Rows the estimator can actually use, and the ones it cannot, kept apart.

    A row missing any selected feature is **not** imputed and **not** zero-filled. It is held
    out and counted, so "the model scored 1,344 of 1,400 days" stays a fact rather than a
    footnote.
    """

    features: tuple[tuple[float, ...], ...]
    targets: tuple[float, ...]
    used: tuple[int, ...]
    skipped: tuple[int, ...]


def design_matrix(rows: Sequence[ProcessedRow], feature_names: Sequence[str]) -> DesignMatrix:
    used: list[int] = []
    skipped: list[int] = []
    features: list[tuple[float, ...]] = []
    targets: list[float] = []
    for index, row in enumerate(rows):
        values = [row.features.get(name) for name in feature_names]
        if any(value is None for value in values):
            skipped.append(index)
            continue
        used.append(index)
        features.append(tuple(float(value) for value in values if value is not None))
        targets.append(float(row.target_room_nights))
    return DesignMatrix(tuple(features), tuple(targets), tuple(used), tuple(skipped))


@dataclass(frozen=True, slots=True)
class LearnedModel:
    """A fitted estimator, together with the exact columns it was fitted on."""

    feature_names: tuple[str, ...]
    config: ModelConfig
    training_rows: int
    estimator: Any

    @classmethod
    def fit(
        cls,
        rows: Sequence[ProcessedRow],
        feature_names: Sequence[str],
        config: ModelConfig,
    ) -> LearnedModel:
        matrix = design_matrix(rows, feature_names)
        if not matrix.features:
            raise ModelContractError(
                f"no training row has all {len(feature_names)} selected feature(s) present"
            )
        estimator = config.build_for(feature_names)
        estimator.fit([list(values) for values in matrix.features], list(matrix.targets))
        return cls(tuple(feature_names), config, len(matrix.features), estimator)

    def predict(self, rows: Sequence[ProcessedRow]) -> tuple[float | None, ...]:
        """One forecast per row, ``None`` where a selected feature is absent.

        The estimator is called once for the whole batch rather than row by row, because a
        per-row call would be both slower and -- with a tree ensemble -- a different floating
        point summation order.
        """
        matrix = design_matrix(rows, self.feature_names)
        out: list[float | None] = [None] * len(rows)
        if not matrix.features:
            return tuple(out)
        raw = self.estimator.predict([list(values) for values in matrix.features])
        for position, index in enumerate(matrix.used):
            out[index] = float(raw[position])
        return tuple(out)
