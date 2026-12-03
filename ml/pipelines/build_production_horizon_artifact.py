"""Regenerate a served horizon model for a production image, and refuse anything that is not it.

R2.4. The 14- and 28-day models of Stage 7.14 are served beside the 7-day model since R2.4, so
the production image needs their payloads too. The rule is Stage 6.7's, unchanged, and
:mod:`ml.pipelines.build_production_artifact` explains it at length: this runs **only inside a
disposable Docker build stage**, it refits the model from the committed horizon-matched dataset
and the pinned configuration, and it refuses to let the build continue unless every approved
value recorded in the committed ``ml/models/<model version>/artifact.json`` matches.

What is compared, each fatally:

* the schema, model name, model version, horizon and status;
* the dataset's name, version, feature version and SHA-256 (the committed CSV, checked by
  :func:`ml.horizons.assert_dataset_identity` before any fit, and then against the record);
* the feature columns and their order;
* the estimator configuration and its checksum;
* the training extent: partition rows, fitted rows, held-out rows, first and last date, hotels;
* the claims block, which must be exactly :data:`ml.horizons.CLAIMS` -- all false;
* the probe predictions on the model's own column grid, and the canonical model digest
  recomputed from them.

What it deliberately does NOT require is the payload's byte digest, for the reason Stage 6.7
measured: it moves with the OpenMP thread count of the machine that fits the model. The
canonical model digest is the identity that travels, and it is what the server pins.

``ml/horizons.py`` does not ship in the runtime image. It is imported here, in the disposable
stage, and nowhere on the serving path; the server probes a loaded horizon model through
:func:`ml.artifact.column_probe_predictions`, which does ship.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import numpy
import scipy
import sklearn

from ml.artifact import (
    ARTIFACT_SCHEMA_VERSION,
    PICKLE_PROTOCOL,
    load_artifact_metadata,
)
from ml.horizons import (
    CLAIMS,
    MODEL_NAME,
    STATUS,
    HorizonArtifact,
    HorizonSpec,
    canonical_model_digest,
    model_payload,
    probe_predictions,
    spec_for,
    train_horizon_artifact,
)
from ml.loading import load_processed_dataset
from ml.pipelines.build_production_artifact import (
    IDENTITY_FIELD,
    Checks,
    ProductionArtifactError,
)
from ml.registry import configuration_checksum

#: The horizons this pipeline builds: the served horizon models (R2.4). The 7-day horizon is
#: served by ``demand_baseline_v1`` and built by ``build_production_artifact``.
SERVED_HORIZON_MODELS: tuple[int, ...] = (14, 28)


def _block(metadata: Mapping[str, object], name: str) -> Mapping[str, Any]:
    block = metadata.get(name)
    if not isinstance(block, dict):
        raise ProductionArtifactError(f"the approved metadata has no {name!r} block")
    return block


def verify(spec: HorizonSpec, trained: HorizonArtifact, approved: Mapping[str, object]) -> Checks:
    """Hold the regenerated horizon model against every value its committed record holds."""
    model = _block(approved, "model")
    dataset = _block(approved, "dataset")
    training = _block(approved, "training")
    artifact = _block(approved, "artifact")
    claims = _block(approved, "claims")
    configuration = trained.model.config.as_dict()

    checks = Checks()
    checks.equal("schema version", ARTIFACT_SCHEMA_VERSION, approved.get("schema_version"))
    checks.equal("model name", MODEL_NAME, model.get("model_name"))
    checks.equal("model version", spec.model_version, model.get("model_version"))
    checks.equal("model status", STATUS, model.get("status"))
    checks.equal("forecast horizon", spec.horizon_days, model.get("forecast_horizon_days"))
    checks.equal("dataset name", spec.dataset_name, dataset.get("name"))
    checks.equal("dataset horizon", spec.horizon_days, dataset.get("dataset_horizon_days"))
    checks.equal("dataset sha256", trained.dataset_sha256, dataset.get("dataset_sha256"))
    checks.equal("feature columns", list(trained.feature_columns), dataset.get("feature_columns"))
    checks.equal("estimator configuration", configuration, model.get("estimator_configuration"))
    checks.equal(
        "estimator configuration checksum",
        configuration_checksum(configuration),
        model.get("estimator_configuration_sha256"),
    )
    checks.equal("training partition rows", trained.partition_rows, training.get("partition_rows"))
    checks.equal("training rows fitted", trained.fitted_rows, training.get("training_row_count"))
    checks.equal(
        "rows held out for missing features",
        trained.held_out_for_missing_features,
        training.get("held_out_for_missing_features"),
    )
    checks.equal(
        "training start", trained.training_start.isoformat(), training.get("training_start_date")
    )
    checks.equal(
        "training end", trained.training_end.isoformat(), training.get("training_end_date")
    )
    checks.equal("training hotels", list(trained.training_hotels), training.get("training_hotels"))
    checks.equal("claims", dict(CLAIMS), dict(claims))
    checks.equal(
        "probe predictions", list(probe_predictions(trained)), artifact.get("probe_predictions")
    )
    checks.equal(
        "canonical model digest", canonical_model_digest(trained), artifact.get(IDENTITY_FIELD)
    )
    return checks


def production_metadata(approved: Mapping[str, object], payload: bytes) -> dict[str, Any]:
    """The committed record, with the two environment-scoped facts replaced and one block added.

    Deterministic, as Stage 6.7's is: no wall clock, no path, no hostname, so two builds of one
    commit produce byte-identical metadata. The committed ``generation`` block is carried over:
    it describes the Stage 7.14 build that established the identity.
    """
    metadata = json.loads(json.dumps(approved))  # a deep copy, through data rather than code
    digest = hashlib.sha256(payload).hexdigest()
    metadata["artifact"]["sha256"] = digest
    metadata["artifact"]["bytes"] = len(payload)
    metadata["production_build"] = {
        "note": (
            "Regenerated from the committed horizon-matched dataset inside a disposable Docker "
            "build stage (R2.4). Every value in the model, dataset, training and claims blocks "
            "was verified against the committed Stage 7.14 record, and so were the probe "
            "predictions and the canonical model digest."
        ),
        "identity": IDENTITY_FIELD,
        "identity_value": metadata["artifact"][IDENTITY_FIELD],
        "payload_sha256": digest,
        "payload_sha256_note": (
            "Environment-scoped and deliberately not a requirement: a pickle's bytes move with "
            "the OpenMP thread count of the machine that fits it. The canonical digest is the "
            "identity that travels."
        ),
        "environment": {
            "python": sys.version.split()[0],
            "platform": platform.system(),
            "scikit_learn": sklearn.__version__,
            "numpy": numpy.__version__,
            "scipy": scipy.__version__,
            "pickle_protocol": PICKLE_PROTOCOL,
        },
    }
    return metadata


def build(horizon_days: int, out_dir: Path, approved_metadata_path: Path | None = None) -> int:
    if horizon_days not in SERVED_HORIZON_MODELS:
        raise ProductionArtifactError(
            f"{horizon_days} days is not a served horizon model; expected one of "
            f"{list(SERVED_HORIZON_MODELS)}"
        )
    spec = spec_for(horizon_days)
    approved_path = approved_metadata_path or spec.model_directory / "artifact.json"

    print(f"--- regenerating the approved {spec.model_version} ---------------------------------")
    print(f"  dataset  : {spec.dataset_path.name}")
    print(f"  approved : {approved_path.parent.name}/{approved_path.name}")
    print()

    if not spec.dataset_path.is_file():
        raise ProductionArtifactError(f"the dataset {spec.dataset_path.name} is not present")
    approved = load_artifact_metadata(approved_path)
    dataset = load_processed_dataset(spec.dataset_path)
    trained = train_horizon_artifact(spec, dataset)
    payload = model_payload(trained)

    checks = verify(spec, trained, approved)
    print()
    if checks.failures:
        print(f"--- REFUSED: {len(checks.failures)} approved value(s) did not match ---")
        for failure in checks.failures:
            print(f"  {failure}")
        raise ProductionArtifactError(
            f"the regenerated {spec.model_version} is not the approved model; "
            "no image may be built from it"
        )
    print(f"--- {checks.passed} approved values verified ---")

    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "model.pkl").write_bytes(payload)
    (out_dir / "artifact.json").write_text(
        json.dumps(production_metadata(approved, payload), indent=2, sort_keys=True),
        encoding="utf-8",
    )
    written = json.loads((out_dir / "artifact.json").read_text(encoding="utf-8"))
    on_disk = hashlib.sha256((out_dir / "model.pkl").read_bytes()).hexdigest()
    if written["artifact"]["sha256"] != on_disk:
        raise ProductionArtifactError("the written payload does not match the written metadata")

    print(f"  wrote {out_dir / 'model.pkl'} ({len(payload)} bytes)")
    print(f"  wrote {out_dir / 'artifact.json'}")
    print(f"  identity ({IDENTITY_FIELD}): {written['artifact'][IDENTITY_FIELD]}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--horizon", type=int, required=True, choices=SERVED_HORIZON_MODELS, help="days ahead"
    )
    parser.add_argument("--out", type=Path, required=True, help="directory to write into")
    parser.add_argument("--approved-metadata", type=Path, default=None)
    args = parser.parse_args(argv)
    try:
        return build(args.horizon, args.out, args.approved_metadata)
    except ProductionArtifactError as error:
        print(f"::error::{error}", file=sys.stderr)
        return 1


if __name__ == "__main__":  # pragma: no cover - the container's entry point
    raise SystemExit(main())


__all__ = ["SERVED_HORIZON_MODELS", "build", "main", "production_metadata", "verify"]
