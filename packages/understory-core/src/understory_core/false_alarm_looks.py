"""Do Sentinel-2 images explain the watch's false alarms?

Sections 4.50 and 4.51 of the whitepaper found that the watch's false
alarms (alerts on forest Hansen records no loss on, 2001 to 2023) crowd
into a few square kilometres and often sit where ESA WorldCover 2020 maps
something other than tree cover. Section 7 lists "two maps, no images" as
a limitation: we never looked at those cells. This module looks, with the
Sentinel-2 scene class already cached for sections 4.66 to 4.75.

At every site it splits the watch's false alarms by WorldCover 2020 class
(tree cover or not) and asks, for each group and for two reference groups
(the watch's found clearings, and standing forest it did not alert on):

- what share of cells read open in 2020: at least two land looks in the
  site's quiet months (as in section 4.73) and at least as many of them
  not vegetated as vegetation;
- what share of the group's 2021 land looks Sentinel-2 classes not
  vegetated.

A false alarm that reads open is one the images back: something there
was not closed canopy, whatever the loss map says. All inputs are real
public data; nothing is simulated.

Prediction, committed before the run:

(a) At 8 or more of the 12 sites, false alarms read open in 2020 at least
    three times as often as standing forest the watch did not alert on.
(b) At no more than 3 sites do more than half of all false alarms read
    open in 2020: the images explain a minority of false alarms.
(c) At every site with at least 30 false alarms in each WorldCover group,
    false alarms on cells WorldCover does not map as tree cover read open
    more often than false alarms on tree-cover cells.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np

from understory_core.public_coherence import Site

MIN_CELLS = 30  # fewest cells in a group for its shares to be reported
MIN_LOOKS = 2  # fewest quiet-month land looks for a cell to read open
TREE_COVER = 10  # ESA WorldCover class code for tree cover
GROUPS = (
    "false alarms, WorldCover tree cover",
    "false alarms, WorldCover not tree cover",
    "found clearings",
    "standing forest, no alert",
)


def reads_open(bare: np.ndarray, vegetated: np.ndarray, months: list[int]) -> np.ndarray:
    """Cells with at least ``MIN_LOOKS`` land looks in ``months``, at least half not vegetated."""
    if not months:
        return np.zeros(bare.shape[1:], bool)
    b = bare[months].sum(axis=0, dtype=np.int32)
    v = vegetated[months].sum(axis=0, dtype=np.int32)
    return (b + v >= MIN_LOOKS) & (b >= v)


def groups(
    alerts: np.ndarray, cleared: np.ndarray, stable: np.ndarray, tree: np.ndarray
) -> dict[str, np.ndarray]:
    """False alarms by WorldCover class, found clearings and unalerted standing forest."""
    false_alarms = alerts & stable
    return {
        "false alarms, WorldCover tree cover": false_alarms & tree,
        "false alarms, WorldCover not tree cover": false_alarms & ~tree,
        "found clearings": alerts & cleared,
        "standing forest, no alert": stable & ~alerts,
    }


def group_shares(
    mask: np.ndarray,
    open_2020: np.ndarray | None,
    bare_later: np.ndarray,
    vegetated_later: np.ndarray,
) -> dict[str, Any]:
    """Size, 2020 open share and 2021 not-vegetated share of land looks in one group."""
    n = int(mask.sum())
    if n < MIN_CELLS:
        return {"cells": n}
    bare = int(bare_later[mask].sum())
    looks = bare + int(vegetated_later[mask].sum())
    return {
        "cells": n,
        # None when the site had no quiet month: no 2020 look could read open.
        "read open in 2020": (
            round(float(open_2020[mask].mean()), 4) if open_2020 is not None else None
        ),
        "2021 looks not vegetated": round(bare / looks, 4) if looks else None,
    }


def site_false_alarm_looks(site: Site) -> dict[str, Any]:
    """How the watch's false alarms look to Sentinel-2 at one site."""
    from understory_core.confirm_watch import first_flag_season
    from understory_core.optical_labels import quiet_months
    from understory_core.public_coherence import read_worldcover
    from understory_core.s2_cloud import site_scene, site_scene_2021
    from understory_core.two_signal_sequential import site_signals

    data = site_signals(site)
    if "status" in data:
        return data
    forest, stable, cleared = data["forest"], data["stable"], data["cleared"]
    alerts = np.where(forest, first_flag_season(data["signals"], forest), -1) >= 0
    scene = site_scene(site)
    months = quiet_months(scene["bare"], scene["vegetated"], forest & ~alerts)
    open_2020 = reads_open(scene["bare"], scene["vegetated"], months) if months else None
    later = site_scene_2021(site)
    bare_later, vegetated_later = later["bare"], later["vegetated"]
    cover = read_worldcover(site, 2020)
    tree = cover == TREE_COVER
    # Class 0 is no data in WorldCover: keep those cells out of both WorldCover groups.
    masks = groups(alerts & (cover > 0), cleared, stable, tree)
    masks["found clearings"] = alerts & cleared
    masks["standing forest, no alert"] = stable & ~alerts
    false_alarms = alerts & stable
    return {
        "site": site.name,
        "quiet months": [m + 1 for m in months],
        "false alarms": int(false_alarms.sum()),
        "false alarms reading open in 2020": round(float(open_2020[false_alarms].mean()), 4)
        if false_alarms.any() and open_2020 is not None
        else None,
        **{
            name: group_shares(mask, open_2020, bare_later, vegetated_later)
            for name, mask in masks.items()
        },
    }


def main(argv: list[str] | None = None) -> int:
    """Look at the watch's false alarms in Sentinel-2's 2020 and 2021 scene class."""
    import argparse
    import json

    from understory_core.public_coherence import SITES, SOURCES
    from understory_core.s2_cloud import SOURCE

    parser = argparse.ArgumentParser(prog="understory-false-alarm-looks", description=main.__doc__)
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    args = parser.parse_args(argv)
    order = [s["site"] for s in json.loads((args.dir / "summary.json").read_text())["sites"]]
    rows = []
    for name in order:
        result = site_false_alarm_looks(SITES[name])
        rows.append(result)
        print(f"{name:20s} {json.dumps(result)}", flush=True)
    out = args.dir / "false-alarm-looks.json"
    out.write_text(
        json.dumps(
            {
                "watch": "cleaned two-signal season watch, 1 % yearly budget (section 4.19)",
                "false alarm": "an alert on forest Hansen records no loss on, 2001-2023",
                "read open in 2020": f"at least {MIN_LOOKS} land looks in the site's quiet "
                "months of 2020 (as in section 4.73), at least half of them not vegetated",
                "2021 looks": "all land looks (vegetation or not vegetated) from January to "
                "December 2021",
                "min cells": MIN_CELLS,
                "sites": rows,
                "sources": {**SOURCES, "cloud": SOURCE},
            },
            indent=2,
        )
        + "\n"
    )
    print(f"wrote {out}")
    return 0
