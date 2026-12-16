"""CI assertion on the geometry-stress comparison.

The benchmark exists to show one thing: when pair geometry changes (a missed
acquisition, a baseline excursion) and nothing happens on the ground, the
physics-normalized detector keeps its passes and its events while the raw
coherence baseline loses them. Three checks keep that true:

1. v1-physics is perfect on the stressed scene and loses no pass to the guard.
2. v1-physics is no worse than v0 on the clean control scene.
3. v0 still loses passes on the stressed scene. If it ever stops, the scene no
   longer stresses anything and the benchmark has silently become a no-op.

Usage:
    uv run python scripts/assert_geometry_comparison.py \
        benchmarks/synthetic-geometry/reports/comparison.json
"""

from __future__ import annotations

import json
import sys
from pathlib import Path


def main() -> int:
    rows = {row["benchmark"]: row for row in json.loads(Path(sys.argv[1]).read_text())["rows"]}
    failures = []
    stress_v1 = rows["geometry-stress-v1"]
    if stress_v1["event_precision"] != 1.0 or stress_v1["event_recall"] != 1.0:
        failures.append(
            f"v1 on stress: precision {stress_v1['event_precision']}, "
            f"recall {stress_v1['event_recall']} (expected 1.0 / 1.0)"
        )
    both = rows.get("geometry-stress-v1-both")
    if both and (both["event_precision"] != 1.0 or both["event_recall"] != 1.0):
        failures.append(
            f"two-sided v1 on stress: precision {both['event_precision']}, "
            f"recall {both['event_recall']} (reading both directions must not cost the losses)"
        )
    if stress_v1["suppressed_passes"] != 0:
        failures.append(f"v1 lost {stress_v1['suppressed_passes']} pass(es) to the scene guard")
    if rows["geometry-control-v1"]["f1"] < rows["geometry-control-v0"]["f1"]:
        failures.append("v1 is worse than v0 on the clean control scene")
    if not rows["geometry-stress-v0"]["suppressed_passes"]:
        failures.append("v0 lost no passes on the stress scene: the scene no longer stresses")
    for failure in failures:
        print(f"FAIL: {failure}", file=sys.stderr)
    if not failures:
        print("geometry-stress comparison: v1 holds, control intact, stress still bites")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
