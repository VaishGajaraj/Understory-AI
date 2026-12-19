"""How much known-stable forest does a region need to set its own threshold?

Section 4.6 of the whitepaper finds that a detector's threshold does not
carry from one forest to another: set for 1 % false alarms where it was
fitted, it gives anywhere from 0 % to 92 % at a new site. The fix is to set
the threshold locally, against forest known to be standing. That needs
someone to mark such forest, so the practical question is how much.

This module answers it on real data. At each site, in its best season, it
draws a square patch of known-stable forest, sets the threshold at the 99th
percentile of the patch's 12-day coherence, and measures the false-alarm
rate that threshold actually gives over all of the site's stable forest,
and the share of 2020 clearings it finds. It repeats that for many patch
positions and sizes. For comparison it also draws the same number of
stable cells scattered at random across the tile, which is what a
labelling effort spread over the whole region would give.

Patch sizes are in cells; areas are reported in hectares and km². Ties at
the threshold are counted in proportion, as in ``recall_at_rate``, so a
patch whose values all sit on a few 0.01 steps is not judged unfairly.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from understory_core.public_coherence import (
    CLEARING,
    DETECTION_INTERVAL_DAYS,
    STABLE,
    Site,
    cell_area_ha,
    loss_history_masks,
    read_gssic,
    read_hansen,
)

TARGET_FALSE_ALARM_RATE = 0.01
PATCH_SIDES = (5, 10, 20, 40, 80, 160)  # cells
PLACEMENTS = 200
# A design that fits fewer times than this gives no stable percentiles: Georgia's
# pine has room for 64 non-overlapping stable patches once in 200 tries.
MIN_PLACEMENTS = 20
SPREAD_PATCHES = (4, 16, 64)  # number of 10 x 10-cell patches spread across the tile
SPREAD_SIDE = 10
DISTANCE_BANDS = ((0, 2), (2, 5), (5, 10), (10, 20), (20, None))  # cells to the nearest loss
MIN_STABLE_SHARE = 0.5  # a patch must be at least half stable forest
TOLERANCE = (0.005, 0.02)  # realised false alarms within a factor of two of 1 %


def calibrate(reference: np.ndarray, rate: float = TARGET_FALSE_ALARM_RATE) -> tuple[float, float]:
    """Threshold and tie share from a stable-forest sample: flag above, and that share of ties.

    The threshold is a value of the sample (the inverted-CDF quantile), so the
    tie share makes the in-sample rate exact. Linear interpolation would put
    the threshold between two values when the quantile falls between them,
    leave no ties to share, and flag more than ``rate`` of a small sample (4 %
    of 25 cells at 1 %). On large coherence samples, stored in 0.01 steps, the
    quantile falls inside a run of ties and both give the same threshold.
    """
    if reference.size == 0:
        raise ValueError("cannot set a threshold on an empty reference sample")
    threshold = float(np.quantile(reference, 1 - rate, method="inverted_cdf"))
    above = float((reference > threshold).mean())
    tied = float((reference == threshold).mean())
    share = 0.0 if tied == 0 else min(1.0, max(0.0, (rate - above) / tied))
    return threshold, share


def rounded(value: float, places: int) -> float | None:
    """Rounded for a result file; None (JSON null) where the value is NaN, as over no cells."""
    return None if np.isnan(value) else round(value, places)


def flagged_share(values: np.ndarray, threshold: float, share: float) -> float:
    """Expected share of ``values`` flagged by a threshold with ties counted in proportion."""
    if values.size == 0:
        return float("nan")
    return float((values > threshold).mean()) + share * float((values == threshold).mean())


def patch_trials(
    layer: np.ndarray,
    stable: np.ndarray,
    cleared: np.ndarray,
    side: int,
    *,
    placements: int = PLACEMENTS,
    rng: np.random.Generator,
) -> dict[str, Any]:
    """Realised false alarms and recall for square patches and for scattered samples."""
    ok = np.isfinite(layer)
    stable_ok = stable & ok
    neg_all = layer[stable_ok]
    pos_all = layer[cleared & ok]
    h, w = layer.shape
    if side > min(h, w):
        return {"status": "patch-larger-than-tile"}
    patch_fa, patch_recall, sizes = [], [], []
    tries = 0
    while len(patch_fa) < placements and tries < placements * 20:
        tries += 1
        y = int(rng.integers(0, h - side + 1))
        x = int(rng.integers(0, w - side + 1))
        window = stable_ok[y : y + side, x : x + side]
        if window.mean() < MIN_STABLE_SHARE:
            continue
        reference = layer[y : y + side, x : x + side][window]
        threshold, share = calibrate(reference)
        patch_fa.append(flagged_share(neg_all, threshold, share))
        patch_recall.append(flagged_share(pos_all, threshold, share))
        sizes.append(reference.size)
    if not patch_fa:
        return {"status": "no-stable-patch"}
    if len(patch_fa) < MIN_PLACEMENTS:
        return {"side_cells": side, "placements": len(patch_fa), "status": "too-few-placements"}
    n = int(np.median(sizes))
    scatter_fa = []
    for _ in range(placements):
        reference = rng.choice(neg_all, size=min(n, neg_all.size), replace=False)
        threshold, share = calibrate(reference)
        scatter_fa.append(flagged_share(neg_all, threshold, share))
    pfa, prc, sfa = np.array(patch_fa), np.array(patch_recall), np.array(scatter_fa)
    lo, hi = TOLERANCE
    return {
        "side_cells": side,
        "placements": len(pfa),
        "median_stable_cells": n,
        "patch": {
            "false_alarm_p10_p50_p90": [
                round(float(v), 4) for v in np.quantile(pfa, [0.1, 0.5, 0.9])
            ],
            "share_within_tolerance": round(float(((pfa >= lo) & (pfa <= hi)).mean()), 3),
            "recall_p10_p50_p90": [rounded(float(v), 4) for v in np.quantile(prc, [0.1, 0.5, 0.9])],
        },
        "scattered": {
            "false_alarm_p10_p50_p90": [
                round(float(v), 4) for v in np.quantile(sfa, [0.1, 0.5, 0.9])
            ],
            "share_within_tolerance": round(float(((sfa >= lo) & (sfa <= hi)).mean()), 3),
        },
    }


def spread_trials(
    layer: np.ndarray,
    stable: np.ndarray,
    patches: int,
    *,
    side: int = SPREAD_SIDE,
    placements: int = PLACEMENTS,
    rng: np.random.Generator,
) -> dict[str, Any]:
    """Realised false alarms when the reference forest is several small patches across the tile."""
    stable_ok = stable & np.isfinite(layer)
    neg_all = layer[stable_ok]
    h, w = layer.shape
    fa, sizes = [], []
    for _ in range(placements):
        parts, tries = [], 0
        used = np.zeros((h, w), bool)  # windows may not overlap: no cell counts twice
        while len(parts) < patches and tries < patches * 20:
            tries += 1
            y = int(rng.integers(0, h - side + 1))
            x = int(rng.integers(0, w - side + 1))
            window = stable_ok[y : y + side, x : x + side]
            if used[y : y + side, x : x + side].any():
                continue
            if window.mean() >= MIN_STABLE_SHARE:
                parts.append(layer[y : y + side, x : x + side][window])
                used[y : y + side, x : x + side] = True
        if len(parts) < patches:
            continue
        reference = np.concatenate(parts)
        threshold, share = calibrate(reference)
        fa.append(flagged_share(neg_all, threshold, share))
        sizes.append(reference.size)
    if not fa:
        return {"patches": patches, "status": "no-stable-patch"}
    if len(fa) < MIN_PLACEMENTS:
        return {
            "patches": patches,
            "side_cells": side,
            "placements": len(fa),
            "status": "too-few-placements",
        }
    arr = np.array(fa)
    lo, hi = TOLERANCE
    return {
        "patches": patches,
        "side_cells": side,
        "placements": len(arr),
        "median_stable_cells": int(np.median(sizes)),
        "false_alarm_p10_p50_p90": [round(float(v), 4) for v in np.quantile(arr, [0.1, 0.5, 0.9])],
        "share_within_tolerance": round(float(((arr >= lo) & (arr <= hi)).mean()), 3),
    }


def false_alarms_by_distance(
    layer: np.ndarray, stable: np.ndarray, any_loss: np.ndarray
) -> list[dict[str, Any]]:
    """False alarms of a tile-wide 1 % threshold, by distance from stable forest to past loss."""
    from scipy import ndimage

    ok = stable & np.isfinite(layer)
    if not ok.any():
        return []
    threshold, share = calibrate(layer[ok])
    # With no loss cell in the tile the transform measures to a point off its
    # corner; every cell is then beyond every band edge.
    distance = (
        np.asarray(ndimage.distance_transform_edt(~any_loss), dtype=np.float64)
        if any_loss.any()
        else np.full(any_loss.shape, np.inf)
    )
    rows = []
    for lo, hi in DISTANCE_BANDS:
        band = ok & (distance > lo) & ((distance <= hi) if hi is not None else True)
        rows.append(
            {
                "cells_from": lo,
                "cells_to": hi,
                "n": int(band.sum()),
                "false_alarm": rounded(flagged_share(layer[band], threshold, share), 5),
            }
        )
    return rows


def site_calibration(site: Site, season: str, *, pol: str = "vv", seed: int = 0) -> dict[str, Any]:
    """Patch trials at every size for one site and season."""
    hansen = read_hansen(site)
    masks = loss_history_masks(hansen)
    layer = read_gssic(site, season, f"COH{DETECTION_INTERVAL_DAYS:02d}", pol)
    if layer is None:
        return {"site": site.name, "season": season, "status": "no-coherence"}
    ha = cell_area_ha(site.lat_top - 0.5)
    rng = np.random.default_rng(seed)
    sizes = []
    for side in PATCH_SIDES:
        trial = patch_trials(layer, masks[STABLE], masks[CLEARING], side, rng=rng)
        if "side_cells" in trial:
            trial["patch_area_km2"] = round(side * side * ha / 100, 2)
        sizes.append(trial)
    spread = [spread_trials(layer, masks[STABLE], k, rng=rng) for k in SPREAD_PATCHES]
    any_loss = np.nan_to_num(hansen["loss-any"].astype(np.float32), nan=0.0) > 0.05
    return {
        "site": site.name,
        "season": season,
        "cell_area_ha": round(ha, 3),
        "sizes": sizes,
        "spread": spread,
        "false_alarm_by_distance_to_loss": false_alarms_by_distance(layer, masks[STABLE], any_loss),
    }


def main(argv: list[str] | None = None) -> int:
    """Measure how big a local stable-forest patch must be to set a 1 % threshold."""
    import argparse
    import json
    from pathlib import Path

    from understory_core.public_coherence import SITES, SOURCES

    parser = argparse.ArgumentParser(prog="understory-local-calibration", description=main.__doc__)
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    args = parser.parse_args(argv)
    summary = json.loads((args.dir / "summary.json").read_text())
    rows = []
    for row in summary["sites"]:
        result = site_calibration(SITES[row["site"]], row["best_season"])
        rows.append(result)
        print(
            f"{row['site']:22s} "
            + "  ".join(
                f"{s['side_cells']}:{s['patch']['share_within_tolerance']}"
                f"/{s['scattered']['share_within_tolerance']}"
                for s in result.get("sizes", [])
                if "patch" in s
            )
            + "  spread "
            + " ".join(
                f"{s['patches']}:{s.get('share_within_tolerance')}"
                for s in result.get("spread", [])
            )
        )
    out = args.dir / "local-calibration.json"
    out.write_text(
        json.dumps(
            {
                "interval_days": DETECTION_INTERVAL_DAYS,
                "target_false_alarm_rate": TARGET_FALSE_ALARM_RATE,
                "tolerance": list(TOLERANCE),
                "min_stable_share": MIN_STABLE_SHARE,
                "distance_note": "distance in cells to the nearest cell with any Hansen loss "
                "2001-2023 above 5 %",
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
