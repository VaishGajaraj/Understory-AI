"""Fit the decorrelation priors to real C-band coherence, and run gate 4 on it.

The built-in per-class decay times and ceilings in
``understory_core.decorrelation.CLASS_PRIORS`` are uncited placeholders
(section 7 of the whitepaper), and ``understory-priors fit`` has so far had
no real stack to replace them from. The public Sentinel-1 coherence data set
gives each season's median coherence at 6, 12, 18, 24, 36 and 48 days, which
is a stack of pairs with known temporal baselines. This module feeds it to
:func:`understory_core.priors.fit_priors` unchanged, one stack per season and
one for the whole year, with WorldCover classes as the land-cover map and
tree cover restricted to Hansen's stable forest so 2020 clearings do not
count as forest.

Two caveats travel with the numbers. They are C-band (5.6 cm), where forest
decorrelates far faster than at NISAR's L-band, so they are a lower bound on
L-band decay times, not a substitute for them. And each value is a seasonal
median over many pairs, so the spread across a year's stack is between
seasons, not between single pairs. Perpendicular baselines are not in the
data set; Sentinel-1's orbital tube keeps them to a few hundred metres, so
the geometric term is set to 1.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from understory_core.priors import PriorSet, fit_priors
from understory_core.public_coherence import (
    INTERVALS_DAYS,
    SEASONS,
    STABLE,
    WORLDCOVER_CLASSES,
    Site,
    loss_history_masks,
    read_gssic,
    read_hansen,
    read_worldcover,
)

LOOKS = 324  # the data set's minimum (Kellndorfer et al. 2022)
FOREST = "tree-cover"
FOREST_CODE = 10


def class_masks(worldcover: np.ndarray, stable_forest: np.ndarray) -> dict[str, np.ndarray]:
    """One mask per WorldCover class present; tree cover only where Hansen says stable forest."""
    masks = {}
    for code, name in WORLDCOVER_CLASSES.items():
        mask = worldcover == code
        if code == FOREST_CODE:
            mask &= stable_forest
        if mask.any():
            masks[name] = mask
    return masks


def season_stack(site: Site, season: str) -> tuple[np.ndarray, list[float]] | None:
    """The season's coherence at every interval present, as a (pair, y, x) stack."""
    layers, days = [], []
    for interval in INTERVALS_DAYS:
        layer = read_gssic(site, season, f"COH{interval:02d}")
        if layer is not None:
            layers.append(layer)
            days.append(float(interval))
    if len(layers) < 2:
        return None
    return np.stack(layers), days


def fit(
    stack: np.ndarray, days: list[float], masks: dict[str, np.ndarray], version: str
) -> PriorSet:
    """Run the project's own prior fit on one stack."""
    return fit_priors(
        stack,
        masks,
        temporal_baseline_days=days,
        b_perp_m=[0.0] * len(days),
        looks=LOOKS,
        version=version,
        source=(
            "Sentinel-1 seasonal median VV coherence 2019-2020 (Kellndorfer et al. 2022, "
            "doi:10.1038/s41597-022-01189-6), WorldCover 2020 classes, tree cover limited "
            "to Hansen stable forest; C-band, not L-band"
        ),
    )


def forest_summary(priors: PriorSet) -> dict[str, Any]:
    """The forest class's fitted numbers and how they were obtained."""
    record = next((f for f in priors.fits if f.land_cover_class == FOREST), None)
    if record is None:
        return {"status": "no-forest"}
    prior = priors.classes[FOREST]
    return {
        "tau (days)": prior.tau_days,
        "ceiling": prior.ceiling,
        "tau fitted": record.tau_fitted,
        "note": record.tau_note,
        "rmse (log)": record.rmse_log,
        "share of forest at the estimator floor, shortest pair": (
            record.fraction_near_floor_shortest
        ),
        "median coherence by interval": {
            f"{d:g}": round(
                float(np.median([p.median for p in record.pairs if p.temporal_baseline_days == d])),
                3,
            )
            for d in sorted({p.temporal_baseline_days for p in record.pairs})
        },
        "gate 4": priors.gate4,
    }


def site_priors(site: Site) -> tuple[dict[str, Any], PriorSet | None]:
    """Per-season forest fits and the whole-year prior set for one site."""
    worldcover = read_worldcover(site)
    stable = loss_history_masks(read_hansen(site))[STABLE]
    masks = class_masks(worldcover, stable)
    seasons: dict[str, Any] = {}
    year_layers: list[np.ndarray] = []
    year_days: list[float] = []
    for season in SEASONS:
        found = season_stack(site, season)
        if found is None:
            seasons[season] = {"status": "too-few-intervals"}
            continue
        stack, days = found
        seasons[season] = forest_summary(fit(stack, days, masks, f"{site.name}-{season}"))
        year_layers.extend(stack)
        year_days.extend(days)
    if not year_layers:
        return {"site": site.name, "status": "no-coherence"}, None
    year = fit(np.stack(year_layers), year_days, masks, f"c-band-gssic-2020-{site.name}")
    classes = {
        name: {"tau (days)": prior.tau_days, "ceiling": prior.ceiling}
        for name, prior in year.classes.items()
        if any(f.land_cover_class == name for f in year.fits)
    }
    return {
        "site": site.name,
        "by season, forest": seasons,
        "whole year, forest": forest_summary(year),
        "whole year, every class fitted": classes,
    }, year


def main(argv: list[str] | None = None) -> int:
    """Fit decorrelation priors and run gate 4 on the public C-band coherence."""
    import argparse
    import json
    from pathlib import Path

    from understory_core.priors import save_priors
    from understory_core.public_coherence import SITES, SOURCES

    parser = argparse.ArgumentParser(prog="understory-cband-priors", description=main.__doc__)
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    parser.add_argument("--priors-dir", type=Path, default=Path("priors/c-band-gssic-2020"))
    args = parser.parse_args(argv)
    summary = json.loads((args.dir / "summary.json").read_text())
    rows = []
    for row in summary["sites"]:
        result, year = site_priors(SITES[row["site"]])
        rows.append(result)
        if year is not None:
            save_priors(year, args.priors_dir / f"{row['site']}.yaml")
        forest = result.get("whole year, forest", {})
        print(
            f"{row['site']:20s} tau {forest.get('tau (days)')} ceiling {forest.get('ceiling')} "
            f"gate4 {forest.get('gate 4')} seasons "
            f"{ {s: v.get('tau (days)') for s, v in result.get('by season, forest', {}).items()} }",
            flush=True,
        )
    out = args.dir / "cband-priors.json"
    out.write_text(
        json.dumps(
            {
                "looks": LOOKS,
                "model": "ceiling * exp(-dt / tau), fitted to de-biased class medians",
                "forest": "WorldCover tree cover that Hansen records as stable forest",
                "sites": rows,
                "sources": SOURCES,
            },
            indent=2,
        )
        + "\n"
    )
    print(f"wrote {out}")
    return 0
