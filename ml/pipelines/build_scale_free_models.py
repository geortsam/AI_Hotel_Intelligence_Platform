"""Measure and fit the three scale-free (v2) demand models -- Stage SF.

    PYTHONPATH=backend python -m ml.pipelines.build_scale_free_models           # write records
    PYTHONPATH=backend python -m ml.pipelines.build_scale_free_models --check   # compare only

For each served horizon, in order (7, 14, 28): refuse to start unless ``scale_free_v1`` still
hashes to its pinned checksum; load the committed dataset and verify it against its manifest and
digest; measure every recorded variant on the rolling-origin backtest and on the held-out
partitions; apply the selection rule and refuse if it does not pick the served configuration;
run the chosen backtest a second time and refuse if any forecast differs; refit the v1 model and
refuse unless its canonical digest is the approved one; compare the three methods on the same
rows; fit v2 once on the declared training partition; check that it is scale-equivariant.

Two records are written to ``ml/models/<v2 version>/``: ``evaluation.json`` and
``artifact.json``. ``model.pkl`` is written beside them for local use and is ignored by git: it is
never committed, and the production image regenerates its own
(``ml/pipelines/build_production_scale_free_artifact.py``).

The v1 records are not touched. They stay where they are, as the record of the models that were
served before this stage.
"""

from __future__ import annotations

import argparse
import json
import sys

from ml.loading import DatasetLoadError
from ml.manifests import content_checksum, serialise, stamp_content_checksum
from ml.scale_free import (
    SPECS,
    ScaleFreeError,
    ScaleFreeSpec,
    artifact_record,
    assert_protocol_pinned,
    load_spec_dataset,
    model_payload,
    run_spec,
)

RECORDS = ("evaluation.json", "artifact.json")


def measure(spec: ScaleFreeSpec) -> dict[str, object]:
    """Both records for one horizon, stamped, plus the payload under the key ``model.pkl``."""
    dataset = load_spec_dataset(spec)
    run = run_spec(spec, dataset)
    payload = model_payload(run.artifact)
    evaluation = stamp_content_checksum(run.evaluation)
    artifact = stamp_content_checksum(
        artifact_record(
            run.artifact, payload=payload, evaluation_sha256=content_checksum(evaluation)
        )
    )
    return {"evaluation.json": evaluation, "artifact.json": artifact, "model.pkl": payload}


def _differs_only_in_payload(committed: dict[str, object], fresh: dict[str, object]) -> bool:
    """Pickle bytes are a property of the toolchain, not of the model. The canonical digest is."""

    def without_payload(record: dict[str, object]) -> dict[str, object]:
        block = dict(record.get("artifact", {}))  # type: ignore[call-overload]
        block.pop("sha256", None)
        block.pop("bytes", None)
        return {**record, "artifact": block}

    return content_checksum(without_payload(committed)) == content_checksum(without_payload(fresh))


def _summary(spec: ScaleFreeSpec, evaluation: dict[str, object]) -> str:
    backtest = evaluation["backtest"]
    held_out = evaluation["held_out"]
    assert isinstance(backtest, dict) and isinstance(held_out, dict)
    pooled = backtest["pooled"]
    assert isinstance(pooled, dict)

    def mae(block: dict[str, object], name: str) -> object:
        inner = block[name]
        assert isinstance(inner, dict)
        return inner["mae"]

    parts = [
        f"{spec.model_version} ({spec.horizon_days} days): backtest MAE v2 {mae(pooled, 'v2')} | "
        f"v1 {mae(pooled, 'v1')} | {spec.baseline_method} {mae(pooled, 'baseline')} "
        f"({pooled['paired_observations']} paired)"
    ]
    for partition in ("validation", "test"):
        block = held_out[partition]
        assert isinstance(block, dict)
        parts.append(
            f"  {partition}: v2 {mae(block, 'v2')} | v1 {mae(block, 'v1')} | "
            f"baseline {mae(block, 'baseline')}"
        )
    return "\n".join(parts)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check",
        action="store_true",
        help="re-measure every model and compare content checksums with the committed records",
    )
    parser.add_argument(
        "--horizon", type=int, choices=[spec.horizon_days for spec in SPECS], default=None
    )
    args = parser.parse_args(argv)
    assert_protocol_pinned()
    for spec in SPECS:
        if args.horizon is not None and spec.horizon_days != args.horizon:
            continue
        records = measure(spec)
        directory = spec.model_directory
        if args.check:
            for name in RECORDS:
                committed = json.loads((directory / name).read_text(encoding="utf-8"))
                fresh = records[name]
                assert isinstance(fresh, dict)
                if content_checksum(committed) != content_checksum(fresh):
                    if name == "artifact.json" and _differs_only_in_payload(committed, fresh):
                        continue
                    raise ScaleFreeError(f"{directory / name} differs from a fresh measurement")
            print(f"{spec.model_version}: every record reproduces")
            continue
        directory.mkdir(parents=True, exist_ok=True)
        for name in RECORDS:
            record = records[name]
            assert isinstance(record, dict)
            (directory / name).write_bytes(serialise(record))
        payload = records["model.pkl"]
        assert isinstance(payload, bytes)
        (directory / "model.pkl").write_bytes(payload)
        evaluation = records["evaluation.json"]
        assert isinstance(evaluation, dict)
        print(_summary(spec, evaluation))
    return 0


if __name__ == "__main__":  # pragma: no cover - entry point
    try:
        raise SystemExit(main())
    except (ScaleFreeError, DatasetLoadError) as exc:  # pragma: no cover
        print(f"error: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
