"""How much of coherence's weak showing is the measurement, not the forest?

Ceccherini et al. (2026) found that 12-day Sentinel-1 coherence catches about
41 % of tree loss in Estonia, and this project's own watch catches about a
third of 2020 clearing at its twelve sites. Part of that may be physics
(forest that has lost all its coherence after 12 days looks like a clearing
that has lost it too) and part may be measurement: coherence is estimated
from a small patch of pixels, and that estimate never reads zero. Ground with
nothing in common between the two images still reads a little above zero,
and the fewer independent samples in the patch, the higher that floor.

This module measures the floor at each site from the data itself, over open
water, which keeps nothing from one image to the next. It then asks, for
each 2020 season's 12-day coherence:

1. where does the floor sit, and how many independent samples ("looks")
   does it imply;
2. what share of stable forest and of 2020 clearing reads inside the floor,
   that is, no higher than the top 5 % of open water;
3. what share of 2020 clearings never rises above the floor in any growing
   season. Those clearings cannot be told from "no coherence at all" with
   this estimate. A sharper estimate (more looks, or NISAR's own pairs)
   could only help there. Everything above the floor that the watch still
   misses is lost to the forest's own spread, which a better estimate of
   the same signal would not fix.

Two facts about the data set shape the method (Kellndorfer et al. 2022,
Scientific Data 9:73):

- Each value is a seasonal median of the season's 12-day pairs. The median
  of a median of single-pair values sits at the single-pair median, so the
  floor is read with the exact median of the zero-coherence distribution,
  not its mean: with L looks, |gamma|^2 over decorrelated ground follows
  Beta(1, L - 1), so its median is ``1 - 2 ** (-1 / (L - 1))``.
- Values are stored in steps of 0.01 (``DN = rho * 100``; DN 0 means no
  data). Quantiles are read with the usual interpolation for grouped data,
  assuming each step holds values within half a step of it (rounding). If the
  archive truncated instead, every value sits half a step higher; the looks
  under that reading are reported too.

The estimator also widens its window where coherence is low (3x3 up to 9x9
pixels, nominal looks 324 to 1,764), so the floor measured over water is the
floor of the widest window. Forest that reads low gets the same wide window,
so the water floor is the right floor for it; that is the data paper's
description, not something checked here.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np

from understory_core.public_coherence import (
    CLEARING,
    HANSEN_BASE,
    SEASONS,
    STABLE,
    Site,
    _resample_to_site,
    hansen_tile,
    loss_history_masks,
    read_gssic,
    read_hansen,
)

STEP = 0.01  # coherence storage step in the data set
INTERVAL = "COH12"
GROWING = ("spring", "summer", "fall")
WATER_CODE = 2  # Hansen datamask: 1 land, 2 permanent water
ERODE_CELLS = 2  # keep water at least this many cells from any shore
MIN_WATER_CELLS = 1000  # fewest open-water cells to read a floor from
MIN_CLASS_CELLS = 200  # fewest forest or clearing cells to report a share
FLOOR_QUANTILE = 0.95  # "inside the floor": no higher than open water's top 5 %
NOT_DECORRELATED = 0.05  # a water median above this is not open water (ice, mixing)


def grouped_quantile(values: np.ndarray, q: float, step: float = STEP) -> float | None:
    """Quantile of values stored on a grid of ``step``, interpolated within the step.

    Each stored value k * step is taken to stand for values from (k - 1/2) * step
    to (k + 1/2) * step. Returns None for an empty sample.
    """
    v = np.asarray(values, dtype=np.float64)
    v = v[np.isfinite(v)]
    if v.size == 0:
        return None
    if not 0.0 <= q <= 1.0:
        raise ValueError(f"q must be in [0, 1], got {q}")
    codes = np.rint(v / step).astype(np.int64)
    levels, counts = np.unique(codes, return_counts=True)
    target = q * v.size
    before = 0
    for level, count in zip(levels, counts, strict=True):
        if before + count >= target:
            lower = (level - 0.5) * step
            return float(lower + (target - before) / count * step)
        before += count
    return float((levels[-1] + 0.5) * step)


def zero_coherence_median(looks: float) -> float:
    """Median of |gamma_hat| over ground with no coherence, at ``looks`` looks."""
    if looks <= 1.0:
        raise ValueError(f"looks must exceed 1, got {looks}")
    return math.sqrt(1.0 - 2.0 ** (-1.0 / (looks - 1.0)))


def looks_from_zero_median(median: float) -> float:
    """Invert :func:`zero_coherence_median`: the looks that put the median at ``median``."""
    if not 0.0 < median < 1.0:
        raise ValueError(f"median must be in (0, 1), got {median}")
    return 1.0 + math.log(2.0) / -math.log(1.0 - median * median)


def open_water(water_share: np.ndarray, erode: int = ERODE_CELLS) -> np.ndarray:
    """Cells that are all water and at least ``erode`` cells from any non-water cell."""
    from scipy import ndimage

    whole = np.nan_to_num(water_share, nan=0.0) >= 0.999
    if erode <= 0:
        return whole
    return np.asarray(ndimage.binary_erosion(whole, iterations=erode, border_value=0))


def floor_of(water: np.ndarray) -> dict[str, Any]:
    """The floor read from open-water coherence values, and the looks it implies."""
    v = np.asarray(water, dtype=np.float64)
    v = v[np.isfinite(v)]
    out: dict[str, Any] = {"open-water cells": int(v.size)}
    if v.size < MIN_WATER_CELLS:
        out["status"] = "too little open water"
        return out
    median = grouped_quantile(v, 0.5)
    top = grouped_quantile(v, FLOOR_QUANTILE)
    assert median is not None and top is not None
    out["median"] = round(median, 4)
    out["95th percentile"] = round(top, 4)
    if median > NOT_DECORRELATED:
        out["status"] = "water not decorrelated (ice or shore mixing)"
        return out
    out["looks implied, values rounded"] = round(looks_from_zero_median(median), 0)
    out["looks implied, values truncated"] = round(looks_from_zero_median(median + STEP / 2), 0)
    return out


def share_inside(values: np.ndarray, cells: np.ndarray, top: float) -> float | None:
    """Share of ``cells`` with a finite value no higher than ``top``."""
    v = values[cells]
    v = v[np.isfinite(v)]
    if v.size < MIN_CLASS_CELLS:
        return None
    return round(float((v <= top).mean()), 4)


def read_open_water(site: Site) -> np.ndarray:
    """Open-water cells on the site grid, from the Hansen datamask."""
    west, _, _, north = site.bounds
    tile = hansen_tile(north - 1e-6, west + 1e-6)
    url = f"{HANSEN_BASE}/Hansen_GFC-2023-v1.11_datamask_{tile}.tif"
    from rasterio.enums import Resampling

    share = _resample_to_site(
        url,
        site,
        Resampling.average,
        transform_values=lambda m: (m == WATER_CODE).astype(np.float32),
    )
    return open_water(share)


def site_water_floor(site: Site) -> dict[str, Any]:
    """The floor over the site's own open water, season by season, with the values kept."""
    water = read_open_water(site)
    out: dict[str, Any] = {"open-water cells": int(water.sum()), "seasons": {}, "values": {}}
    for season in SEASONS:
        coh = read_gssic(site, season, INTERVAL)
        if coh is None:
            out["seasons"][season] = {"status": "no data"}
            continue
        floor = floor_of(coh[water])
        out["seasons"][season] = floor
        if "status" not in floor:
            v = coh[water]
            out["values"][season] = v[np.isfinite(v)]
    return out


def site_against_floor(site: Site, top: float) -> dict[str, Any]:
    """Where stable forest and 2020 clearing sit against a floor ``top``, season by season."""
    masks = loss_history_masks(read_hansen(site))
    stable, cleared = masks[STABLE], masks[CLEARING]
    seasons: dict[str, Any] = {}
    never_above = np.ones(stable.shape, bool)
    ever_above = np.zeros(stable.shape, bool)
    seen = np.zeros(stable.shape, bool)
    for season in SEASONS:
        coh = read_gssic(site, season, INTERVAL)
        if coh is None:
            seasons[season] = {"status": "no data"}
            continue
        row: dict[str, Any] = {}
        for name, cells in (("stable forest", stable), ("2020 clearing", cleared)):
            v = coh[cells]
            v = v[np.isfinite(v)]
            median = grouped_quantile(v, 0.5)
            row[name] = {
                "cells": int(v.size),
                "median": None if median is None else round(median, 4),
                "share inside the floor": share_inside(coh, cells, top),
            }
        if season in GROWING:
            finite = np.isfinite(coh)
            seen |= finite
            never_above &= ~finite | (coh <= top)
            ever_above |= finite & (coh > top)
        seasons[season] = row
    out: dict[str, Any] = {"seasons": seasons}
    n_cleared = int((cleared & seen).sum())
    n_stable = int((stable & seen).sum())
    if n_cleared >= MIN_CLASS_CELLS:
        hidden = cleared & seen & never_above
        out["2020 clearings never above the floor"] = round(float(hidden.sum() / n_cleared), 4)
    if n_stable >= MIN_CLASS_CELLS:
        out["stable forest above the floor in some growing season"] = round(
            float((stable & ever_above).sum() / n_stable), 4
        )
    return out


def pooled_floor(values: list[np.ndarray]) -> dict[str, Any]:
    """One floor from open water pooled across sites and seasons."""
    pooled = np.concatenate(values) if values else np.array([])
    floor = floor_of(pooled)
    floor["site seasons pooled"] = len(values)
    return floor


def main(argv: list[str] | None = None) -> int:
    """Measure the coherence floor over open water at every site, and place forest against it."""
    import argparse
    import json
    from pathlib import Path

    from understory_core.public_coherence import SITES, SOURCES

    parser = argparse.ArgumentParser(prog="understory-coherence-floor", description=main.__doc__)
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    args = parser.parse_args(argv)
    order = [s["site"] for s in json.loads((args.dir / "summary.json").read_text())["sites"]]
    out = args.dir / "coherence-floor.json"
    water = {name: site_water_floor(SITES[name]) for name in order}
    pooled = pooled_floor([v for w in water.values() for v in w["values"].values()])
    top = pooled["95th percentile"]
    rows = []
    for name in order:
        row = {
            "site": name,
            "open-water cells": water[name]["open-water cells"],
            "own floor": water[name]["seasons"],
            **site_against_floor(SITES[name], top),
        }
        rows.append(row)
        print(f"{name:20s} {json.dumps(row)}", flush=True)
    out.write_text(
        json.dumps(
            {
                "question": "how much of coherence's weak showing is the measurement floor",
                "coherence": "Sentinel-1 VV 12-day seasonal median, Dec 2019 to Nov 2020 (GSSIC)",
                "open water": f"Hansen datamask water, whole cells, {ERODE_CELLS} cells from shore",
                "inside the floor": f"no higher than the {int(FLOOR_QUANTILE * 100)}th percentile "
                "of open water pooled across the sites and seasons that have it",
                "pooled floor": pooled,
                "looks": "inverting the median of |gamma| at zero coherence, "
                "1 - 2^(-1/(L-1)) for |gamma|^2",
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
