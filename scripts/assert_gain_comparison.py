"""CI assertion on the coherence-gain comparison.

The scene plants clearings that raise coherence above forest at the C-band
estimator floor, at levels measured from real Sentinel-1 data
(results/public-coherence). Three checks:

1. The loss-only statistic finds none of them. If it ever does, the scene no
   longer plants a gain and the benchmark has become a no-op.
2. The two-sided statistic finds at least two of the three, with no false
   positive: the one-pass dry spell must not become an event.
3. Its precision is 1.0.

The clearing planted at 0.20 sits at about 2.5 sigma and is expected to be
missed at the 3-sigma threshold; that miss is recorded, not tuned away.

Usage:
    uv run python scripts/assert_gain_comparison.py \
        benchmarks/synthetic-gain/reports/comparison.json
"""

from __future__ import annotations

import json
import sys
from pathlib import Path


def main() -> int:
    rows = {row["benchmark"]: row for row in json.loads(Path(sys.argv[1]).read_text())["rows"]}
    failures = []
    loss, both = rows["gain-loss"], rows["gain-both"]
    if loss["event_recall"] != 0.0:
        failures.append(f"loss-only found clearings (recall {loss['event_recall']}): no gain left")
    if both["event_recall"] < 0.66:
        failures.append(f"two-sided recall {both['event_recall']} (expected at least 2 of 3)")
    if both["event_precision"] != 1.0 or both["false_positives"]:
        failures.append(
            f"two-sided precision {both['event_precision']}, "
            f"{both['false_positives']} false positive(s)"
        )
    for failure in failures:
        print(f"FAIL: {failure}", file=sys.stderr)
    if not failures:
        print("coherence-gain comparison: loss-only blind, two-sided sees the clearings")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
