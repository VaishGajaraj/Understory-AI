"""Does section 4.73's result depend on the choices made in labelling?

Section 4.73 of the whitepaper scored the watch on Sentinel-2 scene-class
labels from 2020 and found its precision 15-82 points below its Hansen
precision. Two choices went into those labels: the quiet months (those
where at most 5 % of land looks on forest the watch never alerted on read
not vegetated) and the majority rule (at least half of the second half's
looks not vegetated). This module reruns the scoring with the threshold
at 2 %, 5 %, 10 % and with every month kept, and with a strict rule (every
second-half look not vegetated) beside the majority rule, on the same
real data, and reports the gap between optical and Hansen precision for
each.

Prediction, committed before the run: under every one of the eight
settings, at every site where at least 30 alerts carry an optical label
of each kind, the optical precision is more than 10 points below the
Hansen precision.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from understory_core.public_coherence import Site

THRESHOLDS = (0.02, 0.05, 0.10, 1.0)  # largest not-vegetated share for a quiet month; 1.0 = all
RULES = ("majority", "strict")


def months_at(noise: list[float | None], threshold: float) -> list[int]:
    """Months (0-11) whose noise is known and at most ``threshold``."""
    return [m for m, share in enumerate(noise) if share is not None and share <= threshold]


def labels(
    bare: np.ndarray, vegetated: np.ndarray, months: list[int], forest: np.ndarray, rule: str
) -> tuple[np.ndarray, np.ndarray]:
    """Optical clearing and stable forest under ``rule`` ("majority" or "strict")."""
    first = [m for m in months if m < 6]
    second = [m for m in months if m >= 6]
    if not first or not second:
        empty = np.zeros(forest.shape, bool)
        return empty, empty
    b1, v1 = bare[first].sum(axis=0, dtype=np.int32), vegetated[first].sum(axis=0, dtype=np.int32)
    b2, v2 = bare[second].sum(axis=0, dtype=np.int32), vegetated[second].sum(axis=0, dtype=np.int32)
    green_before = (b1 + v1 >= 1) & (v1 > b1)
    cleared = (b2 >= v2) if rule == "majority" else (v2 == 0)
    clearing = forest & green_before & (b2 + v2 >= 2) & cleared
    stable = forest & green_before & (b2 + v2 >= 1) & (v2 > b2)
    return clearing, stable


def site_sensitivity(site: Site) -> dict[str, Any]:
    """Optical and Hansen precision under every threshold and rule, at one site."""
    from understory_core.confirm_watch import first_flag_season
    from understory_core.optical_labels import scores
    from understory_core.s2_cloud import site_scene
    from understory_core.season_window import month_shares
    from understory_core.two_signal_sequential import site_signals

    data = site_signals(site)
    if "status" in data:
        return data
    forest, stable, cleared = data["forest"], data["stable"], data["cleared"]
    alerts = np.where(forest, first_flag_season(data["signals"], forest), -1) >= 0
    scene = site_scene(site)
    noise = month_shares(scene["bare"], scene["vegetated"], forest & ~alerts)
    hansen = scores(alerts, cleared, stable)["precision"]
    rows = []
    for threshold in THRESHOLDS:
        months = months_at(noise, threshold)
        for rule in RULES:
            clearing, steady = labels(scene["bare"], scene["vegetated"], months, forest, rule)
            optical = scores(alerts, clearing, steady)
            p = optical["precision"]
            rows.append(
                {
                    "threshold": threshold,
                    "rule": rule,
                    "months": len(months),
                    "optical precision": p,
                    "gap, points": round(100 * (hansen - p), 1)
                    if p is not None and hansen is not None
                    else None,
                    "alerts on optical clearing": optical["alerts on clearing"],
                }
            )
    return {"site": site.name, "Hansen precision": hansen, "settings": rows}


def main(argv: list[str] | None = None) -> int:
    """Rerun section 4.73's scoring under other month thresholds and clearing rules."""
    import argparse
    import json
    from pathlib import Path

    from understory_core.public_coherence import SITES, SOURCES
    from understory_core.s2_cloud import SOURCE

    parser = argparse.ArgumentParser(
        prog="understory-optical-label-sensitivity", description=main.__doc__
    )
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    args = parser.parse_args(argv)
    order = [s["site"] for s in json.loads((args.dir / "summary.json").read_text())["sites"]]
    rows = []
    for name in order:
        result = site_sensitivity(SITES[name])
        rows.append(result)
        print(f"{name:20s} {json.dumps(result)}", flush=True)
    out = args.dir / "optical-label-sensitivity.json"
    out.write_text(
        json.dumps(
            {
                "watch": "cleaned two-signal season watch, 1 % yearly budget (section 4.19)",
                "threshold": "largest not-vegetated share of land looks on forest the watch "
                "never alerted on for a month to be kept (1.0 keeps every month with 200 looks)",
                "rules": {
                    "majority": "at least half of at least two second-half looks not vegetated",
                    "strict": "every one of at least two second-half looks not vegetated",
                },
                "sites": rows,
                "sources": {**SOURCES, "cloud": SOURCE},
            },
            indent=2,
        )
        + "\n"
    )
    print(f"wrote {out}")
    return 0
