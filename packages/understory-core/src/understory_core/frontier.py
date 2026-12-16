"""How much of a year's new clearing lies close to earlier clearing?

Section 4.12 of the whitepaper finds that most 2020 clearing sits within
about 180 m of loss recorded before 2020. If that holds, a monitoring
programme with limited attention can cover most new clearing by watching a
narrow band around existing clearings. This module measures the trade from
public labels alone, with no radar: for a band of a given width around all
loss recorded before a target year, what share of the target year's
clearing falls inside it, and what share of the forest still standing does
the band cover?

Everything is area-weighted on the coherence grid (~90 m cells): a cell
counts by the share of it that Hansen records as lost in the target year,
and by the share of it still forested, for cells with at least 70 % canopy
in 2000. The test is run for two target years, 2020 and 2021, each using
only loss from earlier years, so the second year is an out-of-sample check
that the pattern is not a one-year accident.

This is an area-level description of where clearing happens, not a
prediction for any place or a statement about who clears.
"""

from __future__ import annotations

import warnings
from typing import Any

import numpy as np
from rasterio.enums import Resampling

from understory_core.public_coherence import (
    HANSEN_BASE,
    MIN_TREECOVER_FOREST,
    Site,
    _resample_to_site,
    cell_area_ha,
    hansen_tile,
)

TARGET_YEARS = (2020, 2021)
BAND_CELLS = (1, 2, 3, 5, 10, 20)  # band widths, in ~90 m cells
PRIOR_LOSS_SHARE = 0.05


def _lossyear_url(site: Site) -> str:
    west, _, _, north = site.bounds
    tile = hansen_tile(north - 1e-6, west + 1e-6)
    return f"{HANSEN_BASE}/Hansen_GFC-2023-v1.11_lossyear_{tile}.tif"


def read_loss_share(site: Site, first: int, last: int) -> np.ndarray:
    """Share of each coherence cell Hansen records as lost from ``first`` to ``last`` (years)."""
    lo, hi = first - 2000, last - 2000
    return _resample_to_site(
        _lossyear_url(site),
        site,
        Resampling.average,
        transform_values=lambda year: ((year >= lo) & (year <= hi)).astype(np.float32),
    )


def read_treecover(site: Site) -> np.ndarray:
    """Cell-mean tree cover in 2000, percent."""
    west, _, _, north = site.bounds
    tile = hansen_tile(north - 1e-6, west + 1e-6)
    url = f"{HANSEN_BASE}/Hansen_GFC-2023-v1.11_treecover2000_{tile}.tif"
    return _resample_to_site(url, site, Resampling.average)


def coverage_curve(
    forest: np.ndarray, prior: np.ndarray, target: np.ndarray, *, cell_ha: float
) -> dict[str, Any]:
    """Share of target-year clearing and of standing forest within each band of earlier loss."""
    from scipy import ndimage

    prior = np.nan_to_num(prior, nan=0.0)
    target = np.nan_to_num(target, nan=0.0)
    standing = np.where(forest, np.clip(1.0 - prior, 0.0, 1.0), 0.0)
    cleared = np.where(forest, target, 0.0)
    distance = np.asarray(
        ndimage.distance_transform_edt(~(prior > PRIOR_LOSS_SHARE)), dtype=np.float64
    )
    total_cleared = float(cleared.sum())
    total_standing = float(standing.sum())
    rows = []
    for width in BAND_CELLS:
        band = distance <= width
        clearing_share = float(cleared[band].sum()) / total_cleared if total_cleared else None
        forest_share = float(standing[band].sum()) / total_standing if total_standing else None
        rows.append(
            {
                "band_cells": width,
                "share_of_clearing": None if clearing_share is None else round(clearing_share, 4),
                "share_of_standing_forest": None
                if forest_share is None
                else round(forest_share, 4),
                "concentration": (
                    round(clearing_share / forest_share, 2)
                    if clearing_share is not None and forest_share
                    else None
                ),
            }
        )
    return {
        "cleared_ha": round(total_cleared * cell_ha, 1),
        "standing_forest_ha": round(total_standing * cell_ha, 1),
        "bands": rows,
    }


def site_frontier(site: Site) -> dict[str, Any]:
    """Coverage curves at one site for each target year."""
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", category=RuntimeWarning)
        forest = read_treecover(site) >= MIN_TREECOVER_FOREST
    cell_ha = cell_area_ha(site.lat_top - 0.5)
    years = {}
    for year in TARGET_YEARS:
        prior = read_loss_share(site, 2001, year - 1)
        target = read_loss_share(site, year, year)
        years[str(year)] = coverage_curve(forest, prior, target, cell_ha=cell_ha)
    return {"site": site.name, "cell_area_ha": round(cell_ha, 3), "years": years}


def main(argv: list[str] | None = None) -> int:
    """Measure, at every scored site, how much new clearing lies near earlier clearing."""
    import argparse
    import json
    from pathlib import Path

    from understory_core.public_coherence import SITES, SOURCES

    parser = argparse.ArgumentParser(prog="understory-frontier", description=main.__doc__)
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    args = parser.parse_args(argv)
    summary = json.loads((args.dir / "summary.json").read_text())
    rows = []
    for row in summary["sites"]:
        result = site_frontier(SITES[row["site"]])
        rows.append(result)
        print(
            f"{row['site']:22s} "
            + "  ".join(
                f"{y}: "
                + " ".join(
                    f"{b['band_cells']}:{b['share_of_clearing']}/{b['share_of_standing_forest']}"
                    for b in r["bands"]
                    if b["band_cells"] in (2, 5, 10)
                )
                for y, r in result["years"].items()
            )
        )
    out = args.dir / "frontier.json"
    out.write_text(
        json.dumps(
            {
                "target_years": list(TARGET_YEARS),
                "band_cells": list(BAND_CELLS),
                "prior_loss_share": PRIOR_LOSS_SHARE,
                "min_treecover_2000": MIN_TREECOVER_FOREST,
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
