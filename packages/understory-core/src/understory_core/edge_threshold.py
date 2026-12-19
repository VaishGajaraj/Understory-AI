"""Does a threshold that rises near old clearings find more new ones?

Section 4.11 of the whitepaper finds that false alarms in stable forest
come mostly from cells next to past clearing. That suggests a detector
with two or more thresholds: stricter near old clearings, where stable
forest is often coherent, and looser deep in the forest, where it almost
never is. Both detectors below aim at 1 % of stable forest overall, so a
change in what they find is a fair comparison. A band with too little
stable forest keeps the tile-wide threshold, so the by-distance rate is
measured, not assumed, and reported as ``by_distance_false_alarm``.

- ``one-threshold``: one 1 % threshold for the whole tile;
- ``by-distance``: a separate 1 % threshold within each band of distance
  to the nearest loss recorded before 2020.

Distance uses only Hansen loss from 2001 to 2019, so a 2020 clearing is not
measured against itself. The thresholds are set on the same stable forest
they are scored on, as in the rest of the paper; section 4.11 shows that a
scattered sample of about a thousand cells per band would set them almost
as well. Positives are closed-forest cells cleared only in 2020.

New clearings also tend to sit next to old ones. That is a reason the
split could fail: a stricter threshold near old clearings is stricter
exactly where most new clearing happens. The result reports how 2020
clearings are spread over the bands, so the trade can be seen.
"""

from __future__ import annotations

import warnings
from typing import Any

import numpy as np
from rasterio.enums import Resampling

from understory_core.line_reading import recall_at_rate
from understory_core.local_calibration import calibrate, flagged_share, rounded
from understory_core.public_coherence import (
    CLEARING,
    DETECTION_INTERVAL_DAYS,
    HANSEN_BASE,
    MIN_DETECTION_CELLS,
    STABLE,
    Site,
    _resample_to_site,
    hansen_tile,
    loss_history_masks,
    read_gssic,
    read_hansen,
)

EDGE_FALSE_ALARM_RATE = 0.01
EDGE_BANDS = ((0, 2), (2, 5), (5, 10), (10, None))  # cells to the nearest loss before 2020
PRIOR_LOSS_SHARE = 0.05


def read_loss_before_2020(site: Site) -> np.ndarray:
    """Share of each coherence cell that Hansen records as lost in 2001-2019."""
    west, _, _, north = site.bounds
    tile = hansen_tile(north - 1e-6, west + 1e-6)
    url = f"{HANSEN_BASE}/Hansen_GFC-2023-v1.11_lossyear_{tile}.tif"
    return _resample_to_site(
        url,
        site,
        Resampling.average,
        transform_values=lambda year: ((year >= 1) & (year <= 19)).astype(np.float32),
    )


def distance_bands(prior_loss: np.ndarray) -> list[np.ndarray]:
    """One mask per band of distance, in cells, to the nearest cell with loss before 2020."""
    from scipy import ndimage

    lossy = np.nan_to_num(prior_loss, nan=0.0) > PRIOR_LOSS_SHARE
    # With no loss cell the transform measures to a point off the tile's corner.
    distance = (
        np.asarray(ndimage.distance_transform_edt(~lossy), dtype=np.float64)
        if lossy.any()
        else np.full(lossy.shape, np.inf)
    )
    masks = []
    for lo, hi in EDGE_BANDS:
        low = distance >= lo if lo == 0 else distance > lo
        masks.append(low & (distance <= hi) if hi is not None else low)
    return masks


def compare_thresholds(
    layer: np.ndarray,
    stable: np.ndarray,
    cleared: np.ndarray,
    bands: list[np.ndarray],
    *,
    false_alarm_rate: float = EDGE_FALSE_ALARM_RATE,
) -> dict[str, Any]:
    """Recall at the same overall false-alarm rate, with one threshold and one per band."""
    ok = np.isfinite(layer)
    neg_all = layer[stable & ok]
    pos_all = layer[cleared & ok]
    if neg_all.size < MIN_DETECTION_CELLS:
        return {"status": "too-few-stable-cells", "stable_cells": int(neg_all.size)}
    _, recall_one = recall_at_rate(pos_all, neg_all, false_alarm_rate)
    one_t, one_share = calibrate(neg_all, false_alarm_rate)
    found = 0.0
    flagged_stable = 0.0
    rows = []
    for (lo, hi), band in zip(EDGE_BANDS, bands, strict=True):
        neg = layer[stable & ok & band]
        pos = layer[cleared & ok & band]
        row: dict[str, Any] = {
            "cells_from": lo,
            "cells_to": hi,
            "stable_cells": int(neg.size),
            "cleared_cells": int(pos.size),
            "share_of_clearings": round(pos.size / max(pos_all.size, 1), 4),
            "one_threshold_false_alarm": rounded(flagged_share(neg, one_t, one_share), 5),
            "one_threshold_recall": rounded(flagged_share(pos, one_t, one_share), 4),
        }
        if neg.size >= MIN_DETECTION_CELLS:
            t, share = calibrate(neg, false_alarm_rate)
            row["band_threshold"] = round(t, 4)
            row["band_recall"] = round(flagged_share(pos, t, share), 4) if pos.size else None
            found += flagged_share(pos, t, share) * pos.size if pos.size else 0.0
            # What the band's threshold flags, measured, not assumed to be the target.
            flagged_stable += flagged_share(neg, t, share) * neg.size
        else:
            # Too little stable forest to set a threshold: keep the tile-wide one.
            found += flagged_share(pos, one_t, one_share) * pos.size if pos.size else 0.0
            flagged_stable += flagged_share(neg, one_t, one_share) * neg.size if neg.size else 0.0
            row["band_threshold"] = None
            row["band_recall"] = None  # no threshold of its own; same keys in every band
        rows.append(row)
    n_stable = int(sum(r["stable_cells"] for r in rows))
    return {
        "target_false_alarm_rate": false_alarm_rate,
        "cleared_cells": int(pos_all.size),
        "one_threshold_recall": rounded(recall_one, 4),
        # With no 2020 clearing there is nothing to find: null, as one_threshold_recall.
        "by_distance_recall": round(found / pos_all.size, 4) if pos_all.size else None,
        "by_distance_false_alarm": round(flagged_stable / max(n_stable, 1), 5),
        "bands": rows,
    }


def site_edge_threshold(site: Site, season: str, *, pol: str = "vv") -> dict[str, Any]:
    """Compare the two detectors at one site and season."""
    hansen = read_hansen(site)
    masks = loss_history_masks(hansen)
    layer = read_gssic(site, season, f"COH{DETECTION_INTERVAL_DAYS:02d}", pol)
    if layer is None:
        return {"site": site.name, "season": season, "status": "no-coherence"}
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", category=RuntimeWarning)
        bands = distance_bands(read_loss_before_2020(site))
    result = compare_thresholds(layer, masks[STABLE], masks[CLEARING], bands)
    return {"site": site.name, "season": season, **result}


def main(argv: list[str] | None = None) -> int:
    """Compare one threshold with thresholds by distance to past loss at every scored site."""
    import argparse
    import json
    from pathlib import Path

    from understory_core.public_coherence import SITES, SOURCES

    parser = argparse.ArgumentParser(prog="understory-edge-threshold", description=main.__doc__)
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    args = parser.parse_args(argv)
    summary = json.loads((args.dir / "summary.json").read_text())
    rows = []
    for row in summary["sites"]:
        result = site_edge_threshold(SITES[row["site"]], row["best_season"])
        rows.append(result)
        print(
            f"{row['site']:22s} {row['best_season']:6s} one {result.get('one_threshold_recall')}"
            f"  by-distance {result.get('by_distance_recall')}"
            f" (fa {result.get('by_distance_false_alarm')})  near-share "
            f"{result.get('bands', [{}])[0].get('share_of_clearings')}"
        )
    out = args.dir / "edge-threshold.json"
    out.write_text(
        json.dumps(
            {
                "interval_days": DETECTION_INTERVAL_DAYS,
                "negative": STABLE,
                "positive": CLEARING,
                "distance_from": "Hansen loss 2001-2019 above 5 % of a cell",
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
