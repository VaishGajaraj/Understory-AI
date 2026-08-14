"""CI assertion on the toy benchmark report.

The toy stack is constructed so a correct v0 detector scores perfectly:
the persistent road is found, the transient rain blob is filtered. Any drop
below perfection on synthetic data is a regression, not a tuning question.

Usage: uv run python scripts/assert_toy_report.py benchmarks/toy/reports/toy.json
"""

from __future__ import annotations

import json
import sys
from pathlib import Path


def main() -> int:
    report = json.loads(Path(sys.argv[1]).read_text())
    failures = []
    if report["event_precision"] != 1.0:
        failures.append(f"precision {report['event_precision']} != 1.0")
    if report["event_recall"] != 1.0:
        failures.append(f"recall {report['event_recall']} != 1.0")
    if report["false_positives"] != 0:
        failures.append(f"{report['false_positives']} false positives (rain blob leaked through?)")
    run = report.get("run", {})
    if run.get("report_schema_version") != "2":
        failures.append("missing report schema version 2")
    # Schema 2: a coherence product that cannot say how it was looked, flown,
    # and geocoded cannot be interpreted (docs/PROVENANCE.md). The toy stack is
    # synthetic and carries no ephemeris, so the fields must be *present* and
    # honestly null rather than absent or invented.
    provenance = run.get("stack", {}).get("provenance")
    if provenance is None:
        failures.append("missing radiometric/geometric provenance block")
    else:
        for field in ("looks_nominal", "looks_effective", "pair_geometry", "dem_ids"):
            if field not in provenance:
                failures.append(f"provenance missing {field}")
        if provenance.get("looks_effective") is not None and not provenance.get(
            "looks_effective_method"
        ):
            failures.append("looks_effective reported without the method that produced it")
        if provenance.get("looks_effective") is None and not provenance.get(
            "looks_effective_reason"
        ):
            failures.append("looks_effective is null without a reason")
    if len(run.get("config_sha256", "")) != 64:
        failures.append("missing SHA-256 configuration identity")
    if run.get("application") != "forest-disturbance":
        failures.append("missing application identity")

    if failures:
        print("toy benchmark regression:", "; ".join(failures), file=sys.stderr)
        return 1
    print(
        f"toy benchmark ok: precision {report['event_precision']}, "
        f"recall {report['event_recall']}, "
        f"latency {report['median_detection_latency_days']} days"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
