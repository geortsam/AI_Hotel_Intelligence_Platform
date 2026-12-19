"""Stage SF: the thinning diagnostic -- its rebuild is the pipeline's, and its record is consistent.

The raw source is not committed, so the full diagnostic cannot run in CI. What can, does:

* **the rebuild** is held against the real pipeline on the committed 300-row verbatim excerpt of
  the source: every dataset the pipeline builds from the excerpt is rebuilt from the excerpt's
  bookings and must agree in every row and every column (the same check the diagnostic makes on
  the full source at ``p = 1`` before it thins anything);
* **the thinning** is deterministic, keeps everything at ``p = 1``, and refuses a probability
  outside ``(0, 1]``;
* **the committed record** is internally consistent and names the served models by the digests
  the server pins.

Where the source is present, the record is also reproduced in full.
"""

from __future__ import annotations

import dataclasses
import io
import json
from functools import cache
from pathlib import Path
from typing import Any

import pytest

from app.ml.serving import APPROVED_MODELS
from ml import scale_diagnostic as sd
from ml import scale_free as sf
from ml.horizons import build_horizon_dataset, spec_for
from ml.loading import REPOSITORY_ROOT, ProcessedDataset, ProcessedRow, load_processed_dataset
from ml.manifests import content_checksum, stamp_content_checksum
from ml.pipelines.offline_demand import (
    SOURCE_SHA256,
    ParsedSource,
    build_offline_dataset,
    coverage_window,
    read_source,
    serialise_dataset,
)
from tests.ml.test_offline_demand import FIXTURE

REPORT = REPOSITORY_ROOT / "docs" / "ml-scale-free-models.md"


@cache
def excerpt() -> ParsedSource:
    return read_source(io.StringIO(FIXTURE.read_text(encoding="utf-8"), newline=""))


def excerpt_dataset(spec: sf.ScaleFreeSpec, directory: Path) -> ProcessedDataset:
    """The dataset the real pipeline builds from the excerpt, written and loaded back."""
    if spec.dataset_horizon_days == 1:
        processed = serialise_dataset(build_offline_dataset(excerpt()))
    else:
        built = build_horizon_dataset(
            excerpt(), spec_for(spec.dataset_horizon_days), source_checksum="0" * 64
        )
        processed = built.processed
    path = directory / f"{spec.dataset_name}.csv"
    path.write_bytes(processed)
    return load_processed_dataset(path)


def partitions(dataset: ProcessedDataset) -> dict[Any, str]:
    return {(row.hotel_key, row.target_date): row.partition for row in dataset.rows}


@pytest.fixture(scope="module")
def committed() -> dict[str, Any]:
    loaded: dict[str, Any] = json.loads(sd.RECORD_PATH.read_text(encoding="utf-8"))
    return loaded


# --- the rebuild is the pipeline's ----------------------------------------------------------------


@pytest.mark.parametrize("spec", sf.SPECS, ids=lambda spec: spec.dataset_name)
def test_on_the_excerpt_the_rebuild_reproduces_every_row_the_pipeline_builds(
    spec: sf.ScaleFreeSpec, tmp_path: Path
) -> None:
    dataset = excerpt_dataset(spec, tmp_path)
    rebuilt = sd.rebuild_rows(
        excerpt().bookings,
        windows=coverage_window(excerpt().bookings),
        plan=sd.plan_for(spec),
        partitions=partitions(dataset),
    )

    check = sd.integrity(rebuilt, dataset)
    columns = check["columns_compared"]
    assert check["mismatches"] == 0
    assert check["rebuilt_rows"] == check["committed_rows"] == len(dataset.rows) > 0
    assert isinstance(columns, list)
    assert set(columns) >= set(dataset.feature_names)


def test_the_integrity_check_sees_a_thinned_rebuild_as_different(tmp_path: Path) -> None:
    """Otherwise the zero above could be a check that compares nothing."""
    spec = sf.SEVEN_DAY
    dataset = excerpt_dataset(spec, tmp_path)
    kept = sd.thin(excerpt().bookings, 0.5, 1)
    rebuilt = sd.rebuild_rows(
        kept,
        windows=coverage_window(excerpt().bookings),
        plan=sd.plan_for(spec),
        partitions=partitions(dataset),
    )

    mismatches = sd.integrity(rebuilt, dataset)["mismatches"]
    assert len(rebuilt) == len(dataset.rows)
    assert isinstance(mismatches, int)
    assert mismatches > 0


def exact_rebuild(tmp_path: Path) -> tuple[list[ProcessedRow], ProcessedDataset]:
    dataset = excerpt_dataset(sf.SEVEN_DAY, tmp_path)
    rebuilt = sd.rebuild_rows(
        excerpt().bookings,
        windows=coverage_window(excerpt().bookings),
        plan=sd.plan_for(sf.SEVEN_DAY),
        partitions=partitions(dataset),
    )
    return list(rebuilt), dataset


def test_one_feature_one_room_night_off_is_one_mismatch(tmp_path: Path) -> None:
    rebuilt, dataset = exact_rebuild(tmp_path)
    index = next(i for i, row in enumerate(rebuilt) if row.features["demand_lag_7"] is not None)
    lag = rebuilt[index].features["demand_lag_7"]
    assert lag is not None
    features = {**rebuilt[index].features, "demand_lag_7": lag + 1.0}
    rebuilt[index] = dataclasses.replace(rebuilt[index], features=features)

    assert sd.integrity(rebuilt, dataset)["mismatches"] == 1


def test_one_target_one_room_night_off_is_one_mismatch(tmp_path: Path) -> None:
    rebuilt, dataset = exact_rebuild(tmp_path)
    row = rebuilt[0]
    rebuilt[0] = dataclasses.replace(row, target_room_nights=row.target_room_nights + 1)

    assert sd.integrity(rebuilt, dataset)["mismatches"] == 1


def test_a_rebuilt_row_the_committed_dataset_does_not_have_is_refused(tmp_path: Path) -> None:
    spec = sf.SEVEN_DAY
    dataset = excerpt_dataset(spec, tmp_path)
    with pytest.raises(sd.ScaleDiagnosticError):
        sd.rebuild_rows(
            excerpt().bookings,
            windows=coverage_window(excerpt().bookings),
            plan=sd.plan_for(spec),
            partitions=dict(list(partitions(dataset).items())[1:]),
        )


def test_each_plan_reads_the_lags_and_windows_of_its_dataset() -> None:
    assert sd.plan_for(sf.SEVEN_DAY).lag_days == (1, 7, 14, 28)
    assert sd.plan_for(sf.FOURTEEN_DAY).lag_days == (14, 28)
    assert sd.plan_for(sf.TWENTY_EIGHT_DAY).lag_days == (28,)
    for spec in sf.SPECS:
        assert sd.plan_for(spec).rolling_windows == (7, 14, 28)


# --- the thinning ---------------------------------------------------------------------------------


def test_keeping_everything_keeps_every_booking_in_order() -> None:
    bookings = excerpt().bookings
    assert sd.thin(bookings, 1.0, 1) == tuple(bookings)


def test_a_thinning_is_a_function_of_its_probability_and_seed() -> None:
    bookings = excerpt().bookings
    assert sd.thin(bookings, 0.5, 2) == sd.thin(bookings, 0.5, 2)
    assert sd.thin(bookings, 0.5, 2) != sd.thin(bookings, 0.5, 3)
    assert sd.seed_label(0.25, 3) == "scale-diagnostic:0.25:3"


def test_a_thinning_keeps_about_the_fraction_asked_for() -> None:
    bookings = excerpt().bookings
    for probability in (0.5, 0.25):
        kept = len(sd.thin(bookings, probability, 1)) / len(bookings)
        assert abs(kept - probability) < 0.1, probability


@pytest.mark.parametrize("probability", [0.0, -0.5, 1.5])
def test_a_probability_outside_zero_to_one_is_refused(probability: float) -> None:
    with pytest.raises(sd.ScaleDiagnosticError):
        sd.thin(excerpt().bookings, probability, 1)


def test_a_source_that_is_not_the_pinned_one_is_refused(tmp_path: Path) -> None:
    other = tmp_path / "hotels.csv"
    other.write_bytes(FIXTURE.read_bytes())
    with pytest.raises(sd.ScaleDiagnosticError):
        sd.read_pinned_source(other)
    with pytest.raises(sd.ScaleDiagnosticError):
        sd.read_pinned_source(tmp_path / "absent.csv")


# --- the committed record -------------------------------------------------------------------------


def test_the_record_carries_its_own_content_checksum(committed: dict[str, Any]) -> None:
    assert committed["generation"]["content_sha256"] == content_checksum(committed)
    assert committed["schema_version"] == sd.SCHEMA_VERSION
    assert committed["claims"] == dict(sf.CLAIMS)


def test_the_record_ran_what_the_module_declares(committed: dict[str, Any]) -> None:
    assert committed["thinning"]["keep_probabilities"] == list(sd.KEEP_PROBABILITIES)
    assert committed["thinning"]["seeds"] == list(sd.SEEDS)
    assert committed["source"]["sha256"] == SOURCE_SHA256
    combinations = [
        (r["keep_probability"], r["seed"], r["horizon_days"]) for r in committed["results"]
    ]
    assert combinations == [
        (p, seed, spec.horizon_days)
        for p in sd.KEEP_PROBABILITIES
        for seed in sd.SEEDS
        for spec in sf.SPECS
    ]


def test_the_rebuild_from_every_booking_reproduced_every_committed_row(
    committed: dict[str, Any],
) -> None:
    checks = {check["model_version"]: check for check in committed["integrity"]}
    assert list(checks) == [spec.model_version for spec in sf.SPECS]
    for spec in sf.SPECS:
        check = checks[spec.model_version]
        assert check["mismatches"] == 0
        assert check["rebuilt_rows"] == check["committed_rows"] > 0
        assert check["dataset_sha256"] == spec.dataset_sha256


def test_the_record_scored_the_models_the_server_pins(committed: dict[str, Any]) -> None:
    for entry, spec in zip(committed["models"], sf.SPECS, strict=True):
        model = APPROVED_MODELS[spec.horizon_days]
        assert entry["v2"] == {
            "model_version": model.model_version,
            "canonical_model_digest": model.canonical_model_digest,
        }
        assert entry["v1"] == {
            "model_version": spec.predecessor_version,
            "canonical_model_digest": spec.predecessor_digest,
        }


def test_the_summary_is_the_mean_of_the_seeds(committed: dict[str, Any]) -> None:
    assert committed["summary"] == sd._summary(committed["results"])


def test_the_unthinned_scores_are_the_evaluation_records_held_out_scores(
    committed: dict[str, Any],
) -> None:
    """Same models, same rows: at p = 1 the diagnostic must agree with each model's evaluation."""
    for unthinned, spec in zip(committed["unthinned"], sf.SPECS, strict=True):
        held_out = json.loads((spec.model_directory / "evaluation.json").read_text())["held_out"]
        parts = [held_out[name] for name in ("validation", "test")]
        count = sum(part["paired_observations"] for part in parts)
        assert unthinned["paired_observations"] == count
        for method in ("v2", "v1", "baseline"):
            pooled = sum(part[method]["mae"] * part["paired_observations"] for part in parts)
            assert unthinned["mae"][method] == pytest.approx(pooled / count, abs=1e-3), method


# --- reproduction, where the source is present ----------------------------------------------------


@pytest.mark.skipif(
    not sd.DEFAULT_SOURCE.is_file(), reason="the raw source is not committed (ml/README.md)"
)
def test_a_fresh_run_reproduces_the_committed_record(committed: dict[str, Any]) -> None:
    fresh = stamp_content_checksum(sd.run())
    assert content_checksum(fresh) == content_checksum(committed)


# --- the report -----------------------------------------------------------------------------------


def test_the_report_quotes_the_committed_record(committed: dict[str, Any]) -> None:
    report = REPORT.read_text(encoding="utf-8")
    assert committed["generation"]["content_sha256"] in report
    for row in committed["summary"]:
        if row["keep_probability"] in (0.5, 0.05):
            for method in ("v2", "v1", "baseline"):
                assert f"{row['mae'][method]:.2f}" in report, (row["keep_probability"], method)
