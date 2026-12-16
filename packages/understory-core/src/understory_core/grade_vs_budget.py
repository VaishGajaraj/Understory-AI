"""Does the decay grade add anything beyond sending fewer alerts?

Section 4.59 graded the section 4.19 watch's alerts by the coherence data
set's fitted decay time ``tau`` and found the high-tau half far more often
real at most tiles. Section 4.63 then found that sending fewer alerts, by
cutting the yearly budget, raises their real share on its own. Keeping
only the high-grade half also sends half as many alerts, so the grade's
gain may be mostly that.

This module puts the two side by side at every tile: the high-grade half
of the 1 % watch's alerts, against the whole-forest watch with its budget
cut so it sends about as many alerts. Both use no 2020 labels.

Prediction, committed before the run: at the tiles where the grade
worked in sections 4.59 to 4.61 (the high grade at least 15 points above
the low), the high grade's real share beats the cut budget's by at least
5 points at most of them; where the grade failed, it does not.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from understory_core.public_coherence import Site
from understory_core.sequential_calibration import YEAR_RATE


def scores(
    flags: np.ndarray, forest: np.ndarray, stable: np.ndarray, cleared: np.ndarray
) -> dict[str, Any]:
    """Alerts sent, share of all 2020 clearing found, and share of alerts that are real."""
    hits = int((flags & cleared).sum())
    false = int((flags & stable).sum())
    return {
        "alerts": int(flags.sum()),
        "share of 2020 clearing found": round(hits / max(1, int((forest & cleared).sum())), 4),
        "real share": round(hits / (hits + false), 4) if hits + false else None,
    }


def high_grade(tau_at_alerts: np.ndarray, alerts: np.ndarray) -> np.ndarray:
    """Alerts whose ``tau`` is at or above the median of the tile's alerts."""
    known = alerts & np.isfinite(tau_at_alerts)
    if not known.any():
        return np.zeros(alerts.shape, bool)
    return known & (tau_at_alerts >= float(np.median(tau_at_alerts[known])))


def site_grade_vs_budget(site: Site) -> dict[str, Any]:
    """The full watch, its high-grade half, and a cut budget sending as many alerts."""
    from understory_core.confirm_watch import first_flag_season
    from understory_core.decay_grade import alert_season_values
    from understory_core.public_coherence import read_gssic
    from understory_core.two_signal_sequential import sequential_flags, site_signals
    from understory_core.two_signal_watch import GROWING

    inputs = site_signals(site)
    if "status" in inputs:
        return inputs
    forest, stable, cleared = inputs["forest"], inputs["stable"], inputs["cleared"]
    first = first_flag_season(inputs["signals"], forest)
    alerts = first >= 0
    if not alerts.any():
        return {"site": site.name, "status": "no alerts"}
    tau = alert_season_values(first, [read_gssic(site, s, "tau", "vv") for s in GROWING])
    high = high_grade(tau, alerts)
    rate = YEAR_RATE * float(high.sum()) / float(alerts.sum())
    cut = sequential_flags(inputs["signals"], forest, rate=rate)["both cleaned-watch"]
    return {
        "site": site.name,
        "full watch, 1 %": scores(alerts, forest, stable, cleared),
        "high grade only": scores(high, forest, stable, cleared),
        "cut budget, as many alerts": {
            "yearly budget": round(rate, 5),
            **scores(cut, forest, stable, cleared),
        },
    }


def main(argv: list[str] | None = None) -> int:
    """Compare the decay grade with a cut budget at every tile."""
    import argparse
    import json
    from pathlib import Path

    from understory_core.decay_grade_new_sites import NEW_SITES as FIRST
    from understory_core.public_coherence import SITES, SOURCES
    from understory_core.watch_new_sites import NEW_SITES as SECOND

    parser = argparse.ArgumentParser(prog="understory-grade-vs-budget", description=main.__doc__)
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    parser.add_argument(
        "--sites", nargs="*", help="run only these sites and keep the others from the last run"
    )
    args = parser.parse_args(argv)
    order = [s["site"] for s in json.loads((args.dir / "summary.json").read_text())["sites"]]
    tiles = {**{n: SITES[n] for n in order}, **FIRST, **SECOND}
    out = args.dir / "grade-vs-budget.json"
    kept = {}
    if args.sites and out.exists():
        kept = {s["site"]: s for s in json.loads(out.read_text())["sites"]}
    rows = []
    for name, site in tiles.items():
        if args.sites and name not in args.sites:
            if name in kept:
                rows.append(kept[name])
            continue
        result = site_grade_vs_budget(site)
        rows.append(result)
        print(f"{name:20s} {json.dumps(result)}", flush=True)
    out.write_text(
        json.dumps(
            {
                "watch": "cleaned two-signal season watch, 1 % yearly budget (section 4.19)",
                "grade": "high when the alert's GSSIC tau (VV, season it was raised) is at or "
                "above the median of the tile's alerts (section 4.59)",
                "cut budget": "the same watch with its yearly budget scaled by the high grade's "
                "share of alerts",
                "sites": rows,
                "sources": SOURCES,
            },
            indent=2,
        )
        + "\n"
    )
    print(f"wrote {out}")
    return 0
