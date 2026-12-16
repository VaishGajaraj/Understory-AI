"""Can one year of radar tell a recent clearing from an old one?

Section 4.21 of the whitepaper found that in managed forest a clearing
looks less open each year as the replanting grows, and has mostly closed
after 10-15 years. If that fading is regular, one year of Sentinel-1 data
can date a clearing roughly, with no archive of earlier images.

For every cell cleared in a single year from 2001 to 2019, it tests two
ways of reading age from the 2020 data, both fit on the western half of
the tile and scored on the eastern half:

* an openness score: for each season, the cell's rank among stable
  forest in 12-day VV coherence and in VH darkness, the larger of the
  two, averaged over the seasons. The score is cut into tenths on the
  west, each tenth is given its median year of loss, and the east is
  dated by the tenth it falls in;
* a straight-line fit of the year of loss on twelve values per cell:
  coherence, VH and VV backscatter in each of the four seasons.

For each it reports how well the age read off the east separates
clearings from 2016-2019 and from 2001-2010 (the area under the ROC
curve, 0.5 being chance), the median error in years and the share dated
within three years, against dating every eastern cell at the western
median year.

Hansen records the year tree cover was lost, not the year of planting,
and a clearing can be thinned or burned again, so this is a test of how
much the radar knows, not a dating product.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from understory_core.clearing_persistence import read_loss_by_year, year_masks
from understory_core.miss_anatomy import MIN_GROUP_CELLS
from understory_core.public_coherence import (
    DETECTION_INTERVAL_DAYS,
    MIN_TREECOVER_FOREST,
    STABLE,
    Site,
    loss_history_masks,
    read_gssic,
    read_hansen,
)
from understory_core.season_watch import stable_rank

SEASONS = ("winter", "spring", "summer", "fall")
RECENT = (2016, 2019)
OLD = (2001, 2010)
LAST_CLEARED = 2019
BINS = 10


def openness(
    coherence: dict[str, np.ndarray], vh: dict[str, np.ndarray], stable: np.ndarray
) -> np.ndarray:
    """Mean over seasons of the larger of the coherence rank and the VH-darkness rank."""
    per_season = []
    for s in coherence:
        coh = stable_rank(coherence[s], stable)
        dark = stable_rank(-vh[s], stable)
        with np.errstate(invalid="ignore"):
            per_season.append(np.fmax(coh, dark))
    stack = np.stack(per_season)
    with np.errstate(invalid="ignore"):
        counts = np.isfinite(stack).sum(axis=0)
        total = np.nansum(stack, axis=0)
        return np.where(counts > 0, total / np.maximum(counts, 1), np.nan)


def auc(positive: np.ndarray, negative: np.ndarray) -> float:
    """Chance a random positive scores above a random negative, ties counted half."""
    neg = np.sort(negative)
    lo = np.searchsorted(neg, positive, side="left")
    hi = np.searchsorted(neg, positive, side="right")
    return float(((lo + hi) / 2.0).sum() / (positive.size * neg.size))


def date_by_bins(
    train_score: np.ndarray, train_year: np.ndarray, test_score: np.ndarray
) -> np.ndarray:
    """Give each test cell the median training year of its score tenth."""
    edges = np.quantile(train_score, np.linspace(0, 1, BINS + 1)[1:-1])
    train_bin = np.searchsorted(edges, train_score, side="right")
    medians = np.array(
        [
            np.median(train_year[train_bin == b]) if (train_bin == b).any() else np.nan
            for b in range(BINS)
        ]
    )
    fallback = float(np.median(train_year))
    medians = np.where(np.isfinite(medians), medians, fallback)
    return medians[np.searchsorted(edges, test_score, side="right")]


def date_by_fit(train_x: np.ndarray, train_year: np.ndarray, test_x: np.ndarray) -> np.ndarray:
    """Least-squares straight-line fit of year on the columns of x, clipped to the years."""
    design = np.column_stack([np.ones(len(train_x)), train_x])
    coef, *_ = np.linalg.lstsq(design, train_year, rcond=None)
    guess = np.column_stack([np.ones(len(test_x)), test_x]) @ coef
    return np.clip(guess, train_year.min(), train_year.max())


def scored(guess: np.ndarray, year: np.ndarray, baseline_year: float) -> dict[str, Any]:
    """Errors in years for a dating, against a single baseline year, and its AUC."""
    error = np.abs(guess - year)
    baseline = np.abs(baseline_year - year)
    recent = (year >= RECENT[0]) & (year <= RECENT[1])
    old = (year >= OLD[0]) & (year <= OLD[1])
    out: dict[str, Any] = {}
    if recent.sum() >= MIN_GROUP_CELLS and old.sum() >= MIN_GROUP_CELLS:
        out["recent vs old, AUC"] = round(auc(guess[recent], guess[old]), 4)
    return {
        **out,
        "median error, years": round(float(np.median(error)), 2),
        "median error dating at the west median, years": round(float(np.median(baseline)), 2),
        "within 3 years": round(float((error <= 3).mean()), 4),
        "within 3 years, dating at the west median": round(float((baseline <= 3).mean()), 4),
    }


def held_out_dating(
    score: np.ndarray, x: np.ndarray, year: np.ndarray, west: np.ndarray
) -> dict[str, Any] | None:
    """Fit both datings on the west half and score them on the east half."""
    train, test = west, ~west
    if train.sum() < MIN_GROUP_CELLS or test.sum() < MIN_GROUP_CELLS:
        return None
    baseline_year = float(np.median(year[train]))
    return {
        "cells, west": int(train.sum()),
        "cells, east": int(test.sum()),
        "openness tenths": scored(
            date_by_bins(score[train], year[train], score[test]), year[test], baseline_year
        ),
        "straight-line fit": scored(
            date_by_fit(x[train], year[train], x[test]), year[test], baseline_year
        ),
    }


def site_ages(site: Site) -> dict[str, Any]:
    """Score every single-year clearing at one site and test how well 2020 radar dates it."""
    hansen = read_hansen(site)
    stable = loss_history_masks(hansen)[STABLE]
    coherence: dict[str, np.ndarray] = {}
    vh: dict[str, np.ndarray] = {}
    vv: dict[str, np.ndarray] = {}
    for s in SEASONS:
        coh = read_gssic(site, s, f"COH{DETECTION_INTERVAL_DAYS:02d}", "vv")
        amp_vh = read_gssic(site, s, "AMP", "vh")
        amp_vv = read_gssic(site, s, "AMP", "vv")
        if coh is None or amp_vh is None or amp_vv is None:
            return {"site": site.name, "status": f"no-data-{s}"}
        coherence[s], vh[s], vv[s] = coh, amp_vh, amp_vv
    score = openness(coherence, vh, stable)
    x = np.stack([*coherence.values(), *vh.values(), *vv.values()], axis=-1)
    with np.errstate(invalid="ignore"):
        forest_2000 = hansen["treecover2000"] >= MIN_TREECOVER_FOREST
    masks = year_masks(forest_2000, hansen["loss-any"], read_loss_by_year(site))
    year = np.zeros(score.shape, np.int16)
    for y, mask in masks.items():
        if y <= LAST_CLEARED:
            year[mask] = y
    cleared = (year > 0) & np.isfinite(score) & np.isfinite(x).all(axis=-1)
    recent = cleared & (year >= RECENT[0]) & (year <= RECENT[1])
    old = cleared & (year >= OLD[0]) & (year <= OLD[1])
    out: dict[str, Any] = {
        "site": site.name,
        "cells cleared 2001-2019": int(cleared.sum()),
        "cells, recent": int(recent.sum()),
        "cells, old": int(old.sum()),
    }
    if recent.sum() >= MIN_GROUP_CELLS and old.sum() >= MIN_GROUP_CELLS:
        out["recent vs old, AUC"] = round(auc(score[recent], score[old]), 4)
        out["median openness [stable, old, recent]"] = [
            round(float(np.nanmedian(score[m])), 4) for m in (stable, old, recent)
        ]
    cols = np.broadcast_to(np.arange(score.shape[1]), score.shape)
    west = cols < score.shape[1] // 2
    dated = held_out_dating(score[cleared], x[cleared], year[cleared].astype(float), west[cleared])
    if dated is not None:
        out["dating, west to east"] = dated
    return out


def main(argv: list[str] | None = None) -> int:
    """For each site, how well 2020 radar tells recent clearings from old ones."""
    import argparse
    import json
    from pathlib import Path

    from understory_core.public_coherence import SITES, SOURCES

    parser = argparse.ArgumentParser(prog="understory-harvest-age", description=main.__doc__)
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    args = parser.parse_args(argv)
    summary = json.loads((args.dir / "summary.json").read_text())
    rows = []
    for row in summary["sites"]:
        result = site_ages(SITES[row["site"]])
        rows.append(result)
        fit = result.get("dating, west to east", {}).get("straight-line fit", {})
        print(
            f"{row['site']:20s} openness AUC {result.get('recent vs old, AUC')}"
            f" fit AUC {fit.get('recent vs old, AUC')}"
            f" within 3 years {fit.get('within 3 years')}"
            f" vs {fit.get('within 3 years, dating at the west median')}",
            flush=True,
        )
    out = args.dir / "harvest-age.json"
    out.write_text(
        json.dumps(
            {
                "interval_days": DETECTION_INTERVAL_DAYS,
                "openness": "mean over seasons of max(coherence rank, VH-darkness rank) "
                "against stable forest",
                "straight-line fit": "year of loss on coherence, VH and VV dB in each season",
                "recent": list(RECENT),
                "old": list(OLD),
                "sites": rows,
                "sources": SOURCES,
            },
            indent=2,
        )
        + "\n"
    )
    print(f"wrote {out}")
    return 0
