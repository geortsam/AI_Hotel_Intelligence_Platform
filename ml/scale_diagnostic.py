"""Stage SF: the served models on smaller versions of the same two hotels -- a thinning diagnostic.

## The question

What does each model forecast for a hotel that sells a few room nights a night? No public dataset
of such hotels was found (R2.4), so the question cannot be answered with real small hotels. What
can be done is to make the two public hotels small and see what each model does with them.

## How a hotel is made small

Every booking in the pinned source is kept, independently, with probability ``p``: one seeded
draw per parsed booking, in source order (:func:`thin`). Whole bookings go or stay, so the stays
that remain keep their lengths, their lead times and their cancellations, and the calendar shape
of demand is the source's own; only the volume falls, to about ``p`` of what it was.

The kept bookings are rebuilt into each served model's dataset exactly as the committed datasets
are built from all of them -- Stage 6.1's :func:`app.ml.dataset.build_rows`, the offline
pipeline's demand and on-the-books counts -- over the **original** observation window of each
hotel, so that every thinned row has the date, the partition and the cutoff of a committed row.
That the rebuild is faithful is checked rather than assumed: at ``p = 1`` it must reproduce every
committed row of every dataset exactly -- target, cutoff, horizon and every feature, an absent
value included (the ``integrity`` block).

v1, v2 and the seasonal-naive baseline are then scored on the thinned validation and test rows.
The models are fitted **once**, on the full training partition: the question is what a model
already trained does when it is asked about a smaller hotel, which is what the server does.

## What it shows, and what it does not

It shows what each model computes on inputs of a smaller scale but a realistic shape. It does
not show accuracy on small hotels: a thinned hotel is the same two Portuguese hotels at lower
volume, not a ten-room guesthouse, whose capacity binds, whose sell-outs cap demand and whose
guests are not those guests. Thinning also adds the noise of small counts, which the baseline
pays as much as the models do. Every claim is false.

It needs the raw source, which is not committed (``ml/README.md`` says where it comes from), so CI
cannot re-run it. The record is checked for its internal consistency and against the served
models' identities in CI, and reproduced in full wherever the source is present.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import platform
import random
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy
import scipy
import sklearn

from app.ml.dataset import (
    DEFAULT_LAG_DAYS,
    DEFAULT_ROLLING_WINDOWS,
    HotelHistory,
    ObservationPeriod,
    build_rows,
    observed_demand,
)
from ml.artifact import HELD_OUT_PARTITIONS
from ml.horizons import spec_for
from ml.loading import REPOSITORY_ROOT, ProcessedDataset, ProcessedRow
from ml.metrics import metric_set
from ml.models import LearnedModel, seasonal_naive_predictions
from ml.pipelines.offline_demand import (
    SOURCE_NAME,
    SOURCE_SHA256,
    ParsedSource,
    SourceBooking,
    coverage_window,
    demand_by_date,
    offline_hotel_id,
    on_books_by_date,
    read_source,
)
from ml.scale_free import (
    CLAIMS,
    SPECS,
    STAGE,
    ScaleFreeSpec,
    canonical_model_digest,
    load_spec_dataset,
    predecessor_model,
    train_scale_free_artifact,
)

SCHEMA_VERSION = "scale_diagnostic_v1"
DEFAULT_SOURCE = REPOSITORY_ROOT / "ml" / "data" / "raw" / "demand_daily_v1_source.csv"
RECORD_PATH = REPOSITORY_ROOT / "ml" / "evaluations" / "scale_diagnostic_v1.json"

#: The fractions of bookings kept. A half, a quarter, a tenth, a twentieth.
KEEP_PROBABILITIES: tuple[float, ...] = (0.5, 0.25, 0.1, 0.05)

#: Three independent thinnings at each fraction, so that one lucky draw is visible as such.
SEEDS: tuple[int, ...] = (1, 2, 3)

THINNING_RULE = (
    "each parsed booking is kept with probability p, by one draw of random.Random(label) per "
    "booking in source order, where label is 'scale-diagnostic:{p}:{seed}'; the kept bookings are "
    "rebuilt into each served model's dataset over each hotel's original observation window"
)
SCORING_RULE = (
    "v2 (the served Stage SF model), v1 (the model it replaced, refitted and verified by digest) "
    "and the seasonal-naive baseline, all fitted once on the full training partition, scored on "
    "the thinned validation and test rows where all three produced a forecast"
)

LIMITATIONS: tuple[str, ...] = (
    "Synthetic: a thinned hotel is the same two hotels at lower volume, not a small hotel. "
    "Capacity, sell-outs and guest mix of real small hotels are absent.",
    "Small counts are noisy, and the noise is the thinning's: every method pays it.",
    "The models were fitted on the full-volume training partition; nothing was refitted on "
    "thinned data.",
    "The raw source is not committed, so the record is reproduced locally, not in CI.",
)


class ScaleDiagnosticError(Exception):
    """The source, a rebuild or a model is not the one this diagnostic describes."""


# --- thinning and rebuilding ---------------------------------------------------------------------


def seed_label(probability: float, seed: int) -> str:
    return f"scale-diagnostic:{probability}:{seed}"


def thin(
    bookings: Sequence[SourceBooking], probability: float, seed: int
) -> tuple[SourceBooking, ...]:
    """Keep each booking with probability ``probability``; one seeded draw per booking."""
    if not 0.0 < probability <= 1.0:
        raise ScaleDiagnosticError(f"a keep probability must be in (0, 1], not {probability}")
    draws = random.Random(seed_label(probability, seed))
    return tuple(booking for booking in bookings if draws.random() < probability)


@dataclass(frozen=True, slots=True)
class RebuildPlan:
    """How one served model's dataset is rebuilt: its dataset horizon, lags and windows."""

    spec: ScaleFreeSpec
    lag_days: tuple[int, ...]
    rolling_windows: tuple[int, ...]


def plan_for(spec: ScaleFreeSpec) -> RebuildPlan:
    """The 7-day model reads Stage 6.2's daily dataset; 14 and 28 read Stage 7.14's."""
    if spec.dataset_horizon_days == 1:
        return RebuildPlan(spec, tuple(DEFAULT_LAG_DAYS), tuple(DEFAULT_ROLLING_WINDOWS))
    horizon = spec_for(spec.dataset_horizon_days)
    return RebuildPlan(spec, tuple(horizon.lag_days), tuple(horizon.rolling_windows))


def rebuild_rows(
    bookings: Sequence[SourceBooking],
    *,
    windows: Mapping[str, tuple[dt.date, dt.date]],
    plan: RebuildPlan,
    partitions: Mapping[tuple[str, dt.date], str],
) -> tuple[ProcessedRow, ...]:
    """The rows the offline pipeline would build from ``bookings``, over the given windows.

    Each row takes its partition from the committed row of the same hotel and date; a row the
    committed dataset does not have is an error, because over the original windows there is none.
    """
    horizon_days = plan.spec.dataset_horizon_days
    demand = demand_by_date(bookings)
    on_books = on_books_by_date(bookings, horizon_days=horizon_days)
    keys: dict[object, str] = {}
    histories: list[HotelHistory] = []
    for hotel_key in sorted(windows):
        first, last = windows[hotel_key]
        covered = observed_demand(
            demand.get(hotel_key, {}), (ObservationPeriod(first, last),), first, last
        )
        hotel_on_books = on_books.get(hotel_key, {})
        public_id = offline_hotel_id(hotel_key)
        keys[public_id] = hotel_key
        histories.append(
            HotelHistory(
                hotel_public_id=public_id,
                demand_by_date=covered,
                on_books_by_date={day: hotel_on_books.get(day, 0) for day in covered},
                rooms_existing_by_date={},
            )
        )
    built = build_rows(
        tuple(histories),
        horizon_days=horizon_days,
        lag_days=plan.lag_days,
        rolling_windows=plan.rolling_windows,
    )
    rows: list[ProcessedRow] = []
    for row in built:
        hotel_key = keys[row.hotel_public_id]
        partition = partitions.get((hotel_key, row.target_date))
        if partition is None:
            raise ScaleDiagnosticError(
                f"the rebuild produced {hotel_key} {row.target_date}, which no committed row has"
            )
        rows.append(
            ProcessedRow(
                hotel_key=hotel_key,
                hotel_public_id=row.hotel_public_id,
                target_date=row.target_date,
                horizon_days=row.horizon_days,
                prediction_cutoff=row.prediction_cutoff,
                partition=partition,
                target_room_nights=row.target_room_nights,
                features={
                    name: None if value is None else float(value)
                    for name, value in row.features.items()
                },
            )
        )
    return tuple(rows)


def integrity(rebuilt: Sequence[ProcessedRow], dataset: ProcessedDataset) -> dict[str, object]:
    """How many rebuilt rows differ from the committed rows, in any column. Must be zero."""
    committed = {(row.hotel_key, row.target_date): row for row in dataset.rows}
    mismatches = 0
    for row in rebuilt:
        other = committed.get((row.hotel_key, row.target_date))
        if other is None or (
            other.hotel_public_id,
            other.horizon_days,
            other.prediction_cutoff,
            other.partition,
            other.target_room_nights,
        ) != (
            row.hotel_public_id,
            row.horizon_days,
            row.prediction_cutoff,
            row.partition,
            row.target_room_nights,
        ):
            mismatches += 1
            continue
        if any(
            other.features.get(name) != row.features.get(name) for name in dataset.feature_names
        ):
            mismatches += 1
    return {
        "dataset_sha256": dataset.sha256,
        "committed_rows": len(dataset.rows),
        "rebuilt_rows": len(rebuilt),
        "mismatches": mismatches + abs(len(dataset.rows) - len(rebuilt)),
        "columns_compared": [
            "hotel_public_id",
            "horizon_days",
            "prediction_cutoff",
            "partition",
            "target_room_nights",
            *dataset.feature_names,
        ],
    }


# --- scoring -------------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class ServedPair:
    """One horizon's v2 and v1 models, fitted once, with the committed dataset they came from."""

    plan: RebuildPlan
    dataset: ProcessedDataset
    v2: LearnedModel
    v2_digest: str
    v1: LearnedModel

    @property
    def partitions(self) -> dict[tuple[str, dt.date], str]:
        return {(row.hotel_key, row.target_date): row.partition for row in self.dataset.rows}


def served_pair(spec: ScaleFreeSpec) -> ServedPair:
    dataset = load_spec_dataset(spec)
    artifact = train_scale_free_artifact(spec, dataset)
    return ServedPair(
        plan=plan_for(spec),
        dataset=dataset,
        v2=artifact.model,
        v2_digest=canonical_model_digest(artifact),
        v1=predecessor_model(spec, dataset),
    )


def _round(value: float | None) -> float | None:
    return None if value is None else round(value, 4)


def score(pair: ServedPair, rows: Sequence[ProcessedRow]) -> dict[str, object]:
    """The three methods on the held-out rows of ``rows``, paired."""
    spec = pair.plan.spec
    held = [row for row in rows if row.partition in HELD_OUT_PARTITIONS]
    new = pair.v2.predict(held)
    old = pair.v1.predict(held)
    naive = seasonal_naive_predictions(
        held, lag_days=spec.baseline_lag_days, horizon_days=spec.horizon_days
    )
    paired = [
        (float(row.target_room_nights), a, b, c)
        for row, a, b, c in zip(held, new, old, naive, strict=True)
        if a is not None and b is not None and c is not None
    ]
    actuals = [entry[0] for entry in paired]
    methods = {"v2": 1, "v1": 2, "baseline": 3}
    count = len(paired)
    return {
        "horizon_days": spec.horizon_days,
        "paired_observations": count,
        "mean_actual_room_nights": _round(sum(actuals) / count) if count else None,
        "mae": {
            name: _round(metric_set(actuals, [entry[i] for entry in paired]).mae)
            for name, i in methods.items()
        },
        "mean_error": {
            name: _round(sum(entry[i] - entry[0] for entry in paired) / count) if count else None
            for name, i in methods.items()
        },
    }


def _summary(results: Sequence[Mapping[str, Any]]) -> list[dict[str, object]]:
    """The mean over seeds of each figure, per keep probability and horizon."""
    groups: dict[tuple[float, int], list[Mapping[str, Any]]] = {}
    for result in results:
        key = (float(result["keep_probability"]), int(result["horizon_days"]))
        groups.setdefault(key, []).append(result)

    def mean(values: Sequence[float]) -> float:
        return round(sum(values) / len(values), 4)

    methods = ("v2", "v1", "baseline")
    return [
        {
            "keep_probability": probability,
            "horizon_days": horizon,
            "seeds": len(members),
            "mean_actual_room_nights": mean([m["mean_actual_room_nights"] for m in members]),
            "mae": {name: mean([m["mae"][name] for m in members]) for name in methods},
            "mean_error": {
                name: mean([m["mean_error"][name] for m in members]) for name in methods
            },
        }
        for (probability, horizon), members in groups.items()
    ]


# --- the run -------------------------------------------------------------------------------------


def read_pinned_source(path: Path) -> ParsedSource:
    """The raw source, refused unless its bytes are the pinned ones."""
    if not path.is_file():
        raise ScaleDiagnosticError(
            f"{path} is not present. The raw source is not committed; ml/README.md says where "
            "to obtain it and how its digest is checked."
        )
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest != SOURCE_SHA256:
        raise ScaleDiagnosticError(f"{path.name} hashes to {digest}, not {SOURCE_SHA256}")
    with path.open(newline="", encoding="utf-8") as handle:
        return read_source(handle)


def run(source: Path = DEFAULT_SOURCE) -> dict[str, object]:
    """The whole diagnostic, as a record without its content checksum."""
    parsed = read_pinned_source(source)
    bookings = parsed.bookings
    windows = coverage_window(bookings)
    pairs = [served_pair(spec) for spec in SPECS]

    checks: list[dict[str, object]] = []
    unthinned: list[dict[str, object]] = []
    for pair in pairs:
        full = rebuild_rows(bookings, windows=windows, plan=pair.plan, partitions=pair.partitions)
        check = integrity(full, pair.dataset)
        if check["mismatches"] != 0:
            raise ScaleDiagnosticError(
                f"{pair.plan.spec.dataset_name}: the rebuild from all bookings differs from the "
                f"committed dataset in {check['mismatches']} row(s); nothing thinned can be trusted"
            )
        checks.append({"model_version": pair.plan.spec.model_version, **check})
        unthinned.append(score(pair, full))

    results: list[dict[str, object]] = []
    for probability in KEEP_PROBABILITIES:
        for seed in SEEDS:
            kept = thin(bookings, probability, seed)
            for pair in pairs:
                rows = rebuild_rows(
                    kept, windows=windows, plan=pair.plan, partitions=pair.partitions
                )
                results.append(
                    {
                        "keep_probability": probability,
                        "seed": seed,
                        "bookings_kept": len(kept),
                        **score(pair, rows),
                    }
                )

    return {
        "schema_version": SCHEMA_VERSION,
        "stage": STAGE,
        "question": (
            "What does each served model forecast for a hotel selling a few room nights a night, "
            "when the hotel is one of the two public hotels with most of its bookings removed?"
        ),
        "source": {
            "name": SOURCE_NAME,
            "sha256": SOURCE_SHA256,
            "bookings_parsed": len(bookings),
            "observation_windows": {
                key: [first.isoformat(), last.isoformat()]
                for key, (first, last) in sorted(windows.items())
            },
        },
        "thinning": {
            "rule": THINNING_RULE,
            "keep_probabilities": list(KEEP_PROBABILITIES),
            "seeds": list(SEEDS),
        },
        "scoring": {
            "rule": SCORING_RULE,
            "partitions": list(HELD_OUT_PARTITIONS),
            "mean_error": "mean of (forecast - actual); positive = forecasts too high",
        },
        "models": [
            {
                "horizon_days": pair.plan.spec.horizon_days,
                "v2": {
                    "model_version": pair.plan.spec.model_version,
                    "canonical_model_digest": pair.v2_digest,
                },
                "v1": {
                    "model_version": pair.plan.spec.predecessor_version,
                    "canonical_model_digest": pair.plan.spec.predecessor_digest,
                },
                "baseline_method": pair.plan.spec.baseline_method,
                "dataset": pair.plan.spec.dataset_name,
            }
            for pair in pairs
        ],
        "integrity": checks,
        "unthinned": unthinned,
        "results": results,
        "summary": _summary(results),
        "limitations": list(LIMITATIONS),
        "claims": dict(CLAIMS),
        "generation": {
            "note": "Wall-clock and toolchain metadata, outside the content checksum.",
            "created_at": dt.datetime.now(dt.UTC).isoformat(),
            "created_by": "ml/pipelines/evaluate_scale_diagnostic.py",
            "environment": {
                "python": sys.version.split()[0],
                "platform": platform.system(),
                "scikit_learn": sklearn.__version__,
                "numpy": numpy.__version__,
                "scipy": scipy.__version__,
            },
        },
    }


__all__ = [
    "DEFAULT_SOURCE",
    "KEEP_PROBABILITIES",
    "RECORD_PATH",
    "SCHEMA_VERSION",
    "SEEDS",
    "RebuildPlan",
    "ScaleDiagnosticError",
    "integrity",
    "plan_for",
    "read_pinned_source",
    "rebuild_rows",
    "run",
    "score",
    "seed_label",
    "served_pair",
    "thin",
]
