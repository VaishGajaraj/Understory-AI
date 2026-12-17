"""Where Sentinel-2 sees a clearing that Hansen never records, what is it?

Section 4.73 of the whitepaper found that in Central Kalimantan, the Congo
basin and Petén most cells Sentinel-2's scene class labels as 2020
clearing (green looks in the first half of the year, mostly not vegetated
in the second) are forest Hansen records no loss on at all, from 2001 to
2023. Either the scene class sees something Hansen missed, or the scene
class is wrong there. This module asks two independent public sources
which it is, at every site:

- the radar: how often the watch of section 4.19 alerts on these
  "disputed" cells, against its rate on forest both sources call
  standing ("agreed stable") and on forest both call cleared in 2020
  ("agreed clearing");
- the next year's images: the share of each group's 2021 land looks that
  Sentinel-2 classes not vegetated.

It also reports the share of each group that ESA WorldCover 2020 maps as
tree cover. All inputs are real public data; nothing is simulated.

Prediction, committed before the run:

(a) At Central Kalimantan, the Congo basin and Petén, the watch alerts on
    disputed cells at no more than twice its rate on agreed stable forest
    (the radar does not back the scene class there).
(b) At those three sites, the share of disputed cells' 2021 looks that
    read not vegetated is nearer to agreed stable forest's than to agreed
    clearing's.
(c) At every other site with at least 30 disputed cells, the watch
    alerts on disputed cells at more than five times its rate on agreed
    stable forest (there the scene class mostly sees real change).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np

from understory_core.public_coherence import Site

MIN_CELLS = 30  # fewest cells in a group for its shares to be reported
TREE_COVER = 10  # ESA WorldCover class code for tree cover
LATER_CACHES = (Path("data/scratch/s2-scene-2021"), Path("data/scratch/s2-scene-2021-late"))
GROUPS = ("agreed clearing", "disputed", "agreed stable")


def groups(
    optical_clearing: np.ndarray,
    optical_stable: np.ndarray,
    hansen_cleared: np.ndarray,
    hansen_stable: np.ndarray,
) -> dict[str, np.ndarray]:
    """Cells both call cleared, the scene class alone calls cleared, and both call standing."""
    return {
        "agreed clearing": optical_clearing & hansen_cleared,
        "disputed": optical_clearing & hansen_stable,
        "agreed stable": optical_stable & hansen_stable,
    }


def group_shares(
    mask: np.ndarray,
    alerts: np.ndarray,
    bare_later: np.ndarray,
    vegetated_later: np.ndarray,
    worldcover: np.ndarray,
) -> dict[str, Any]:
    """Alert rate, next-year not-vegetated share of land looks and tree-cover share in one group."""
    n = int(mask.sum())
    if n < MIN_CELLS:
        return {"cells": n}
    bare = int(bare_later[mask].sum())
    looks = bare + int(vegetated_later[mask].sum())
    return {
        "cells": n,
        "alerts": int(alerts[mask].sum()),
        "alert rate": round(float(alerts[mask].mean()), 5),
        "2021 looks not vegetated": round(bare / looks, 4) if looks else None,
        "WorldCover 2020 tree cover": round(float((worldcover[mask] == TREE_COVER).mean()), 4),
    }


def site_disputed_clearing(site: Site) -> dict[str, Any]:
    """The three groups' alert rates, next-year looks and land cover at one site."""
    from understory_core.confirm_watch import first_flag_season
    from understory_core.optical_labels import optical_labels, quiet_months
    from understory_core.public_coherence import read_worldcover
    from understory_core.s2_cloud import site_scene
    from understory_core.two_signal_sequential import site_signals

    data = site_signals(site)
    if "status" in data:
        return data
    forest, stable, cleared = data["forest"], data["stable"], data["cleared"]
    alerts = np.where(forest, first_flag_season(data["signals"], forest), -1) >= 0
    scene = site_scene(site)
    months = quiet_months(scene["bare"], scene["vegetated"], forest & ~alerts)
    clearing, steady = optical_labels(scene["bare"], scene["vegetated"], months, forest)
    later = [site_scene(site, cache, year=2021) for cache in LATER_CACHES]
    bare_later = np.sum([s["bare"].sum(axis=0, dtype=np.int32) for s in later], axis=0)
    vegetated_later = np.sum([s["vegetated"].sum(axis=0, dtype=np.int32) for s in later], axis=0)
    cover = read_worldcover(site, 2020)
    masks = groups(clearing, steady, cleared, stable)
    return {
        "site": site.name,
        **{
            name: group_shares(mask, alerts, bare_later, vegetated_later, cover)
            for name, mask in masks.items()
        },
    }


def main(argv: list[str] | None = None) -> int:
    """Check the scene class's clearings that Hansen never records against the radar and 2021."""
    import argparse
    import json

    from understory_core.public_coherence import SITES, SOURCES
    from understory_core.s2_cloud import SOURCE

    parser = argparse.ArgumentParser(prog="understory-disputed-clearing", description=main.__doc__)
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    args = parser.parse_args(argv)
    order = [s["site"] for s in json.loads((args.dir / "summary.json").read_text())["sites"]]
    rows = []
    for name in order:
        result = site_disputed_clearing(SITES[name])
        rows.append(result)
        print(f"{name:20s} {json.dumps(result)}", flush=True)
    out = args.dir / "disputed-clearing.json"
    out.write_text(
        json.dumps(
            {
                "watch": "cleaned two-signal season watch, 1 % yearly budget (section 4.19)",
                "optical labels": "as in optical-labels.json (section 4.73), from 2020 looks",
                "groups": {
                    "agreed clearing": "optical clearing that Hansen records as 2020 loss",
                    "disputed": "optical clearing on forest Hansen records no loss on, 2001-2023",
                    "agreed stable": "optically stable forest Hansen records no loss on",
                },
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
