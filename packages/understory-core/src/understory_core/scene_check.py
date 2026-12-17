"""Can Sentinel-2's own scene classification confirm a watch alert?

Sections 4.66 and 4.67 asked when an analyst gets a clear image after an
alert. A clear image is not yet a verdict: someone has to look at it.
Every Sentinel-2 Level-2A product already carries a verdict of sorts,
the scene classification (SCL) that ESA's Sen2Cor processor writes for
each 60 m pixel. Its class 5, "not vegetated", is bare soil, rock or
built ground; class 4 is vegetation. If cleared forest shows as class 5
in the clear looks after an alert, the free layer could confirm alerts
with no analyst at all.

For each alert of section 4.19's watch, this module counts the clear
looks of 2020 after the alert's season ended (``optical_wait``) that saw
class 5 and class 4, and reports, for alerts on 2020 clearing and for
false alarms that had at least one such look: the share ever classed
not vegetated, the share classed not vegetated in at least half of
those looks, and how well the not-vegetated share separates the two
(area under the curve). As a check on the layer itself it reports the
share of stable forest cells with no alert that were ever classed not
vegetated in 2020, and the same for 2020 clearings the watch missed.
Labels are used only to score.

Prediction, committed before the run: (a) at every site with at least
30 alerts on clearing and 30 false alarms that have a clear look after
the alert, a larger share of the alerts on clearing than of the false
alarms will be classed not vegetated after the alert; (b) at the four
wet-tropical sites (Pará, Riau, Central Kalimantan and the Congo
basin) at least a third of the alerts on clearing with a clear look
after the alert will never be classed not vegetated, because cleared
ground there greens over fast or stays covered in slash; (c) under 5 %
of stable forest cells with no alert will be classed not vegetated in
any clear look of 2020, at every site.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from understory_core.public_coherence import Site

MIN_CELLS = 30  # fewest cells of each kind for a share or an AUC to be compared


def looks_after(first: np.ndarray, monthly: np.ndarray) -> np.ndarray:
    """Per cell, the sum of ``monthly`` counts over the months after its alert's season."""
    from understory_core.optical_wait import SEASON_END

    out = np.zeros(first.shape, np.int32)
    for season, end in enumerate(SEASON_END):
        raised = first == season
        out[raised] = monthly[end + 1 :, raised].sum(axis=0)
    return out


def scene_shares(bare: np.ndarray, vegetated: np.ndarray, cells: np.ndarray) -> dict[str, Any]:
    """Among ``cells`` with a clear land look, the share ever and mostly not vegetated."""
    looked = cells & (bare + vegetated > 0)
    n = int(looked.sum())
    if n == 0:
        return {"cells with a clear look": 0}
    b, v = bare[looked], vegetated[looked]
    return {
        "cells with a clear look": n,
        "share ever not vegetated": round(float((b > 0).mean()), 4),
        "share not vegetated in at least half the looks": round(float((b >= v).mean()), 4),
    }


def bare_share_auc(
    bare: np.ndarray, vegetated: np.ndarray, positive: np.ndarray, negative: np.ndarray
) -> float | None:
    """AUC of the not-vegetated share of looks, ``positive`` above ``negative`` cells."""
    from understory_core.decay_grade import auc

    looks = bare + vegetated
    pos, neg = positive & (looks > 0), negative & (looks > 0)
    if min(int(pos.sum()), int(neg.sum())) < MIN_CELLS:
        return None
    share = np.where(looks > 0, bare / np.maximum(looks, 1), np.nan)
    a = auc(share[pos], share[neg])
    return None if a is None else round(a, 3)


def site_scene_check(site: Site) -> dict[str, Any]:
    """Scene-classification check of the watch's alerts, and of the layer, at one site."""
    from understory_core.confirm_watch import first_flag_season
    from understory_core.s2_cloud import site_scene
    from understory_core.two_signal_sequential import site_signals

    data = site_signals(site)
    if "status" in data:
        return data
    forest, stable, cleared = data["forest"], data["stable"], data["cleared"]
    first = np.where(forest, first_flag_season(data["signals"], forest), -1)
    scene = site_scene(site)
    bare_after = looks_after(first, scene["bare"])
    veg_after = looks_after(first, scene["vegetated"])
    bare_year = scene["bare"].sum(axis=0).astype(np.int32)
    veg_year = scene["vegetated"].sum(axis=0).astype(np.int32)
    alerts = first >= 0
    return {
        "site": site.name,
        "products": scene["products"],
        "after the alert": {
            "alerts on 2020 clearing": scene_shares(bare_after, veg_after, alerts & cleared),
            "false alarms": scene_shares(bare_after, veg_after, alerts & stable),
            "AUC, not-vegetated share, clearing above false alarm": bare_share_auc(
                bare_after, veg_after, alerts & cleared, alerts & stable
            ),
        },
        "any month of 2020": {
            "stable forest with no alert": scene_shares(bare_year, veg_year, stable & ~alerts),
            "2020 clearing the watch missed": scene_shares(bare_year, veg_year, cleared & ~alerts),
        },
    }


def main(argv: list[str] | None = None) -> int:
    """Check the 2020 watch alerts against Sentinel-2's scene classification, at every site."""
    import argparse
    import json
    from pathlib import Path

    from understory_core.public_coherence import SITES, SOURCES
    from understory_core.s2_cloud import SOURCE

    parser = argparse.ArgumentParser(prog="understory-scene-check", description=main.__doc__)
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    parser.add_argument(
        "--sites", nargs="*", help="run only these sites and keep the others from the last run"
    )
    args = parser.parse_args(argv)
    order = [s["site"] for s in json.loads((args.dir / "summary.json").read_text())["sites"]]
    out = args.dir / "scene-check.json"
    kept = {}
    if args.sites and out.exists():
        kept = {s["site"]: s for s in json.loads(out.read_text())["sites"]}
    rows = []
    for name in order:
        if args.sites and name not in args.sites:
            if name in kept:
                rows.append(kept[name])
            continue
        result = site_scene_check(SITES[name])
        rows.append(result)
        print(f"{name:20s} {json.dumps(result)}", flush=True)
    out.write_text(
        json.dumps(
            {
                "watch": "cleaned two-signal season watch, 1 % yearly budget (section 4.19)",
                "scene": "Sentinel-2 SCL class 5 (not vegetated) and 4 (vegetation) looks per "
                "cell, 60 m resampled to the coherence grid; after the alert means the months "
                "of 2020 after its season ends",
                "min cells for an AUC": MIN_CELLS,
                "sites": rows,
                "sources": {**SOURCES, "scene": SOURCE},
            },
            indent=2,
        )
        + "\n"
    )
    print(f"wrote {out}")
    return 0
