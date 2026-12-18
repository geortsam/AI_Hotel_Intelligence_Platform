"""The serving contract for the demand models: what may be served, and from what.

Three models are served, one per horizon (R2.4). Since Stage SF they are the scale-free models
``demand_baseline_v2`` at 7 days and ``demand_h14_v2`` and ``demand_h28_v2`` at 14 and 28 days,
which replaced ``demand_baseline_v1``, ``demand_h14_v1`` and ``demand_h28_v1``: the same inputs,
the same datasets, the same trees, but each forecast is made on the scale of the hotel it is
about, so a ten-room hotel is no longer given the forecast of a three-hundred-room one
(``docs/ml-scale-free-models.md``). They are listed in :data:`APPROVED_MODELS`; the sections below
describe the 7-day model, and the horizon models follow the same rules with the inputs their own
artifacts declare (rolling means and the room nights on the books at the cutoff -- see
:func:`build_feature_values`).

**Offline training and online inference are different activities and this module belongs to
the second one.** Training happens in ``ml/``, once, on a committed dataset, and produces a
versioned artifact. Inference happens here, per request, against that artifact and nothing
else. Nothing in this module fits, tunes, selects or updates a model; there is no estimator in
it at all.

This module is **pure** on the same terms as :mod:`app.ml.dataset` and
:mod:`app.ml.timeseries`: no SQLAlchemy, no session, no request, no FastAPI, no scikit-learn,
and no import of the offline ``ml`` package. It holds two things:

* :data:`APPROVED_MODELS` -- the models this server is allowed to serve, one per horizon, each
  pinned by identity rather than by whatever happens to be on disk;
* the feature assembly, which is the Stage 6.1 contract applied at a single target date.

## Which features exist at this horizon, and why only these

The artifact forecasts at **seven days**. Stage 6.3 computed admissibility from that horizon
rather than choosing it: a feature may be used only if its value is knowable at the prediction
cutoff, which is midnight UTC ending ``target_date - 7``. Of the fifteen columns in the Stage
6.1 contract, nine survive:

    day_of_week, day_of_month, month, week_of_year, day_of_year, is_weekend
        Derived from the target date alone. Knowable at any horizon, including infinite.

    demand_lag_7, demand_lag_14, demand_lag_28
        Realised demand 7, 14 and 28 days before the target date. The shortest of them lands
        exactly on the cutoff date, which is the last day whose demand is known.

The six that are excluded, and the reason each is excluded, are worth stating because their
absence is a decision rather than an oversight:

    demand_lag_1                        knowable one day ahead; inside a seven-day horizon
    demand_rolling_mean_{7,14,28}       their windows end the day before the target date
    on_books_room_nights_at_cutoff      reconstructed at the same one-day cutoff
    rooms_existing_at_cutoff            absent from every row of the training dataset, so it
                                        was never a column of this model

**No feature is fabricated to fill a gap.** A lag whose day is not in the extracted history is
missing, and a missing feature is :class:`InsufficientFeatureHistoryError` rather than a
zero. Zero is a real demand value -- a hotel that sold nothing is not a hotel with no
record -- and the training dataset dropped such rows rather than imputing them, so imputing
here would score a row of a kind the model never saw.

## What the server owns

Everything. The artifact, the model version, the feature version, the dataset version, the
feature columns, their order, the horizon and the cutoff are all fixed here. A request supplies
a hotel and a target date; it cannot name an artifact, a version, a column, an estimator or a
path, and there is no parameter through which it could.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from app.ml.dataset import (
    calendar_features,
    cutoff_date_for,
    lag_features,
    prediction_cutoff,
    rolling_mean_features,
)

# --- the one approved model ---------------------------------------------------------------


class ServingError(Exception):
    """Base class for every refusal the serving boundary issues.

    Deliberately NOT an :class:`~app.core.errors.AppError`. These are facts about the model and
    its inputs, and the decision about what a client is told is made one layer up, by the
    service, in the project's existing error vocabulary. A domain error raised from here would
    be this module deciding an HTTP status, which is not its job.
    """


class ArtifactUnavailableError(ServingError):
    """The approved artifact could not be obtained: no ML runtime, or no artifact present."""


class ArtifactRejectedError(ServingError):
    """An artifact was found and refused. It is not the approved model, or it has been altered."""


class InsufficientFeatureHistoryError(ServingError):
    """This hotel has too little realised demand for the features this model requires."""


class InferenceFailedError(ServingError):
    """The verified model was asked for a prediction and did not produce a usable one."""


class UnservedHorizonError(ServingError):
    """No approved model forecasts at the horizon a request named."""


#: The claims block the approved 7-day artifact must carry, exactly.
#:
#: All four are ``false`` and all four must stay ``false``. This model is an offline research
#: candidate: Stage 6.4 accepted it against a predeclared offline policy and established
#: neither production accuracy nor cross-hotel generalisation, and Stage 6.5 recorded that in
#: the artifact. Serving it does not change any of that, and an artifact that claimed otherwise
#: would be an artifact somebody had edited -- which is why this is checked rather than ignored.
#:
#: ``serving_enabled`` is the subtle one. It stays ``false`` because the ARTIFACT grants no
#: serving approval; the approval lives here, in the server, as :data:`APPROVED_MODEL`. Keeping
#: the flag false means the offline loader's refusal of a self-authorising artifact remains in
#: force unchanged, and the one thing that can authorise serving is code review of this file.
EXPECTED_CLAIMS: Mapping[str, bool] = MappingProxyType(
    {
        "production_ready": False,
        "production_accuracy_established": False,
        "cross_hotel_generalisation_established": False,
        "serving_enabled": False,
    }
)

#: The claims block a Stage 7.14 horizon artifact must carry, exactly: the four above, plus the
#: two that protocol added. Being served (R2.4) changes none of them.
HORIZON_CLAIMS: Mapping[str, bool] = MappingProxyType(
    {
        "production_ready": False,
        "production_accuracy_established": False,
        "cross_hotel_generalisation_established": False,
        "business_value_established": False,
        "serving_enabled": False,
        "uncertainty_quantified": False,
    }
)

#: The claims block a Stage SF scale-free artifact must carry, exactly: the six above, plus one.
#: Forecasting on a hotel's own scale is not the same as forecasting a small hotel accurately, and
#: no real small-hotel data has measured the second (``docs/ml-scale-free-models.md`` §6), so the
#: artifact says so and the server checks that it still does.
SCALE_FREE_CLAIMS: Mapping[str, bool] = MappingProxyType(
    {**HORIZON_CLAIMS, "small_hotel_accuracy_established": False}
)

#: The probe grid an artifact's canonical digest was computed on. ``artifact_v1`` is Stage
#: 6.5's fixed nine-column grid; ``model_columns`` is Stage 7.14's same rule over the model's
#: own columns (``ml.artifact.column_probe_matrix``).
PROBE_GRID_ARTIFACT_V1 = "artifact_v1"
PROBE_GRID_MODEL_COLUMNS = "model_columns"


@dataclass(frozen=True, slots=True)
class ApprovedModel:
    """The identity of an artifact this server will load.

    Pinned as data rather than read from whatever file is on disk. That inversion is the point:
    the artifact declares what it is, and this says what it must be, so a swapped, rebuilt or
    edited artifact is a mismatch rather than a new model quietly being served.

    ``canonical_model_digest`` is the cross-build fingerprint Stage 6.5 established -- a hash
    over the feature columns, the estimator configuration, the training extent and the model's
    predictions on a fixed synthetic probe grid. The payload's own SHA-256 is deliberately NOT
    pinned here: pickle bytes are a property of the interpreter, the scikit-learn build and the
    NumPy build, and Stage 6.5 makes no claim that they reproduce across toolchains. The
    payload digest is still checked -- against the artifact's own metadata, before a byte is
    deserialised -- which is the integrity question it can actually answer.
    """

    model_name: str
    model_version: str
    feature_version: str
    dataset_version: str
    dataset_sha256: str
    canonical_model_digest: str
    schema_version: str
    artifact_format: str
    forecast_horizon_days: int
    feature_columns: tuple[str, ...]
    lag_days: tuple[int, ...]
    #: Windows of ``demand_rolling_mean_<w>``, each ending at the cutoff. Empty for the 7-day
    #: model, which has no rolling means.
    rolling_windows: tuple[int, ...] = ()
    #: Whether ``on_books_room_nights_at_cutoff`` is one of the inputs.
    uses_on_books: bool = False
    #: The claims block the artifact must carry, exactly.
    expected_claims: Mapping[str, bool] = EXPECTED_CLAIMS
    #: Which probe grid the canonical digest, and so the probe check, was computed on.
    probe_grid: str = PROBE_GRID_ARTIFACT_V1
    #: One line describing the arithmetic, carried in every response so a prediction explains
    #: itself without a second lookup.
    methodology: str = ""

    @property
    def lookback_days(self) -> int:
        """How far back feature acquisition must reach, and nothing more.

        The longest lag reaches ``target - lag``; the longest rolling window, which ends at the
        cutoff ``target - horizon``, reaches ``target - horizon - (window - 1)``.
        """
        reach = [*self.lag_days]
        reach.extend(self.forecast_horizon_days + window - 1 for window in self.rolling_windows)
        return max(reach)


#: The 7-day model. Since Stage SF it is ``demand_baseline_v2``: ``demand_baseline_v1``'s nine
#: inputs and dataset, read on the hotel's own scale. Its identity is the one
#: ``ml/models/demand_baseline_v2/artifact.json`` records; every field is checked on load.
APPROVED_MODEL = ApprovedModel(
    model_name="demand_baseline",
    model_version="demand_baseline_v2",
    feature_version="v1",
    dataset_version="v1",
    dataset_sha256="904b819f84f252350ad3387db60fa8fb18f56771447b2c369f3741f65f57095d",
    canonical_model_digest="d4ac66ef47f3a199290d2c8c36c3fba0139706cde465e0d62b01425441812305",
    schema_version="artifact_v1",
    artifact_format="pickle",
    forecast_horizon_days=7,
    feature_columns=(
        "day_of_week",
        "day_of_month",
        "month",
        "week_of_year",
        "day_of_year",
        "is_weekend",
        "demand_lag_7",
        "demand_lag_14",
        "demand_lag_28",
    ),
    lag_days=(7, 14, 28),
    expected_claims=SCALE_FREE_CLAIMS,
    probe_grid=PROBE_GRID_MODEL_COLUMNS,
    methodology=(
        "Gradient-boosted regression trees (HistGradientBoostingRegressor) fitted offline on the "
        "Stage 6.2 demand dataset, forecasting occupied room nights seven days ahead from six "
        "calendar features and three realised-demand lags, each lag read relative to the hotel's "
        "own level so that the forecast is on the hotel's own scale."
    ),
)

_HORIZON_CALENDAR = (
    "day_of_week",
    "day_of_month",
    "month",
    "week_of_year",
    "day_of_year",
    "is_weekend",
)
_HORIZON_ROLLING = (
    "demand_rolling_mean_7",
    "demand_rolling_mean_14",
    "demand_rolling_mean_28",
    "on_books_room_nights_at_cutoff",
)

#: The 14-day model. Since Stage SF it is ``demand_h14_v2``: Stage 7.14's ``demand_h14_v1``
#: inputs and dataset, read on the hotel's own scale and anchored on the room nights already on
#: the books. Its identity is the one ``ml/models/demand_h14_v2/artifact.json`` records; every
#: field is checked on load.
APPROVED_MODEL_H14 = ApprovedModel(
    model_name="demand_horizon",
    model_version="demand_h14_v2",
    feature_version="v1",
    dataset_version="v1",
    dataset_sha256="56f9dfcce9d0ed685d7d24174f22a76efa180d71da8d3eb4604deea352e80fef",
    canonical_model_digest="24d159b917f2b5373b7ac312a0719614e5021f206d58931ff16b6e7c5b363391",
    schema_version="artifact_v1",
    artifact_format="pickle",
    forecast_horizon_days=14,
    feature_columns=(*_HORIZON_CALENDAR, "demand_lag_14", "demand_lag_28", *_HORIZON_ROLLING),
    lag_days=(14, 28),
    rolling_windows=(7, 14, 28),
    uses_on_books=True,
    expected_claims=SCALE_FREE_CLAIMS,
    probe_grid=PROBE_GRID_MODEL_COLUMNS,
    methodology=(
        "Gradient-boosted regression trees (HistGradientBoostingRegressor) fitted offline on the "
        "Stage 7.14 horizon-matched dataset, forecasting occupied room nights fourteen days "
        "ahead from six calendar features, two demand lags, three rolling means and the room "
        "nights already on the books at the cutoff, each read relative to the hotel's own level "
        "so that the forecast is on the hotel's own scale."
    ),
)

#: The 28-day model of the same family: since Stage SF, ``demand_h28_v2``.
APPROVED_MODEL_H28 = ApprovedModel(
    model_name="demand_horizon",
    model_version="demand_h28_v2",
    feature_version="v1",
    dataset_version="v1",
    dataset_sha256="61c51f4fe068bc3d52292cff659a1d32b88ab7794317b010f745364a1a139e11",
    canonical_model_digest="8b3c21d0afc99b2df1cd026107cefefb746f82e1bd9b43e07b11b056d7cb127e",
    schema_version="artifact_v1",
    artifact_format="pickle",
    forecast_horizon_days=28,
    feature_columns=(*_HORIZON_CALENDAR, "demand_lag_28", *_HORIZON_ROLLING),
    lag_days=(28,),
    rolling_windows=(7, 14, 28),
    uses_on_books=True,
    expected_claims=SCALE_FREE_CLAIMS,
    probe_grid=PROBE_GRID_MODEL_COLUMNS,
    methodology=(
        "Gradient-boosted regression trees (HistGradientBoostingRegressor) fitted offline on the "
        "Stage 7.14 horizon-matched dataset, forecasting occupied room nights twenty-eight days "
        "ahead from six calendar features, one demand lag, three rolling means and the room "
        "nights already on the books at the cutoff, each read relative to the hotel's own level "
        "so that the forecast is on the hotel's own scale."
    ),
)

#: Every model this server serves, by the horizon it forecasts at (R2.4). A request names a
#: horizon and nothing else; the model, and everything about it, follows from this table.
#:
#: The 7-day horizon keeps the Stage 6.2 dataset's model (``demand_baseline_v1``, and since Stage SF
#: ``demand_baseline_v2``) rather than Stage 7.14's ``demand_h7_v1``. The two were measured on
#: different datasets and Stage 7.14 records that they are not comparable, so replacing one with
#: the other would be a method selection nothing here has evidence for.
APPROVED_MODELS: Mapping[int, ApprovedModel] = MappingProxyType(
    {
        model.forecast_horizon_days: model
        for model in (APPROVED_MODEL, APPROVED_MODEL_H14, APPROVED_MODEL_H28)
    }
)

#: The horizons a request may name, ascending.
SERVED_HORIZONS: tuple[int, ...] = tuple(sorted(APPROVED_MODELS))


def approved_model_for(horizon_days: int) -> ApprovedModel:
    """The model that forecasts at *horizon_days*, or :class:`UnservedHorizonError`."""
    model = APPROVED_MODELS.get(horizon_days)
    if model is None:
        raise UnservedHorizonError(f"no approved model forecasts {horizon_days} days ahead")
    return model


#: Decimal places a feature value is formatted to before it is hashed (Stage 6.8).
#:
#: Six, the same as the artifact's probe grid and for the same reason: coarse enough that a
#: last-bit floating-point difference cannot move the digest, fine enough that a real change to
#: an input does. The features here are room-night counts and calendar integers, so six decimals
#: is far finer than any difference that could mean something.
FEATURE_DIGITS = 6

#: The 7-day model's one-line description. Each model carries its own as ``methodology``.
METHODOLOGY = APPROVED_MODEL.methodology

#: What the model is, stated in the response so nobody has to infer it from a version string.
MODEL_STATUS = "offline_research_candidate"


# --- the acquisition window ------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class FeatureWindow:
    """The span of realised demand a single prediction is allowed to read.

    Both bounds inclusive, and ``date_to`` IS the cutoff date -- the last day whose demand is
    known at prediction time. Expressing the window this way is what makes leakage a property
    of the query bounds rather than of a filter somebody has to remember to apply: the
    extraction cannot return the target day, because the target day is outside the range it is
    given.
    """

    date_from: dt.date
    date_to: dt.date
    cutoff: dt.datetime

    @property
    def days(self) -> int:
        return (self.date_to - self.date_from).days + 1


def feature_window(target_date: dt.date, *, model: ApprovedModel = APPROVED_MODEL) -> FeatureWindow:
    """The one bounded range feature acquisition needs, derived from the model's own lags.

    ``date_to`` is ``cutoff_date_for(target_date, horizon)`` -- the shared Stage 6.1 definition,
    imported rather than restated, so the serving cutoff and the training cutoff cannot drift
    into two answers.
    """
    cutoff_day = cutoff_date_for(target_date, model.forecast_horizon_days)
    return FeatureWindow(
        date_from=target_date - dt.timedelta(days=model.lookback_days),
        date_to=cutoff_day,
        cutoff=prediction_cutoff(target_date, model.forecast_horizon_days),
    )


# --- feature assembly ----------------------------------------------------------------------


def build_feature_values(
    demand_by_date: Mapping[dt.date, int],
    target_date: dt.date,
    *,
    model: ApprovedModel = APPROVED_MODEL,
    on_books_room_nights: int | None = None,
) -> dict[str, float]:
    """The exact feature vector this artifact consumes, in the exact order it consumes it.

    Assembled from the Stage 6.1 primitives -- :func:`~app.ml.dataset.calendar_features` and
    :func:`~app.ml.dataset.lag_features` -- rather than from a second implementation written
    for serving. A serving-only copy of "demand seven days ago" is how the features a model was
    trained on and the features it is asked to score quietly stop being the same thing.

    Order is part of the contract: the estimator consumes the row positionally, so a correct
    set of values in the wrong order is a wrong prediction rather than an error. The returned
    mapping is built by walking ``model.feature_columns``, and the result is checked against
    that tuple before it is returned.

    Raises :class:`InsufficientFeatureHistoryError` when any lag day is absent from
    *demand_by_date* -- which holds observed days only, an observed zero included (see
    :func:`~app.ml.dataset.observed_demand`). That is not a defensive nicety: the three lags
    reach 7, 14 and 28 days back, so a hotel whose demand is not observed on those days cannot
    be scored by this model, and saying so is more useful than a number computed from a
    filled-in zero.

    The horizon models (R2.4) add two kinds of input, assembled the same way:

    * **rolling means** from :func:`~app.ml.dataset.rolling_mean_features`, each over a whole
      window ending at the cutoff and ``None`` if any day of it is unobserved -- so a gap is
      :class:`InsufficientFeatureHistoryError`, exactly as a missing lag is;
    * **on-the-books room nights** at the cutoff, *on_books_room_nights*, which the caller
      reads with :meth:`~app.repositories.ml_demand.MlDemandRepository.on_books_room_nights_by_date`
      at this model's horizon. Zero is a real count (nothing was booked yet), so it is a value;
      ``None`` means the caller did not supply it, which is a programming error, not history.
    """
    calendar = calendar_features(target_date)
    lags = lag_features(
        demand_by_date, target_date, model.forecast_horizon_days, list(model.lag_days)
    )
    rolling = rolling_mean_features(
        demand_by_date, target_date, model.forecast_horizon_days, list(model.rolling_windows)
    )

    missing = sorted(name for name, value in {**lags, **rolling}.items() if value is None)
    if missing:
        raise InsufficientFeatureHistoryError(
            f"{len(missing)} of {len(lags) + len(rolling)} demand inputs have no observed value "
            f"at or before the cutoff for {target_date.isoformat()}"
        )

    available: dict[str, float | None] = {**calendar, **lags, **rolling}
    if model.uses_on_books:
        if on_books_room_nights is None or on_books_room_nights < 0:
            raise ServingError(
                f"{model.model_version} needs the room nights on the books at its cutoff"
            )
        available["on_books_room_nights_at_cutoff"] = on_books_room_nights
    values: dict[str, float] = {}
    for name in model.feature_columns:
        value = available.get(name)
        if value is None:
            # Unreachable while the columns and the two producers agree; asserted rather than
            # assumed, because the failure it guards against is a silently short row.
            raise ArtifactRejectedError(
                f"the serving contract names feature {name!r}, which nothing here produces"
            )
        values[name] = float(value)

    if tuple(values) != model.feature_columns:
        raise ArtifactRejectedError(
            "the assembled feature vector is not in the model's column order"
        )
    return values


def feature_digest(features: Mapping[str, float], *, model: ApprovedModel = APPROVED_MODEL) -> str:
    """A reproducible fingerprint of the exact inputs a prediction was computed from.

    Stage 6.8 persists one row per prediction, and this is what makes two predictions the *same*
    prediction. Hotel, target date, horizon and model version are not enough on their own: a
    booking recorded late changes ``demand_lag_7``, so those four can legitimately describe two
    different numbers on two different days. Including the inputs is what lets a repeat be
    recognised as a repeat and a genuinely new prediction be recognised as new.

    The rule, written out so a row can be checked by hand rather than only by the code that
    wrote it: SHA-256, hex, over the UTF-8 encoding of a compact JSON array of ``[name, value]``
    pairs, in the model's own column order, with every value formatted to exactly
    :data:`FEATURE_DIGITS` decimal places.

    Order is part of the digest. Two vectors with the same values under different names, or the
    same names in a different order, are different inputs and hash differently -- which is the
    same reason the estimator consumes its columns positionally.
    """
    if tuple(features) != model.feature_columns:
        raise ServingError(
            "a feature vector can only be fingerprinted in the model's own column order"
        )
    pairs = [[name, format(float(features[name]), f".{FEATURE_DIGITS}f")] for name in features]
    canonical = json.dumps(pairs, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


__all__ = [
    "APPROVED_MODEL",
    "APPROVED_MODELS",
    "APPROVED_MODEL_H14",
    "APPROVED_MODEL_H28",
    "EXPECTED_CLAIMS",
    "FEATURE_DIGITS",
    "HORIZON_CLAIMS",
    "METHODOLOGY",
    "MODEL_STATUS",
    "PROBE_GRID_ARTIFACT_V1",
    "PROBE_GRID_MODEL_COLUMNS",
    "SCALE_FREE_CLAIMS",
    "SERVED_HORIZONS",
    "ApprovedModel",
    "ArtifactRejectedError",
    "ArtifactUnavailableError",
    "FeatureWindow",
    "InferenceFailedError",
    "InsufficientFeatureHistoryError",
    "ServingError",
    "UnservedHorizonError",
    "approved_model_for",
    "build_feature_values",
    "feature_digest",
    "feature_window",
]
