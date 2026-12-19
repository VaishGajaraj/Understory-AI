"""Does a minimum patch size make the whole-site alert map cleaner?

Alert systems built on optical data drop any alert smaller than a minimum
mapping unit: about 3 ha for Brazil's DETER and 6.25 ha for PRODES. On a
~90 m radar grid a cell is about 0.8 ha, so those units are roughly four
and eight cells. Speckle and one-off coherence drops should flag lone
cells, while a clearing usually covers several neighbouring cells, so the
same rule could remove false alarms that the threshold alone cannot.

This module takes the two-signal watch of section 4.22 and keeps only the
alerts that sit in a group of at least ``k`` touching cells (eight-way).
It asks two questions for each ``k``:

* at the same threshold (1 % false alarms on stable forest before
  grouping), how many false alarms are left, how many 2020 clearings are
  still found, and what share of all alerts land on 2020 loss;
* with the threshold lowered until the grouped map again flags 1 % of
  stable forest, how many 2020 clearings are found. This is the fair
  comparison: grouping only helps if it lets the watch find more at the
  same false-alarm rate.
"""

from __future__ import annotations

from typing import Any, cast

import numpy as np
from scipy import ndimage

from understory_core.alert_anatomy import categorize, read_loss_shares, site_inputs
from understory_core.miss_anatomy import FALSE_ALARM_RATE, WATCH
from understory_core.public_coherence import DETECTION_INTERVAL_DAYS, Site, read_worldcover
from understory_core.thresholds import calibrate, flag

MIN_CELLS = (1, 2, 4, 8, 16)
CELL_HECTARES = 0.8  # a 3-arcsecond cell near the equator, about 90 m on a side
EIGHT_WAY = np.ones((3, 3), bool)
BISECTION_STEPS = 30


def keep_groups(flagged: np.ndarray, min_cells: int) -> np.ndarray:
    """Flagged cells that belong to an eight-way group of at least ``min_cells``."""
    if min_cells <= 1:
        return flagged.copy()
    labeled = cast(tuple[np.ndarray, int], ndimage.label(flagged, structure=EIGHT_WAY))
    labels = labeled[0].astype(np.int64)
    sizes = np.bincount(labels.ravel())
    big = sizes >= min_cells
    big[0] = False
    return big[labels]


def false_alarms(score: np.ndarray, stable: np.ndarray, threshold: float, min_cells: int) -> float:
    """Share of stable forest flagged after grouping, at ``threshold``."""
    with np.errstate(invalid="ignore"):
        flagged = score > threshold
    return float(keep_groups(flagged, min_cells)[stable].mean())


def threshold_for_rate(score: np.ndarray, stable: np.ndarray, min_cells: int, rate: float) -> float:
    """Lowest threshold whose grouped map flags at most ``rate`` of stable forest.

    Lowering the threshold only adds cells, and a group only grows, so the
    false-alarm share falls as the threshold rises and a bisection on the
    stable-forest score quantile finds the edge.
    """
    negative = score[stable]
    lo, hi = 0.0, 1 - rate  # quantile bounds: hi meets the rate before grouping
    for _ in range(BISECTION_STEPS):
        mid = (lo + hi) / 2
        if false_alarms(score, stable, float(np.quantile(negative, mid)), min_cells) <= rate:
            hi = mid
        else:
            lo = mid
    return float(np.quantile(negative, hi))


def grouped_row(
    score: np.ndarray,
    threshold: float,
    min_cells: int,
    *,
    share: float = 0.0,
    stable: np.ndarray,
    cleared: np.ndarray,
    touches: np.ndarray,
    valid: np.ndarray,
) -> dict[str, Any]:
    """What the grouped map flags at ``threshold``, with ``share`` of tied cells."""
    alerts = keep_groups(flag(score, threshold, share), min_cells) & valid
    n = int(alerts.sum())
    return {
        "2020 clearings found": round(float(alerts[cleared].mean()), 4),
        "false alarms on stable forest": round(float(alerts[stable].mean()), 4),
        "alerts": n,
        "share of alerts on 2020 loss": round(float((alerts & touches).sum() / n), 4)
        if n
        else None,
    }


def site_patches(site: Site) -> dict[str, Any]:
    """Each minimum group size at the plain threshold and at a matched false-alarm rate."""
    inputs = site_inputs(site)
    if "status" in inputs:
        return inputs
    score, stable, cleared, valid = (inputs[k] for k in ("score", "stable", "cleared", "valid"))
    parts = categorize(
        inputs["hansen"], inputs["masks"], read_loss_shares(site), read_worldcover(site)
    )
    touches = parts["2020 clearing"] | parts["other 2020 loss"]
    plain, tie_share = calibrate(score[stable], FALSE_ALARM_RATE)
    kwargs = {"stable": stable, "cleared": cleared, "touches": touches, "valid": valid}
    out: dict[str, Any] = {"site": site.name, "same threshold": {}, "same false-alarm rate": {}}
    for k in MIN_CELLS:
        out["same threshold"][str(k)] = grouped_row(score, plain, k, share=tie_share, **kwargs)
        if k <= 1:  # no grouping: the shared rule hits the rate exactly, ties included
            out["same false-alarm rate"][str(k)] = out["same threshold"][str(k)]
            continue
        # A grouped map cannot be tuned to the rate exactly; the search keeps it at or under.
        matched = threshold_for_rate(score, stable, k, FALSE_ALARM_RATE)
        out["same false-alarm rate"][str(k)] = grouped_row(score, matched, k, **kwargs)
    return out


def main(argv: list[str] | None = None) -> int:
    """Whole-site alerts kept only in groups of touching cells, for each group size."""
    import argparse
    import json
    from pathlib import Path

    from understory_core.public_coherence import SITES, SOURCES

    parser = argparse.ArgumentParser(prog="understory-patch-filter", description=main.__doc__)
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    args = parser.parse_args(argv)
    summary = json.loads((args.dir / "summary.json").read_text())
    rows = []
    for row in summary["sites"]:
        result = site_patches(SITES[row["site"]])
        rows.append(result)
        matched = result.get("same false-alarm rate", {})
        found = [matched.get(str(k), {}).get("2020 clearings found") for k in MIN_CELLS]
        print(f"{row['site']:20s} found at matched rate {found}", flush=True)
    out = args.dir / "patch-filter.json"
    out.write_text(
        json.dumps(
            {
                "interval_days": DETECTION_INTERVAL_DAYS,
                "watch": WATCH,
                "false_alarm_rate": FALSE_ALARM_RATE,
                "min_cells": list(MIN_CELLS),
                "cell_hectares": CELL_HECTARES,
                "grouping": "eight-way touching flagged cells",
                "sites": rows,
                "sources": SOURCES,
            },
            indent=2,
        )
        + "\n"
    )
    print(f"wrote {out}")
    return 0
