"""Can half a tile of labels choose which signals the watch should use?

Section 4.33 found that the fitted decay time ``tau`` lifts the watch by
25 points in Riau and costs 1-3 points where it sees little, and that in
Riau and Oregon ``tau`` alone beats all three signals together. So the
best set of signals differs by forest. This module tests whether labels
for part of a region can choose it, the way section 4.29 chose the
clean-up step.

Each tile is cut into a western and an eastern half. On one half, every
non-empty set of the three signals (12-day coherence, the VH backscatter
drop, and ``tau``, each ranked per growing season against that half's
stable forest) is scored by recall at 1 % false alarms on 2020 clearings,
and the best set is chosen. The choice is then scored on the other half,
again calibrated on its own stable forest, beside the two-signal watch,
all three signals, and the set that would have been best there. Both
directions are run, so each site gives two trials.
"""

from __future__ import annotations

import itertools
import warnings
from typing import Any

import numpy as np

from understory_core.block_bootstrap import point
from understory_core.decay_signal import decay_inputs
from understory_core.public_coherence import Site
from understory_core.season_watch import stable_rank
from understory_core.two_signal_watch import BASELINE, GROWING

SIGNALS = ("coherence", "vh-drop", "tau")
SETS = tuple(
    "+".join(c) for n in range(1, len(SIGNALS) + 1) for c in itertools.combinations(SIGNALS, n)
)
TWO = "coherence+vh-drop"
ALL = "+".join(SIGNALS)


def signal_layers(inputs: dict[str, Any]) -> dict[str, dict[str, np.ndarray]]:
    """Each signal's layer per growing season; higher should mean cleared."""
    vh = inputs["vh"]
    return {
        "coherence": {s: inputs["coherence"][s] for s in GROWING},
        "vh-drop": {s: vh[BASELINE] - vh[s] for s in GROWING},
        "tau": {s: inputs["tau"][s] for s in GROWING},
    }


def set_scores(
    layers: dict[str, dict[str, np.ndarray]], stable: np.ndarray
) -> dict[str, np.ndarray]:
    """The watch score for every set of signals, ranked against ``stable``."""
    ranks = {
        name: [stable_rank(layer, stable) for layer in seasons.values()]
        for name, seasons in layers.items()
    }
    out = {}
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", category=RuntimeWarning)
        for name in SETS:
            stack = [r for signal in name.split("+") for r in ranks[signal]]
            out[name] = np.nanmax(np.stack(stack), axis=0)
    return out


def half_recalls(inputs: dict[str, Any], columns: slice) -> dict[str, float]:
    """Recall at 1 % false alarms of every set of signals on one half of the tile."""
    layers = {
        name: {s: layer[:, columns] for s, layer in seasons.items()}
        for name, seasons in signal_layers(inputs).items()
    }
    stable, cleared = inputs["stable"][:, columns], inputs["cleared"][:, columns]
    estimate = point(set_scores(layers, stable), cleared, stable)
    return {name: estimate[name]["recall at 1 %"] for name in SETS}


def trial(chosen_on: dict[str, float], scored_on: dict[str, float]) -> dict[str, Any]:
    """Pick the best set on one half and score it, and the fixed sets, on the other."""
    pick = max(SETS, key=lambda s: chosen_on[s])
    best = max(SETS, key=lambda s: scored_on[s])
    return {
        "chosen": pick,
        "best here": best,
        "recall, two-signal watch": scored_on[TWO],
        "recall, all three": scored_on[ALL],
        "recall, chosen": scored_on[pick],
        "recall, best here": scored_on[best],
        "chosen minus two-signal": round(scored_on[pick] - scored_on[TWO], 4),
        "chosen minus all three": round(scored_on[pick] - scored_on[ALL], 4),
    }


def site_choice(site: Site) -> dict[str, Any]:
    """Both half-tile trials for one site."""
    inputs = decay_inputs(site)
    if "status" in inputs:
        return inputs
    half = inputs["valid"].shape[1] // 2
    west = half_recalls(inputs, slice(0, half))
    east = half_recalls(inputs, slice(half, None))
    return {
        "site": site.name,
        "west": west,
        "east": east,
        "chosen on west, scored on east": trial(west, east),
        "chosen on east, scored on west": trial(east, west),
    }


def main(argv: list[str] | None = None) -> int:
    """Choose the watch's signals on half a tile and score the choice on the other half."""
    import argparse
    import json
    from pathlib import Path

    from understory_core.miss_anatomy import FALSE_ALARM_RATE
    from understory_core.public_coherence import DETECTION_INTERVAL_DAYS, SITES, SOURCES

    parser = argparse.ArgumentParser(prog="understory-signal-choice", description=main.__doc__)
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    args = parser.parse_args(argv)
    summary = json.loads((args.dir / "summary.json").read_text())
    rows = []
    for row in summary["sites"]:
        result = site_choice(SITES[row["site"]])
        rows.append(result)
        for key in ("chosen on west, scored on east", "chosen on east, scored on west"):
            print(f"{row['site']:20s} {key}: {result.get(key)}", flush=True)
    out = args.dir / "signal-choice.json"
    out.write_text(
        json.dumps(
            {
                "interval_days": DETECTION_INTERVAL_DAYS,
                "false_alarm_rate": FALSE_ALARM_RATE,
                "seasons": list(GROWING),
                "signal sets": list(SETS),
                "split": "western and eastern halves of each tile",
                "sites": rows,
                "sources": SOURCES,
            },
            indent=2,
        )
        + "\n"
    )
    print(f"wrote {out}")
    return 0
