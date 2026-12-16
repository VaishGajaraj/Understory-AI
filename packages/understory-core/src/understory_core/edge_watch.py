"""Does watching only forest next to earlier clearing make the alerts worth reading?

Section 4.62 found that where little forest is cut, most of the watch's
alerts are false, and lesson 37 says to narrow the area first. Section
4.13 found where to narrow it: in smallholder landscapes nearly all of a
year's clearing lies within two cells of loss from earlier years. This
module runs the section 4.19 watch (both signals, cleaned, a 1 % yearly
budget set on the watched forest itself) three ways at each tile:

- on all the forest, as before;
- only on forest within 2 cells (about 180 m) of loss Hansen records
  before 2020;
- only on forest within 5 cells (about 450 m).

Each zone is run twice: with the 1 % budget set on the zone's own forest,
which flags fewer cells, and with a budget raised so that it flags as many
cells as the whole-forest watch (at most 30 % of the zone), which keeps an
analyst's workload the same. As a control, the whole forest is also run
with a budget cut so that it flags as few cells as each zone's 1 % watch.
The second and third were added after seeing the first.

For each it reports the share of forest watched, the share of the year's
clearing inside it, the share of all 2020 clearing found, false alarms on
the stable forest watched, and the share of alerts that are real. The zone
uses only loss before 2020, which a user starting in 2020 would have.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from understory_core.public_coherence import Site
from understory_core.sequential_calibration import YEAR_RATE

MAX_RATE = 0.3


def zone_masks(prior_loss: np.ndarray) -> dict[str, np.ndarray | None]:
    """Each watch zone as a cell mask, from the share of each cell lost before 2020."""
    from understory_core.edge_threshold import distance_bands

    bands = distance_bands(prior_loss)
    return {"all forest": None, "within 2 cells": bands[0], "within 5 cells": bands[0] | bands[1]}


def zone_scores(
    flags: np.ndarray,
    watched: np.ndarray,
    forest: np.ndarray,
    stable: np.ndarray,
    cleared: np.ndarray,
) -> dict[str, Any]:
    """Score one zone's flags against every 2020 clearing in the forest."""
    hits = int((flags & cleared).sum())
    false = int((flags & stable).sum())
    all_cleared = int((forest & cleared).sum())
    return {
        "share of forest watched": round(float(watched.sum() / max(1, forest.sum())), 4),
        "share of 2020 clearing inside": round(
            float((watched & cleared).sum() / max(1, all_cleared)), 4
        ),
        "share of 2020 clearing found": round(hits / max(1, all_cleared), 4),
        "false alarms on watched stable forest": round(
            false / max(1, int((watched & stable).sum())), 5
        ),
        "alerts on 2020 clearing": hits,
        "false alarms": false,
        "real share": round(hits / (hits + false), 4) if hits + false else None,
    }


def site_edge_watch(site: Site) -> dict[str, Any]:
    """The watch on all forest and on forest near earlier loss, at one tile."""
    from understory_core.edge_threshold import read_loss_before_2020
    from understory_core.two_signal_sequential import sequential_flags, site_signals

    inputs = site_signals(site)
    if "status" in inputs:
        return inputs
    forest, stable, cleared = inputs["forest"], inputs["stable"], inputs["cleared"]
    zones = zone_masks(read_loss_before_2020(site))
    out: dict[str, Any] = {"site": site.name}
    for name, zone in zones.items():
        watched = forest if zone is None else forest & zone
        if watched.sum() == 0:
            out[name] = {"status": "no forest in zone"}
            continue
        flags = sequential_flags(inputs["signals"], watched)["both cleaned-watch"]
        out[name] = zone_scores(flags, watched, forest, stable, cleared)
        if zone is not None:
            # The same number of alerts as the whole-forest watch, spent inside the zone.
            rate = min(MAX_RATE, YEAR_RATE * float(forest.sum()) / float(watched.sum()))
            flags = sequential_flags(inputs["signals"], watched, rate=rate)["both cleaned-watch"]
            out[f"{name}, same number of alerts"] = {
                "yearly budget": round(rate, 4),
                **zone_scores(flags, watched, forest, stable, cleared),
            }
            # The control: as few alerts as the zone's 1 % watch, spread over all forest.
            rate = YEAR_RATE * float(watched.sum()) / float(forest.sum())
            flags = sequential_flags(inputs["signals"], forest, rate=rate)["both cleaned-watch"]
            out[f"all forest, as few alerts as {name}"] = {
                "yearly budget": round(rate, 5),
                **zone_scores(flags, forest, forest, stable, cleared),
            }
    return out


def main(argv: list[str] | None = None) -> int:
    """Run the watch on all forest and on forest near earlier loss, at every tile."""
    import argparse
    import json
    from pathlib import Path

    from understory_core.decay_grade_new_sites import NEW_SITES as FIRST
    from understory_core.public_coherence import SITES, SOURCES
    from understory_core.watch_new_sites import NEW_SITES as SECOND

    parser = argparse.ArgumentParser(prog="understory-edge-watch", description=main.__doc__)
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    parser.add_argument(
        "--sites", nargs="*", help="run only these sites and keep the others from the last run"
    )
    args = parser.parse_args(argv)
    order = [s["site"] for s in json.loads((args.dir / "summary.json").read_text())["sites"]]
    tiles = {**{n: SITES[n] for n in order}, **FIRST, **SECOND}
    out = args.dir / "edge-watch.json"
    kept = {}
    if args.sites and out.exists():
        kept = {s["site"]: s for s in json.loads(out.read_text())["sites"]}
    rows = []
    for name, site in tiles.items():
        if args.sites and name not in args.sites:
            if name in kept:
                rows.append(kept[name])
            continue
        result = site_edge_watch(site)
        rows.append(result)
        print(f"{name:20s} {json.dumps(result)}", flush=True)
    out.write_text(
        json.dumps(
            {
                "watch": "cleaned two-signal season watch, 1 % yearly budget on the watched forest "
                "(section 4.19)",
                "zones": "forest within 2 or 5 cells (~90 m each) of Hansen loss before 2020",
                "sites": rows,
                "sources": SOURCES,
            },
            indent=2,
        )
        + "\n"
    )
    print(f"wrote {out}")
    return 0
