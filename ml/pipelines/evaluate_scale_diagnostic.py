"""Run the Stage SF thinning diagnostic and record it.

    PYTHONPATH=backend python -m ml.pipelines.evaluate_scale_diagnostic            # write
    PYTHONPATH=backend python -m ml.pipelines.evaluate_scale_diagnostic --check    # compare only
    PYTHONPATH=backend python -m ml.pipelines.evaluate_scale_diagnostic --source path/to/hotels.csv

Needs the raw source, which is not committed (``ml/README.md`` says where it comes from) and
whose SHA-256 must be the pinned one. Writes ``ml/evaluations/scale_diagnostic_v1.json``.
What it measures, how, and what it does not establish: :mod:`ml.scale_diagnostic`.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from ml.loading import DatasetLoadError
from ml.manifests import content_checksum, serialise, stamp_content_checksum
from ml.scale_diagnostic import DEFAULT_SOURCE, RECORD_PATH, ScaleDiagnosticError, run
from ml.scale_free import ScaleFreeError


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument(
        "--check", action="store_true", help="compare a fresh run with the committed record"
    )
    args = parser.parse_args(argv)
    record = stamp_content_checksum(run(args.source))
    if args.check:
        committed = json.loads(RECORD_PATH.read_text(encoding="utf-8"))
        if content_checksum(committed) != content_checksum(record):
            raise ScaleDiagnosticError(f"{RECORD_PATH.name} differs from a fresh run")
        print(f"{RECORD_PATH.name} reproduces")
        return 0
    RECORD_PATH.write_bytes(serialise(record))
    print(f"wrote ml/evaluations/{RECORD_PATH.name}")
    summary = record["summary"]
    assert isinstance(summary, list)
    for row in summary:
        mae = row["mae"]
        print(
            f"  keep {row['keep_probability']:<5} h{row['horizon_days']:<3} mean actual "
            f"{row['mean_actual_room_nights']:8.2f}  MAE v2 {mae['v2']:7.2f}  v1 {mae['v1']:7.2f}  "
            f"baseline {mae['baseline']:7.2f}"
        )
    return 0


if __name__ == "__main__":  # pragma: no cover - entry point
    try:
        raise SystemExit(main())
    except (ScaleDiagnosticError, ScaleFreeError, DatasetLoadError) as exc:  # pragma: no cover
        print(f"error: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
