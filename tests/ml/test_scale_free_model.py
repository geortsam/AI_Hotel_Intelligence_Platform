"""Stage SF: the level-scaled estimator, on synthetic rows small enough to reason about.

The arithmetic is checked with a stub inner estimator that records what it was given and returns
fixed values, so each step -- the level, the division, the relative target, the weights, the
anchor, the floor -- is tested on numbers worked out by hand. The scale properties are then
checked on a real fitted model: multiplying every demand input by a power of two multiplies the
forecast by exactly that, and an empty history forecasts exactly zero.
"""

from __future__ import annotations

import math
from typing import Any

import numpy
import pytest

from ml.models import (
    LEVEL_DEFINITION,
    ON_BOOKS_FEATURE,
    WEIGHT_LEVEL_SQUARED,
    WEIGHT_NONE,
    EstimatorConfig,
    LevelScaledConfig,
    LevelScaledRegressor,
    ModelContractError,
    demand_valued,
)

SEVEN_DAY_COLUMNS = (
    "day_of_week",
    "day_of_month",
    "month",
    "week_of_year",
    "day_of_year",
    "is_weekend",
    "demand_lag_7",
    "demand_lag_14",
    "demand_lag_28",
)


class Recorder:
    """An inner estimator that records its inputs and answers with fixed values."""

    def __init__(self, answers: list[float] | None = None) -> None:
        self.answers = answers
        self.fitted: dict[str, Any] = {}
        self.scored: Any = None

    def fit(self, rows: Any, targets: Any, sample_weight: Any = None) -> Recorder:
        self.fitted = {"rows": rows, "targets": targets, "weights": sample_weight}
        return self

    def predict(self, rows: Any) -> Any:
        self.scored = rows
        assert self.answers is not None
        return numpy.asarray(self.answers, dtype=float)


def regressor(
    inner: Recorder, *, anchor: int | None = 1, weighting: str = WEIGHT_LEVEL_SQUARED
) -> LevelScaledRegressor:
    # Column 0 is a calendar field; columns 1 and 2 are demand-valued.
    return LevelScaledRegressor(
        inner, demand_positions=(1, 2), anchor_position=anchor, weighting=weighting
    )


# --- which inputs scale ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "name",
    ["day_of_week", "day_of_month", "month", "week_of_year", "day_of_year", "is_weekend"],
)
def test_a_calendar_field_does_not_scale(name: str) -> None:
    assert demand_valued(name) is False


@pytest.mark.parametrize(
    "name",
    [
        "demand_lag_1",
        "demand_lag_7",
        "demand_lag_28",
        "demand_rolling_mean_7",
        "demand_rolling_mean_28",
        ON_BOOKS_FEATURE,
    ],
)
def test_a_count_of_room_nights_scales(name: str) -> None:
    assert demand_valued(name) is True


def test_a_column_that_is_never_an_input_has_no_scale() -> None:
    with pytest.raises(ModelContractError):
        demand_valued("rooms_existing_at_cutoff")


def test_an_unknown_column_is_classified_rather_than_assumed() -> None:
    with pytest.raises(ModelContractError):
        demand_valued("average_daily_rate")


# --- the arithmetic, on a stub -------------------------------------------------------------------


def test_fitting_divides_each_demand_input_by_its_rows_level_and_leaves_the_calendar() -> None:
    inner = Recorder()
    regressor(inner).fit([[3.0, 10.0, 30.0], [5.0, 2.0, 2.0]], [24.0, 1.0])

    # Levels: (10 + 30) / 2 = 20 and (2 + 2) / 2 = 2.
    assert inner.fitted["rows"].tolist() == [[3.0, 0.5, 1.5], [5.0, 1.0, 1.0]]


def test_fitting_learns_the_target_relative_to_the_anchor_in_level_units() -> None:
    inner = Recorder()
    regressor(inner).fit([[3.0, 10.0, 30.0], [5.0, 2.0, 2.0]], [24.0, 1.0])

    # (24 - 10) / 20 and (1 - 2) / 2.
    assert inner.fitted["targets"].tolist() == [0.7, -0.5]


def test_without_an_anchor_the_target_is_a_ratio_of_the_level() -> None:
    inner = Recorder()
    regressor(inner, anchor=None).fit([[3.0, 10.0, 30.0]], [24.0])

    assert inner.fitted["targets"].tolist() == [1.2]


def test_level_squared_weights_make_the_objective_room_night_squared_error() -> None:
    inner = Recorder()
    regressor(inner).fit([[3.0, 10.0, 30.0], [5.0, 2.0, 2.0]], [24.0, 1.0])

    assert inner.fitted["weights"].tolist() == [400.0, 4.0]


def test_unweighted_fitting_passes_no_weights() -> None:
    inner = Recorder()
    regressor(inner, weighting=WEIGHT_NONE).fit([[3.0, 10.0, 30.0]], [24.0])

    assert inner.fitted["weights"] is None


def test_a_forecast_is_the_anchor_plus_the_level_times_the_learned_value() -> None:
    inner = Recorder(answers=[0.25, -0.5])
    forecasts = regressor(inner).predict([[3.0, 10.0, 30.0], [5.0, 2.0, 2.0]])

    # 10 + 20 * 0.25 and 2 + 2 * -0.5.
    assert forecasts.tolist() == [15.0, 1.0]
    assert inner.scored.tolist() == [[3.0, 0.5, 1.5], [5.0, 1.0, 1.0]]


def test_a_forecast_below_zero_is_floored_at_zero() -> None:
    inner = Recorder(answers=[-3.0])
    assert regressor(inner).predict([[3.0, 10.0, 30.0]]).tolist() == [0.0]


def test_an_empty_history_forecasts_zero_without_a_division_by_zero() -> None:
    inner = Recorder(answers=[0.75])
    with numpy.errstate(all="raise"):
        forecasts = regressor(inner).predict([[3.0, 0.0, 0.0]])

    assert forecasts.tolist() == [0.0]
    assert inner.scored.tolist() == [[3.0, 0.0, 0.0]]


# --- the refusals ---------------------------------------------------------------------------------


def test_a_negative_count_is_refused() -> None:
    with pytest.raises(ModelContractError):
        regressor(Recorder(answers=[0.0])).predict([[3.0, -1.0, 2.0]])


def test_a_training_row_with_no_scale_is_refused() -> None:
    with pytest.raises(ModelContractError):
        regressor(Recorder()).fit([[3.0, 10.0, 30.0], [5.0, 0.0, 0.0]], [24.0, 0.0])


def test_a_one_dimensional_input_is_refused() -> None:
    with pytest.raises(ModelContractError):
        regressor(Recorder(answers=[0.0])).predict([3.0, 10.0, 30.0])


def test_a_regressor_needs_a_demand_input() -> None:
    with pytest.raises(ModelContractError):
        LevelScaledRegressor(
            Recorder(), demand_positions=(), anchor_position=None, weighting=WEIGHT_NONE
        )


def test_the_anchor_must_be_a_demand_input() -> None:
    with pytest.raises(ModelContractError):
        LevelScaledRegressor(
            Recorder(), demand_positions=(1, 2), anchor_position=0, weighting=WEIGHT_NONE
        )


def test_an_unknown_weighting_is_refused() -> None:
    with pytest.raises(ModelContractError):
        LevelScaledRegressor(
            Recorder(), demand_positions=(1, 2), anchor_position=1, weighting="cubic"
        )
    with pytest.raises(ModelContractError):
        LevelScaledConfig(anchor=None, weighting="cubic")


def test_a_calendar_field_cannot_be_the_anchor() -> None:
    with pytest.raises(ModelContractError):
        LevelScaledConfig(anchor="month")


# --- the configuration ----------------------------------------------------------------------------


def test_the_configuration_finds_the_demand_inputs_and_the_anchor_by_name() -> None:
    built = LevelScaledConfig(anchor="demand_lag_7").build_for(SEVEN_DAY_COLUMNS)

    assert built.demand_positions == (6, 7, 8)
    assert built.anchor_position == 6
    assert built.weighting == WEIGHT_LEVEL_SQUARED
    assert built.estimator.get_params() == EstimatorConfig().build().get_params()


def test_an_anchor_that_is_not_a_model_input_is_refused() -> None:
    with pytest.raises(ModelContractError):
        LevelScaledConfig(anchor=ON_BOOKS_FEATURE).build_for(SEVEN_DAY_COLUMNS)


def test_the_configuration_describes_itself_completely() -> None:
    described = LevelScaledConfig(anchor="demand_lag_7").as_dict()

    assert described == {
        "estimator": "ml.models.LevelScaledRegressor",
        "level": LEVEL_DEFINITION,
        "anchor": "demand_lag_7",
        "weighting": WEIGHT_LEVEL_SQUARED,
        "floor_room_nights": 0.0,
        "inner_estimator": EstimatorConfig().as_dict(),
    }
    assert LevelScaledConfig(anchor=None).random_state == EstimatorConfig().random_state


def test_the_v1_configuration_builds_the_same_estimator_whatever_the_columns() -> None:
    config = EstimatorConfig()
    assert config.build_for(SEVEN_DAY_COLUMNS).get_params() == config.build().get_params()


# --- the scale properties, on a fitted model ------------------------------------------------------


def synthetic(rows: int = 400, seed: int = 7) -> tuple[list[list[float]], list[float]]:
    """Weekly-patterned demand at many scales, so the trees have something to learn."""
    draw = numpy.random.default_rng(seed)
    matrix: list[list[float]] = []
    targets: list[float] = []
    for index in range(rows):
        weekday = index % 7
        size = float(draw.choice([3.0, 12.0, 50.0, 220.0]))
        shape = 1.0 + 0.3 * math.sin(weekday)
        lags = [size * shape * float(draw.uniform(0.8, 1.2)) for _ in range(3)]
        calendar = [float(weekday), 1.0 + index % 28, 1.0 + index % 12, 1.0 + index % 52]
        calendar += [1.0 + index % 365, 1.0 if weekday >= 5 else 0.0]
        matrix.append(calendar + lags)
        targets.append(size * shape * float(draw.uniform(0.9, 1.1)))
    return matrix, targets


@pytest.fixture(scope="module")
def fitted() -> LevelScaledRegressor:
    matrix, targets = synthetic()
    return (
        LevelScaledConfig(anchor="demand_lag_7").build_for(SEVEN_DAY_COLUMNS).fit(matrix, targets)
    )


@pytest.mark.parametrize("factor", [2.0**-5, 0.5, 2.0, 2.0**7])
def test_scaling_every_demand_input_by_a_power_of_two_scales_the_forecast_exactly(
    fitted: LevelScaledRegressor, factor: float
) -> None:
    rows = numpy.asarray(synthetic(rows=60, seed=11)[0])
    scaled = rows.copy()
    scaled[:, 6:] *= factor

    assert numpy.array_equal(fitted.predict(scaled), fitted.predict(rows) * factor)


def test_scaling_by_any_factor_scales_the_forecast_to_within_rounding(
    fitted: LevelScaledRegressor,
) -> None:
    rows = numpy.asarray(synthetic(rows=60, seed=11)[0])
    scaled = rows.copy()
    scaled[:, 6:] *= 0.37

    assert numpy.allclose(fitted.predict(scaled), fitted.predict(rows) * 0.37, rtol=1e-9)


def test_a_fitted_model_forecasts_zero_for_an_empty_history_and_never_below(
    fitted: LevelScaledRegressor,
) -> None:
    rows = numpy.asarray(synthetic(rows=60, seed=11)[0])
    empty = rows.copy()
    empty[:, 6:] = 0.0

    assert fitted.predict(empty).tolist() == [0.0] * len(rows)
    assert (fitted.predict(rows) >= 0.0).all()


def test_a_small_hotel_is_forecast_on_its_own_scale(fitted: LevelScaledRegressor) -> None:
    """The v1 failure, inverted: a flat history of two room nights is forecast about two."""
    calendar = [2.0, 15.0, 6.0, 24.0, 166.0, 0.0]
    small = fitted.predict([[*calendar, 2.0, 2.0, 2.0]])[0]
    large = fitted.predict([[*calendar, 200.0, 200.0, 200.0]])[0]

    assert 1.0 < small < 4.0
    assert large == pytest.approx(small * 100.0, rel=1e-12)
