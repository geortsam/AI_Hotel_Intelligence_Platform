"""Stage SF: the committed records of the three scale-free models reproduce, and say what they must.

Each model's ``artifact.json`` and ``evaluation.json`` are re-derived here from the committed
datasets and must come back with the same content checksums -- every variant's backtest, the
held-out comparison, the refitted v1 predecessor, the scale checks -- which is what makes the
numbers in ``docs/ml-scale-free-models.md`` reproducible rather than merely recorded. The server's
pinned identities are held against the records, and the selection rule against the variants'
recorded errors.
"""

from __future__ import annotations

import json
from functools import cache
from typing import Any

import pytest

from app.ml.serving import APPROVED_MODELS, SCALE_FREE_CLAIMS
from ml import scale_free as sf
from ml.loading import REPOSITORY_ROOT
from ml.manifests import content_checksum
from ml.pipelines import build_scale_free_models as pipeline

REPORT = REPOSITORY_ROOT / "docs" / "ml-scale-free-models.md"


def spec_id(spec: sf.ScaleFreeSpec) -> str:
    return spec.model_version


def committed(spec: sf.ScaleFreeSpec, name: str) -> dict[str, Any]:
    loaded: dict[str, Any] = json.loads((spec.model_directory / name).read_text(encoding="utf-8"))
    return loaded


@cache
def measured(spec: sf.ScaleFreeSpec) -> dict[str, object]:
    return pipeline.measure(spec)


# --- the protocol ---------------------------------------------------------------------------------


def test_the_protocol_hashes_to_its_pinned_checksum() -> None:
    assert sf.protocol_digest() == sf.PROTOCOL_SHA256
    sf.assert_protocol_pinned()


def test_every_claim_is_false_and_the_server_expects_exactly_these() -> None:
    assert dict(sf.CLAIMS) == dict(SCALE_FREE_CLAIMS)
    assert not any(sf.CLAIMS.values())
    assert "small_hotel_accuracy_established" in sf.CLAIMS


def test_the_three_served_horizons_are_the_three_specs() -> None:
    assert [spec.horizon_days for spec in sf.SPECS] == sorted(APPROVED_MODELS)


def test_the_selection_rule_takes_the_lowest_error_and_ties_go_to_the_earlier() -> None:
    assert sf.selected_variant([("a", 2.0), ("b", 1.0), ("c", 1.5)]) == "b"
    assert sf.selected_variant([("a", 1.0), ("b", 1.0)]) == "a"
    assert sf.selected_variant([("a", 3.0), ("b", 1.0), ("c", 1.0)]) == "b"
    with pytest.raises(sf.ScaleFreeError):
        sf.selected_variant([])


@pytest.mark.parametrize("spec", sf.SPECS, ids=spec_id)
def test_each_spec_serves_one_of_its_recorded_variants(spec: sf.ScaleFreeSpec) -> None:
    labels = [label for label, _ in spec.variants]
    assert len(set(labels)) == len(labels)
    assert [config for _, config in spec.variants].count(spec.served) == 1


# --- the committed records ------------------------------------------------------------------------


@pytest.mark.parametrize("spec", sf.SPECS, ids=spec_id)
@pytest.mark.parametrize("name", ["evaluation.json", "artifact.json"])
def test_each_record_carries_its_own_content_checksum(spec: sf.ScaleFreeSpec, name: str) -> None:
    record = committed(spec, name)
    assert record["generation"]["content_sha256"] == content_checksum(record)


@pytest.mark.parametrize("spec", sf.SPECS, ids=spec_id)
def test_the_server_pins_exactly_the_recorded_identity(spec: sf.ScaleFreeSpec) -> None:
    model = APPROVED_MODELS[spec.horizon_days]
    record = committed(spec, "artifact.json")

    assert model.model_version == spec.model_version == record["model"]["model_version"]
    assert model.model_name == record["model"]["model_name"]
    assert model.canonical_model_digest == record["artifact"]["canonical_model_digest"]
    assert model.dataset_sha256 == record["dataset"]["dataset_sha256"] == spec.dataset_sha256
    assert list(model.feature_columns) == record["dataset"]["feature_columns"]
    assert model.forecast_horizon_days == record["model"]["forecast_horizon_days"]
    assert dict(model.expected_claims) == record["claims"]
    assert record["model"]["replaces"] == spec.predecessor_version


@pytest.mark.parametrize("spec", sf.SPECS, ids=spec_id)
def test_the_evaluation_names_the_artifact_it_describes(spec: sf.ScaleFreeSpec) -> None:
    artifact = committed(spec, "artifact.json")
    evaluation = committed(spec, "evaluation.json")

    assert artifact["protocol"]["evaluation_record_sha256"] == content_checksum(evaluation)
    assert (
        evaluation["model"]["canonical_model_digest"]
        == (artifact["artifact"]["canonical_model_digest"])
    )
    assert evaluation["predecessor"]["canonical_model_digest"] == spec.predecessor_digest
    assert evaluation["protocol_sha256"] == sf.PROTOCOL_SHA256


@pytest.mark.parametrize("spec", sf.SPECS, ids=spec_id)
def test_the_recorded_selection_is_the_rule_applied_to_the_recorded_errors(
    spec: sf.ScaleFreeSpec,
) -> None:
    selection = committed(spec, "evaluation.json")["selection"]
    scores = [(v["label"], v["backtest"]["learned"]["mae"]) for v in selection["variants"]]

    assert [label for label, _ in scores] == [label for label, _ in spec.variants]
    assert sf.selected_variant(scores) == selection["selected"]
    served = [v for v in selection["variants"] if v["served"]]
    assert [v["label"] for v in served] == [selection["selected"]]
    assert served[0]["configuration"] == spec.served.as_dict()


@pytest.mark.parametrize("spec", sf.SPECS, ids=spec_id)
def test_the_recorded_model_is_scale_equivariant(spec: sf.ScaleFreeSpec) -> None:
    equivariance = committed(spec, "evaluation.json")["scale"]["equivariance"]

    assert [check["exact"] for check in equivariance["factors"]] == [True] * len(
        sf.EQUIVARIANCE_FACTORS
    )
    assert equivariance["empty_history_forecasts_zero"] is True
    assert equivariance["never_negative_on_grid"] is True


@pytest.mark.parametrize("spec", sf.SPECS, ids=spec_id)
def test_the_probe_shows_v1_flat_and_v2_proportionate_on_small_histories(
    spec: sf.ScaleFreeSpec,
) -> None:
    """The defect and the fix, as the record holds them: v1 answers the same number for every
    small history; v2 answers zero for nothing and grows with the history."""
    for day in committed(spec, "evaluation.json")["scale"]["small_history_probe"]["dates"]:
        forecasts = {f["level_room_nights"]: f for f in day["forecasts"]}
        small = [forecasts[level] for level in (1, 3, 5, 10, 15)]
        assert len({f["v1"] for f in small}) == 1
        assert small[0]["v1"] > 30
        assert forecasts[0]["v2"] == 0.0
        v2 = [f["v2"] for f in small]
        assert v2 == sorted(v2) and len(set(v2)) == len(v2)


# --- reproduction ---------------------------------------------------------------------------------


@pytest.mark.parametrize("spec", sf.SPECS, ids=spec_id)
@pytest.mark.parametrize("name", ["evaluation.json", "artifact.json"])
def test_a_fresh_measurement_reproduces_the_committed_record(
    spec: sf.ScaleFreeSpec, name: str
) -> None:
    fresh = measured(spec)[name]
    assert isinstance(fresh, dict)
    record = committed(spec, name)
    if name == "artifact.json":
        # Pickle bytes move with the toolchain; the canonical digest is the identity.
        assert pipeline._differs_only_in_payload(record, fresh)
    else:
        assert content_checksum(fresh) == content_checksum(record)


# --- the report -----------------------------------------------------------------------------------


def test_the_report_quotes_the_committed_records() -> None:
    report = REPORT.read_text(encoding="utf-8")
    assert sf.PROTOCOL_SHA256 in report
    for spec in sf.SPECS:
        evaluation = committed(spec, "evaluation.json")
        assert spec.model_version in report
        assert evaluation["model"]["canonical_model_digest"] in report
        pooled = evaluation["backtest"]["pooled"]
        for method in ("v2", "v1", "baseline"):
            assert f"{pooled[method]['mae']:.3f}" in report, (spec.model_version, method)
