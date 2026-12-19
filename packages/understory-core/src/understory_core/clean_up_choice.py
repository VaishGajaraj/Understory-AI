"""Can half a tile of labels pick the clean-up step for the other half?

Sections 4.24 and 4.28 found two clean-up steps for the watch's alerts,
each helping at some sites and hurting at others: a minimum patch of four
touching cells, and a one-cell ring of looser alerts around each alert.
Both sections end by advising a check on a little labelled data before
using either. This module tests that advice.

Each site's tile is cut into a western and an eastern half. On one half,
with the Hansen labels, each step (none, the patch filter, the ring) is
scored by the share of 2020 loss area it flags at 1 % false alarms on
that half's stable forest, and the best is chosen. The choice is then
scored on the other half, again calibrated on that half's own stable
forest, and compared with doing nothing and with the step that would
have been best there. Both directions are run, so each site gives two
trials.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from understory_core.alert_anatomy import site_inputs
from understory_core.grow_alerts import grow, seed_for_rate
from understory_core.loss_area import area_found
from understory_core.miss_anatomy import FALSE_ALARM_RATE, WATCH
from understory_core.patch_filter import keep_groups, threshold_for_rate
from understory_core.public_coherence import DETECTION_INTERVAL_DAYS, Site
from understory_core.thresholds import calibrate
from understory_core.thresholds import flag as tie_flag

STEPS = ("none", "patch of 4", "ring at 95 %")
PATCH_CELLS = 4
RING_LOOSE = 0.95


def flag(step: str, score: np.ndarray, stable: np.ndarray, valid: np.ndarray) -> np.ndarray:
    """The watch's alerts after ``step``, held at 1 % false alarms on ``stable``."""
    with np.errstate(invalid="ignore"):
        if step == "none":
            return valid & tie_flag(score, *calibrate(score[stable], FALSE_ALARM_RATE))
        if step == "patch of 4":
            threshold = threshold_for_rate(score, stable, PATCH_CELLS, FALSE_ALARM_RATE)
            return valid & keep_groups(score > threshold, PATCH_CELLS)
    seed = seed_for_rate(score, stable, RING_LOOSE, FALSE_ALARM_RATE, "ring")
    loose = float(np.quantile(score[stable], RING_LOOSE))
    return valid & grow(score, seed, loose, "ring")


def half_scores(inputs: dict[str, Any], columns: slice) -> dict[str, float | None]:
    """Loss area found by each step on one half of the tile."""
    score, stable, valid = (inputs[k][:, columns] for k in ("score", "stable", "valid"))
    share = inputs["hansen"]["cut-during-2020"][:, columns]
    return {
        step: area_found(share, flag(step, score, stable, valid), valid)["loss area found"]
        for step in STEPS
    }


def trial(chosen_on: dict[str, float | None], scored_on: dict[str, float | None]) -> dict[str, Any]:
    """Pick the best step on one half and score it on the other."""
    pick = max(STEPS, key=lambda s: chosen_on[s] or 0.0)
    best = max(STEPS, key=lambda s: scored_on[s] or 0.0)
    none = scored_on["none"] or 0.0
    return {
        "chosen": pick,
        "best here": best,
        "loss area found, none": scored_on["none"],
        "loss area found, chosen": scored_on[pick],
        "loss area found, best": scored_on[best],
        "gain over none": round((scored_on[pick] or 0.0) - none, 4),
    }


def site_choice(site: Site) -> dict[str, Any]:
    """Both half-tile trials for one site."""
    inputs = site_inputs(site)
    if "status" in inputs:
        return inputs
    half = inputs["score"].shape[1] // 2
    west = half_scores(inputs, slice(0, half))
    east = half_scores(inputs, slice(half, None))
    return {
        "site": site.name,
        "west": west,
        "east": east,
        "chosen on west, scored on east": trial(west, east),
        "chosen on east, scored on west": trial(east, west),
    }


def main(argv: list[str] | None = None) -> int:
    """Pick a clean-up step on half a tile and score it on the other half."""
    import argparse
    import json
    from pathlib import Path

    from understory_core.public_coherence import SITES, SOURCES

    parser = argparse.ArgumentParser(prog="understory-clean-up-choice", description=main.__doc__)
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    args = parser.parse_args(argv)
    summary = json.loads((args.dir / "summary.json").read_text())
    rows = []
    for row in summary["sites"]:
        result = site_choice(SITES[row["site"]])
        rows.append(result)
        print(f"{row['site']:20s} west {result.get('west')} east {result.get('east')}", flush=True)
    out = args.dir / "clean-up-choice.json"
    out.write_text(
        json.dumps(
            {
                "interval_days": DETECTION_INTERVAL_DAYS,
                "watch": WATCH,
                "false_alarm_rate": FALSE_ALARM_RATE,
                "steps": list(STEPS),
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
