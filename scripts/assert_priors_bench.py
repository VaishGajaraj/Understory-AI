"""CI gate for the priors benchmark.

The slow-forest scene decorrelates with tau = 40 days, against the built-in
prior of 18, and holds 12- to 48-day pairs. Three things must stay true:

1. `understory-priors fit` recovers tau within 10%, the ceiling within 0.05
   and a small positive environmental term, fits tau (not just the ceiling),
   and passes gate 4.
2. v1-physics with the fitted priors finds more of the planted clearings than
   with the built-in priors, with no more false alarms.
3. The fitted run's report names the prior set it used.

Usage:
    uv run python scripts/assert_priors_bench.py benchmarks/synthetic-priors
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

from understory_core.priors import load_priors

TRUE_TAU_DAYS = 40.0
TRUE_CEILING = round(0.55 * math.exp(12 / TRUE_TAU_DAYS), 4)


def main() -> None:
    bench = Path(sys.argv[1])
    priors = load_priors(bench / "data" / "fitted-priors.yaml")
    forest = priors.classes["tree-cover"]
    fit = next(f for f in priors.fits if f.land_cover_class == "tree-cover")
    rows = {
        r["benchmark"]: r
        for r in json.loads((bench / "reports" / "comparison.json").read_text())["rows"]
    }
    builtin, fitted = rows["priors-v1-builtin"], rows["priors-v1-fitted"]
    report = json.loads((bench / "reports" / "v1-fitted.json").read_text())

    failures = []
    if abs(forest.tau_days - TRUE_TAU_DAYS) > 0.1 * TRUE_TAU_DAYS or not fit.tau_fitted:
        failures.append(
            f"tau {forest.tau_days} d (fitted: {fit.tau_fitted}); truth {TRUE_TAU_DAYS}"
        )
    if abs(forest.ceiling - TRUE_CEILING) > 0.05:
        failures.append(f"ceiling {forest.ceiling}; truth {TRUE_CEILING}")
    if not priors.environmental_sigma or not 0.005 <= priors.environmental_sigma <= 0.04:
        failures.append(f"environmental sigma {priors.environmental_sigma}; truth about 0.02")
    if priors.gate4 != "PASS":
        failures.append(f"gate 4 {priors.gate4} on a forest well above the floor")
    if fitted["event_recall"] <= builtin["event_recall"]:
        failures.append(
            f"fitted recall {fitted['event_recall']} not above built-in {builtin['event_recall']}"
        )
    if fitted["false_positives"] > builtin["false_positives"]:
        failures.append("fitted priors raised more false alarms than the built-in ones")
    if report["diagnostics"]["priors_version"] != priors.version:
        failures.append("the fitted run's report does not name its prior set")

    if failures:
        raise SystemExit("priors gate failed:\n- " + "\n- ".join(failures))
    print(
        f"priors gate: tau {forest.tau_days} d (truth {TRUE_TAU_DAYS}); "
        f"recall {builtin['event_recall']} -> {fitted['event_recall']} with fitted priors"
    )


if __name__ == "__main__":
    main()
