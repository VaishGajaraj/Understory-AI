"""CI gate for the reference-replay benchmark.

The synthetic DIST-ALERT-S1 archive is written with known answers, so the
replay must score exactly TP 2, FP 1, FN 1. Any drift means the reader, the
tile merge, the latest-granule rule or the harness wiring changed meaning.

Usage:
    uv run python scripts/assert_reference_comparison.py \\
        benchmarks/synthetic-reference/reports/comparison.json
"""

from __future__ import annotations

import json
import sys
from pathlib import Path


def main() -> None:
    rows = {r["benchmark"]: r for r in json.loads(Path(sys.argv[1]).read_text())["rows"]}
    replay = rows["reference-opera-s1"]
    expected = {"false_positives": 1, "false_negatives": 1, "event_recall": 0.667}
    got = {k: replay[k] for k in expected}
    if got != expected:
        raise SystemExit(f"reference replay drifted: expected {expected}, got {got}")
    if rows["reference-v1"]["event_recall"] != 1.0:
        raise SystemExit("v1-physics no longer recovers the control scene")
    print("reference replay: known answers reproduced (TP 2, FP 1, FN 1)")


if __name__ == "__main__":
    main()
