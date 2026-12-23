"""The 2020 radar watch behind the plot screen, and what it finds at the twelve sites.

The plot screen looks back at a year that is over, so the loss map already
says which forest stood through it. That lets the watch set its cut-off on
standing forest: score every cell with the two-signal watch (section 4.17),
and pick the score that 1 % of standing forest passes.

The screen used to run the watch of section 4.19 instead, which is built for
a year whose labels do not exist yet. It flags the most unusual 1 % of all
the forest, cleared or not. Where more than 1 % of the forest was cleared in
a year, as at most of these sites, it runs out of flags before it runs out of
clearings. In Pará that leaves 28 % of the clearing found, from the same
radar data in which this watch finds over 90 %.

For each site this module reports, on real public data:

- the share of 2020 clearing found, and of standing forest flagged;
- of the alerts on those two kinds of cell, the share on 2020 clearing;
- the share of found clearing with no clear Sentinel-2 look between the end
  of the alert's season and 31 December 2020;
- how often a square plot of standing forest gets at least one wrong flag, by
  plot size, because a plot of many cells has many chances of one.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from understory_core.later_clearing import first_alert_season
from understory_core.public_coherence import MIN_DETECTION_CELLS, Site
from understory_core.season_watch import stable_rank
from understory_core.thresholds import calibrate, tie_draw
from understory_core.two_signal_watch import FALSE_ALARM_RATE, GROWING

# Plot sides in ~90 m cells: about 0.8, 3 and 20 ha in the tropics, less near the poles.
PLOT_SIDES = (1, 2, 5)


def first_flags(
    signals: dict[str, dict[str, np.ndarray]],
    forest: np.ndarray,
    stable: np.ndarray,
    rate: float = FALSE_ALARM_RATE,
) -> np.ndarray:
    """Season index (0-2) each watched cell was first flagged in; -1 if never.

    ``stable`` is the forest that stood through the year; the cut-off is the
    score that ``rate`` of it passes. Only ``forest`` cells are flagged.
    """
    ranks = {
        f"{name} {s}": stable_rank(signals[name][s], stable) for name in signals for s in GROWING
    }
    score = np.max(np.stack(list(ranks.values())), axis=0)
    threshold, share = calibrate(score[stable], rate)
    first = first_alert_season(ranks, threshold, tie_draw(score.shape, share))
    return np.where(forest, first, -1)


def wrong_flag_share(
    flagged: np.ndarray, stable: np.ndarray, side: int
) -> tuple[int, float | None]:
    """Count of ``side`` x ``side`` blocks of only standing forest, and the share with a flag."""
    rows, cols = (n // side for n in stable.shape)

    def blocks(mask: np.ndarray) -> np.ndarray:
        trimmed = mask[: rows * side, : cols * side]
        return trimmed.reshape(rows, side, cols, side).swapaxes(1, 2).reshape(rows, cols, side**2)

    whole = blocks(stable).all(axis=-1)
    if not whole.any():
        return 0, None
    return int(whole.sum()), round(float(blocks(flagged).any(axis=-1)[whole].mean()), 4)


def site_plot_watch(site: Site) -> dict[str, Any]:
    """What the plot screen's watch finds, flags wrongly and leaves unseen at one site."""
    from understory_core.optical_wait import months_to_clear, summarize
    from understory_core.s2_cloud import site_cloud
    from understory_core.two_signal_sequential import site_signals

    data = site_signals(site)
    if "status" in data:
        return data
    forest, stable, cleared = data["forest"], data["stable"], data["cleared"]
    if stable.sum() < MIN_DETECTION_CELLS or cleared.sum() < MIN_DETECTION_CELLS:
        return {"site": site.name, "status": "too-few-cells"}
    first = first_flags(data["signals"], forest, stable)
    flagged = first >= 0
    wait = months_to_clear(first, site_cloud(site)["clear"])
    hits, wrong = int((flagged & cleared).sum()), int((flagged & stable).sum())
    plots = {}
    for side in PLOT_SIDES:
        n, share = wrong_flag_share(flagged, stable, side)
        plots[f"{side} x {side} cells"] = {"plots": n, "share with a wrong flag": share}
    return {
        "site": site.name,
        "watched forest cells": int(forest.sum()),
        "share of watched forest cleared in 2020": round(float(cleared[forest].mean()), 4),
        "2020 clearing found": round(hits / int(cleared.sum()), 4),
        "standing forest flagged": round(wrong / int(stable.sum()), 4),
        "alerts on 2020 clearing": round(hits / (hits + wrong), 4) if hits + wrong else None,
        "alerts on neither": round(1 - (hits + wrong) / int(flagged.sum()), 4),
        "found clearing, wait for a clear image": summarize(wait, first, cleared),
        "found clearing, wait for a clear image, by season": {
            s: summarize(wait, np.where(first == i, first, -1), cleared)
            for i, s in enumerate(GROWING)
        },
        "standing plots with a wrong flag": plots,
    }


def main(argv: list[str] | None = None) -> int:
    """Score the plot screen's 2020 watch at the twelve sites."""
    import argparse
    import json
    from pathlib import Path

    from understory_core.public_coherence import SITES, SOURCES
    from understory_core.s2_cloud import SOURCE

    parser = argparse.ArgumentParser(prog="understory-plot-watch", description=main.__doc__)
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    args = parser.parse_args(argv)
    summary = json.loads((args.dir / "summary.json").read_text())
    rows = []
    for row in summary["sites"]:
        rows.append(site_plot_watch(SITES[row["site"]]))
        print(json.dumps(rows[-1]), flush=True)
    out = args.dir / "plot-watch.json"
    out.write_text(
        json.dumps(
            {
                "watch": "two-signal season watch, cut-off set so that "
                f"{FALSE_ALARM_RATE:.0%} of Hansen stable forest is flagged over 2020 "
                "(sections 4.17 and 4.48)",
                "clear": "a Sentinel-2 look with SCL 4, 5 or 6 in a calendar month (section 4.65)",
                "wrong flag": "at least one flagged cell in a square block of only stable forest",
                "sites": rows,
                "sources": {**SOURCES, "cloud": SOURCE},
            },
            indent=2,
        )
        + "\n"
    )
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
