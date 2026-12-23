"""Can the data warn, with no labels, that a radar forest mask is hiding clearings?

Section 4.53 found that dropping the forest that looked most open in the
winter radar helps the no-label watch where clearing follows the winter,
and hurts where winter is the cutting season, as in Alberta. A user
without labels needs a warning sign. This module tests one: if the mask
is eating the year's clearing fronts, the cells it drops should sit
close to the cells the unmasked watch flags later in the year, more
than the forest it keeps does.

For each site it drops the same 3 % as section 4.53, runs the section
4.19 watch on all forest, and gives the share of dropped and of kept
forest cells within two cells (about 180 m) of a flag, and their ratio.
The labelled answer it should predict, how much richer in 2020
clearings the dropped cells are than the forest as a whole, is given
beside it for comparison and is not used to compute the warning.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from understory_core.public_coherence import Site

DROP_SHARE = 0.03
NEAR_CELLS = 2.0
WATCH = "both cleaned-watch"


def near_flags(flags: np.ndarray, within: float = NEAR_CELLS) -> np.ndarray:
    """Cells within ``within`` cells of a flagged cell, the flags included."""
    from scipy import ndimage

    if not flags.any():
        return np.zeros(flags.shape, bool)
    return np.asarray(ndimage.distance_transform_edt(~flags)) <= within


def warning(dropped: np.ndarray, kept: np.ndarray, near: np.ndarray) -> dict[str, float]:
    """Shares of dropped and kept cells near a flag, and how many times richer the dropped are."""
    d = float(near[dropped].mean())
    k = float(near[kept].mean())
    return {
        "dropped cells near an alert": round(d, 4),
        "kept forest near an alert": round(k, 4),
        "warning ratio": round(d / k, 2) if k > 0 else float("nan"),
    }


def site_mask_warning(site: Site) -> dict[str, Any]:
    """The no-label warning and the labelled answer it should predict, at one site."""
    from understory_core.public_coherence import DETECTION_INTERVAL_DAYS, read_gssic
    from understory_core.radar_forest_mask import drop_most_open, openness
    from understory_core.two_signal_sequential import sequential_flags, site_signals
    from understory_core.two_signal_watch import BASELINE

    inputs = site_signals(site)
    if "status" in inputs:
        return inputs
    vh = read_gssic(site, BASELINE, "AMP", "vh")
    coherence = read_gssic(site, BASELINE, f"COH{DETECTION_INTERVAL_DAYS:02d}", "vv")
    if vh is None or coherence is None:
        return {"site": site.name, "status": "no-winter-layers"}
    forest = inputs["forest"] & np.isfinite(vh) & np.isfinite(coherence)
    cleared = inputs["cleared"] & forest
    kept = drop_most_open(openness(vh, coherence, forest), forest, DROP_SHARE)
    dropped = forest & ~kept
    flags = sequential_flags(inputs["signals"], forest)[WATCH]
    clearing_share = float((cleared & dropped).sum() / cleared.sum())
    forest_share = float(dropped.sum() / forest.sum())
    return {
        "site": site.name,
        **warning(dropped, kept, near_flags(flags)),
        "share of 2020 clearings dropped": round(clearing_share, 4),
        "clearings in dropped cells, times the forest rate": round(
            clearing_share / forest_share, 2
        ),
    }


def main(argv: list[str] | None = None) -> int:
    """Measure the no-label mask warning at every site."""
    import argparse
    import json
    from pathlib import Path

    from understory_core.public_coherence import SITES, SOURCES

    parser = argparse.ArgumentParser(prog="understory-mask-warning", description=main.__doc__)
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    parser.add_argument(
        "--sites", nargs="*", help="run only these sites and keep the others from the last run"
    )
    args = parser.parse_args(argv)
    summary = json.loads((args.dir / "summary.json").read_text())
    out = args.dir / "mask-warning.json"
    kept = {}
    if args.sites and out.exists():
        kept = {s["site"]: s for s in json.loads(out.read_text())["sites"]}
    rows = []
    for row in summary["sites"]:
        if args.sites and row["site"] not in args.sites:
            if row["site"] in kept:
                rows.append(kept[row["site"]])
            continue
        result = site_mask_warning(SITES[row["site"]])
        rows.append(result)
        print(f"{row['site']:20s} {result}", flush=True)
    out.write_text(
        json.dumps(
            {
                "mask": "drop the 3 % of forest that looked most open in the winter radar "
                "(section 4.53)",
                "warning": "share of dropped cells within 2 cells of a no-label watch flag, "
                "over the same share for kept forest",
                "sites": rows,
                "sources": SOURCES,
            },
            indent=2,
        )
        + "\n"
    )
    print(f"wrote {out}")
    return 0
