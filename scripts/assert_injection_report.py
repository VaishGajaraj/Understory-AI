"""CI gate for the injection benchmark.

Checks facts about the detectors that should hold whatever the random draw,
so a change that alters what the detectors can see fails loudly:

1. v1-physics reliably finds a full-fill persistent blob clearing of some
   size in the grid (a minimum detectable area exists).
2. With two-pass persistence, a clearing that decorrelates for one pair and
   then recovers as bare ground is almost never found (recall at most 0.1:
   only a noise anomaly on the neighbouring pass rescues it), while
   v1-physics at one-pass persistence finds most of them.
3. Loosening v1-physics to one-pass persistence and a 6-pixel cluster
   finds more implants than the reference setting.
4. The reference settings raise no background detections on the quiet stack.

Usage:
    uv run python scripts/assert_injection_report.py \\
        benchmarks/synthetic-injection/reports/injection.json
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

REFERENCE = "anomaly_sigma=3"
LOOSE = "min_cluster_pixels=6, min_persistence_pairs=1"


def recovering_recall(outcomes: list[dict]) -> dict[tuple[str, str], float]:
    """Recall on full-fill drop-recover implants, per detector and setting."""
    hits: dict[tuple[str, str], list[bool]] = {}
    for o in outcomes:
        if o["recovery"] == "drop-recover" and o["fill"] == 1.0:
            hits.setdefault((o["detector"], o["setting"]), []).append(o["detected"])
    return {k: round(sum(v) / len(v), 3) for k, v in hits.items()}


def main() -> None:
    report = json.loads(Path(sys.argv[1]).read_text())
    failures: list[str] = []

    v1_blob = [
        r
        for r in report["min_detectable_area"]
        if r["detector"] == "v1-physics"
        and r["setting"] == REFERENCE
        and r["shape"] == "blob"
        and r["fill"] == 1.0
        and r["recovery"] == "persistent"
    ]
    if not v1_blob or v1_blob[0]["min_area_ha"] is None:
        failures.append("v1-physics has no minimum detectable area for full-fill persistent blobs")

    for (detector, setting), recall in recovering_recall(report["outcomes"]).items():
        one_pass = "min_persistence_pairs=1" in setting
        if not one_pass and recall > 0.1:
            failures.append(f"{detector} {setting}: one-pair clearings found at recall {recall}")
        if one_pass and detector == "v1-physics" and recall < 0.5:
            failures.append(f"v1-physics one-pass recall on one-pair clearings fell to {recall}")

    sweep = {(r["detector"], r["setting"]): r for r in report["threshold_sweep"]}
    reference, loose = sweep[("v1-physics", REFERENCE)], sweep[("v1-physics", LOOSE)]
    if loose["implant_recall"] <= reference["implant_recall"]:
        failures.append("loosening v1-physics did not raise implant recall")
    for detector in ("v0-filters", "v1-physics"):
        if sweep[(detector, REFERENCE)]["background_per_100km2_per_pass"] != 0:
            failures.append(f"{detector} raises background detections on the quiet stack")

    if failures:
        raise SystemExit("injection gate failed:\n- " + "\n- ".join(failures))
    print(
        f"injection gate: v1 blob minimum {v1_blob[0]['min_area_ha']} ha; "
        f"recall {reference['implant_recall']} -> {loose['implant_recall']} when loosened"
    )


if __name__ == "__main__":
    main()
