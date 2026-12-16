"""Are the watch's false alarms early warnings of clearing to come?

A false alarm, in every section so far, is an alert on forest that Hansen
records as standing through 2020. Some of that forest is cleared in
2021–2023. If the radar already saw something there in 2020 (a road
pushed in, selective logging, burning, the first cuts at a clearing's
edge), forest the watch flags should be cleared later more often than
forest it leaves alone.

Forest at a clearing frontier is also cleared more often, whatever the
radar says, and the watch's alerts may sit on frontiers. So the module
compares flagged and unflagged forest at the same distance from loss
recorded in 2001–2020, and reports the lift both raw and matched on
distance.

For forest standing at the end of 2020 (at least 70 % canopy in 2000,
under 5 % of the cell lost in 2001–2020), the two-signal watch is set at
1 % and 0.1 % false alarms on stable forest, as in section 4.17. For
flagged and unflagged cells it gives the share of cells at least half
lost in 2021, and in 2022–2023.
"""

from __future__ import annotations

from typing import Any

import numpy as np
from rasterio.enums import Resampling

from understory_core.public_coherence import (
    HANSEN_BASE,
    MIN_LOSS_FRACTION,
    MIN_TREECOVER_FOREST,
    Site,
    _resample_to_site,
    hansen_tile,
)

RATES = (0.01, 0.001)
PRIOR_LOSS_SHARE = 0.05
# Distance bands, in ~90 m cells, to the nearest cell with loss in 2001-2020.
BANDS = ((0, 2), (2, 10), (10, None))
LATER = {"2021": (21, 21), "2022-2023": (22, 23)}
PRIOR = (1, 20)


def band_name(lo: int, hi: int | None) -> str:
    """A distance band's name in cells."""
    return f"over {lo} cells" if hi is None else f"{lo + 1}-{hi} cells"


def read_loss_share(site: Site, lo: int, hi: int) -> np.ndarray:
    """Share of each coherence cell that Hansen records as lost in years ``lo``-``hi`` (2-digit)."""
    west, _, _, north = site.bounds
    tile = hansen_tile(north - 1e-6, west + 1e-6)
    url = f"{HANSEN_BASE}/Hansen_GFC-2023-v1.11_lossyear_{tile}.tif"
    return _resample_to_site(
        url,
        site,
        Resampling.average,
        transform_values=lambda year: ((year >= lo) & (year <= hi)).astype(np.float32),
    )


def distance_to_loss(prior: np.ndarray) -> np.ndarray:
    """Distance in cells from each cell to the nearest cell with prior loss."""
    from scipy import ndimage

    lossy = np.nan_to_num(prior, nan=0.0) > PRIOR_LOSS_SHARE
    if not lossy.any():
        return np.full(prior.shape, np.inf)
    return np.asarray(ndimage.distance_transform_edt(~lossy), dtype=np.float64)


def band_masks(distance: np.ndarray) -> dict[str, np.ndarray]:
    """One mask per distance band."""
    out = {}
    for lo, hi in BANDS:
        low = distance > lo
        out[band_name(lo, hi)] = low & (distance <= hi) if hi is not None else low
    return out


def lift(
    flagged: np.ndarray, later: np.ndarray, standing: np.ndarray, bands: dict[str, np.ndarray]
) -> dict[str, Any]:
    """Later clearing among flagged and unflagged standing forest, raw and matched on distance.

    The matched lift divides the later clearing seen among flagged cells by
    what the unflagged cells' rate in each distance band would predict for
    them.
    """
    flag = standing & flagged
    rest = standing & ~flagged
    n_flag, n_rest = int(flag.sum()), int(rest.sum())
    out: dict[str, Any] = {"flagged cells": n_flag, "unflagged cells": n_rest}
    if n_flag == 0 or n_rest == 0:
        return out
    cut_flag = int((flag & later).sum())
    rate_flag = cut_flag / n_flag
    rate_rest = float((rest & later).sum()) / n_rest
    expected = 0.0
    per_band: dict[str, Any] = {}
    for name, band in bands.items():
        f, r = flag & band, rest & band
        nf, nr = int(f.sum()), int(r.sum())
        rr = float((r & later).sum()) / nr if nr else float("nan")
        rf = float((f & later).sum()) / nf if nf else float("nan")
        if nf and nr:
            expected += nf * rr
        per_band[name] = {
            "flagged cells": nf,
            "cut later, flagged": round(rf, 5) if nf else None,
            "cut later, unflagged": round(rr, 5) if nr else None,
        }
    out.update(
        {
            "cut later, flagged": round(rate_flag, 5),
            "cut later, unflagged": round(rate_rest, 5),
            "lift": round(rate_flag / rate_rest, 3) if rate_rest > 0 else None,
            "lift matched on distance": round(cut_flag / expected, 3) if expected > 0 else None,
            "by distance": per_band,
        }
    )
    return out


def site_later_clearing(site: Site) -> dict[str, Any]:
    """Later clearing of forest the watch flags in 2020, by rate and later period, at one site."""
    from understory_core.alert_anatomy import site_inputs
    from understory_core.line_reading import recall_at_rate

    inputs = site_inputs(site)
    if "status" in inputs:
        return inputs
    stable, cleared, valid, score = (inputs[k] for k in ("stable", "cleared", "valid", "score"))
    prior = read_loss_share(site, *PRIOR)
    later = {name: read_loss_share(site, lo, hi) for name, (lo, hi) in LATER.items()}
    with np.errstate(invalid="ignore"):
        standing = (
            valid
            & (inputs["hansen"]["treecover2000"] >= MIN_TREECOVER_FOREST)
            & (np.nan_to_num(prior, nan=1.0) <= PRIOR_LOSS_SHARE)
        )
        cut = {name: np.nan_to_num(v, nan=0.0) >= MIN_LOSS_FRACTION for name, v in later.items()}
    bands = band_masks(distance_to_loss(prior))
    out: dict[str, Any] = {
        "site": site.name,
        "standing forest cells": int(standing.sum()),
        **{
            f"cut {name}, share of standing forest": round(float(c[standing].mean()), 5)
            for name, c in cut.items()
        },
        "rates": [],
    }
    for rate in RATES:
        threshold, found = recall_at_rate(score[cleared], score[stable], rate)
        flagged = score > threshold
        out["rates"].append(
            {
                "false alarm rate": rate,
                "2020 clearings found": round(found, 4),
                "standing forest flagged": round(float(flagged[standing].mean()), 5),
                **{
                    f"cut {name}, flagged in 2020": round(float(flagged[standing & c].mean()), 4)
                    for name, c in cut.items()
                },
                **{f"cut {name}": lift(flagged, c, standing, bands) for name, c in cut.items()},
            }
        )
    return out


def main(argv: list[str] | None = None) -> int:
    """Whether forest the watch flags in 2020 is cleared more often in 2021-2023."""
    import argparse
    import json
    from pathlib import Path

    from understory_core.public_coherence import SITES, SOURCES

    parser = argparse.ArgumentParser(prog="understory-later-clearing", description=main.__doc__)
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    parser.add_argument(
        "--sites", nargs="*", help="run only these sites and keep the others from the last run"
    )
    args = parser.parse_args(argv)
    summary = json.loads((args.dir / "summary.json").read_text())
    out = args.dir / "later-clearing.json"
    kept = {}
    if args.sites and out.exists():
        kept = {s["site"]: s for s in json.loads(out.read_text())["sites"]}
    rows = []
    for row in summary["sites"]:
        if args.sites and row["site"] not in args.sites:
            if row["site"] in kept:
                rows.append(kept[row["site"]])
            continue
        result = site_later_clearing(SITES[row["site"]])
        rows.append(result)
        line = [
            (
                r["false alarm rate"],
                {
                    k: (v.get("lift"), v.get("lift matched on distance"))
                    for k, v in r.items()
                    if isinstance(v, dict)
                },
            )
            for r in result.get("rates", [])
        ]
        print(f"{row['site']:20s} {line or result.get('status')}", flush=True)
    out.write_text(
        json.dumps(
            {
                "score": "two-signal watch (section 4.17), threshold on Hansen stable forest",
                "standing forest": (
                    f"at least {MIN_TREECOVER_FOREST:.0f} % canopy in 2000 and under "
                    f"{PRIOR_LOSS_SHARE:.0%} of the cell lost in 2001-2020"
                ),
                "cut later": f"at least {MIN_LOSS_FRACTION:.0%} of the cell lost in the period",
                "distance": "cells to the nearest cell with over 5 % lost in 2001-2020",
                "sites": rows,
                "sources": SOURCES,
            },
            indent=2,
        )
        + "\n"
    )
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
