"""How long does a clearing stay visible to C-band radar?

Sections 4.8 and 4.10 of the whitepaper found that in some forests a 2020
clearing stands out in June-August and has faded by the end of the year.
This module asks the same question over two decades: for every year of
loss Hansen records from 2001 to 2023, it takes the cells cleared that
year and no other, and reports the share that still looks open in 2020.

A cell looks open in a season when its 12-day coherence is higher, or its
VH backscatter darker, than 99 % of stable forest in that season, the test
of section 4.20. On stable forest that flags about 2 % by construction.
Forest cut in 2021-2023, still standing in 2020, is the control.

"Still looks open" is about the radar, not the ground: a clearing that has
become wet pasture can look like forest at C-band, so a cohort that fades
may have regrown or may only have become radar-dark.
"""

from __future__ import annotations

from typing import Any

import numpy as np
from rasterio.enums import Resampling

from understory_core.miss_anatomy import MIN_GROUP_CELLS, opened_early
from understory_core.public_coherence import (
    DETECTION_INTERVAL_DAYS,
    HANSEN_BASE,
    MIN_LOSS_FRACTION,
    MIN_TREECOVER_FOREST,
    STABLE,
    Site,
    _resample_to_site,
    hansen_tile,
    loss_history_masks,
    read_gssic,
    read_hansen,
)

FIRST_YEAR, LAST_YEAR = 2001, 2023
SEASONS_READ = ("winter", "summer")
# Groups of loss years, by age at the start of the coherence year (Dec 2019).
COHORTS = {
    "2019": (2019, 2019),
    "2016-2018": (2016, 2018),
    "2011-2015": (2011, 2015),
    "2001-2010": (2001, 2010),
    "2021-2023, not yet cut": (2021, 2023),
}
SOLE_LOSS_SLACK = 0.1  # other loss years may touch at most this share of the cell


def read_loss_by_year(site: Site) -> dict[int, np.ndarray]:
    """Share of each coherence cell Hansen records as lost in each year 2001-2023."""
    west, _, _, north = site.bounds
    tile = hansen_tile(north - 1e-6, west + 1e-6)
    url = f"{HANSEN_BASE}/Hansen_GFC-2023-v1.11_lossyear_{tile}.tif"

    def only(code: int):
        return lambda year: (year == code).astype(np.float32)

    return {
        y: _resample_to_site(url, site, Resampling.average, transform_values=only(y - 2000))
        for y in range(FIRST_YEAR, LAST_YEAR + 1)
    }


def year_masks(
    forest_2000: np.ndarray, loss_any: np.ndarray, by_year: dict[int, np.ndarray]
) -> dict[int, np.ndarray]:
    """Cells that were forest in 2000 and lost at least half their pixels in one year only."""
    with np.errstate(invalid="ignore"):
        return {
            y: forest_2000 & (share >= MIN_LOSS_FRACTION) & ((loss_any - share) <= SOLE_LOSS_SLACK)
            for y, share in by_year.items()
        }


def open_by_year(
    early: np.ndarray, masks: dict[int, np.ndarray], valid: np.ndarray
) -> dict[int, list[float | int]]:
    """[cells, share open] for each loss year with enough cells."""
    out: dict[int, list[float | int]] = {}
    for y, mask in masks.items():
        cells = mask & valid
        n = int(cells.sum())
        if n >= MIN_GROUP_CELLS:
            out[y] = [n, round(float(early[cells].mean()), 4)]
    return out


def cohorts(by_year: dict[int, list[float | int]]) -> dict[str, float]:
    """Cell-weighted open share over each group of loss years that has data."""
    out: dict[str, float] = {}
    for name, (lo, hi) in COHORTS.items():
        rows = [by_year[y] for y in range(lo, hi + 1) if y in by_year]
        n = sum(int(r[0]) for r in rows)
        if n >= MIN_GROUP_CELLS:
            out[name] = round(sum(r[0] * r[1] for r in rows) / n, 4)
    return out


def site_persistence(site: Site) -> dict[str, Any]:
    """Share of each year's clearings that still looks open in 2020, by season."""
    hansen = read_hansen(site)
    stable = loss_history_masks(hansen)[STABLE]
    with np.errstate(invalid="ignore"):
        forest_2000 = hansen["treecover2000"] >= MIN_TREECOVER_FOREST
    masks = year_masks(forest_2000, hansen["loss-any"], read_loss_by_year(site))
    out: dict[str, Any] = {"site": site.name}
    for season in SEASONS_READ:
        coherence = read_gssic(site, season, f"COH{DETECTION_INTERVAL_DAYS:02d}", "vv")
        vh = read_gssic(site, season, "AMP", "vh")
        if coherence is None or vh is None:
            out[season] = {"status": "missing"}
            continue
        valid = np.isfinite(coherence) & np.isfinite(vh)
        early = opened_early(coherence, vh, stable)
        by_year = open_by_year(early, masks, valid)
        out[season] = {
            "chance, stable forest": round(float(early[stable & valid].mean()), 4),
            "cohorts": cohorts(by_year),
            "by year [cells, open share]": {str(y): v for y, v in by_year.items()},
        }
    return out


def main(argv: list[str] | None = None) -> int:
    """For each year of loss since 2001, the share of its clearings that looks open in 2020."""
    import argparse
    import json
    from pathlib import Path

    from understory_core.public_coherence import SITES, SOURCES

    parser = argparse.ArgumentParser(
        prog="understory-clearing-persistence", description=main.__doc__
    )
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    args = parser.parse_args(argv)
    summary = json.loads((args.dir / "summary.json").read_text())
    rows = []
    for row in summary["sites"]:
        result = site_persistence(SITES[row["site"]])
        rows.append(result)
        print(f"{row['site']:20s} winter {result.get('winter', {}).get('cohorts')}", flush=True)
    out = args.dir / "clearing-persistence.json"
    out.write_text(
        json.dumps(
            {
                "interval_days": DETECTION_INTERVAL_DAYS,
                "open_test": "coherence higher or VH darker than 99 % of stable forest",
                "seasons": {"winter": "Dec 2019 - Feb 2020", "summer": "Jun - Aug 2020"},
                "cohorts": {k: list(v) for k, v in COHORTS.items()},
                "sites": rows,
                "sources": SOURCES,
            },
            indent=2,
        )
        + "\n"
    )
    print(f"wrote {out}")
    return 0
