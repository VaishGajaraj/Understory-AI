"""What the two-signal watch flags across a whole site, not just labelled cells.

Sections 4.17-4.20 of the whitepaper score the watch on two kinds of cell:
2020 clearings and stable forest. A monitor run over a real area flags
every cell whose score passes the threshold, including land cleared years
ago, partly cleared forest and land that was never forest. This module
applies the same threshold, set for a 1 % false-alarm rate on stable
forest, to every cell with data, and reports where the alerts land, using
the Hansen year of loss and WorldCover 2020.

Section 4.21 found that old clearings stay open for years in pasture and
managed forest, so they will pass the threshold too. The module tries
three fixes, and the first two together:

* drop any alert on a cell that already looked open in December-February,
  before the year began (the test of section 4.20); this needs no other
  data;
* watch only a forest mask, as operational alert systems do: cells at
  least 70 % tree cover in 2000 that lost no more than a tenth of their
  area in 2001-2019;
* watch forest in 2000 and drop cells open in winter, so land cleared
  before 2020 that has grown back, such as fallow, stays in view.

For each it reports where the remaining alerts land and what it costs in
2020 clearings found.
"""

from __future__ import annotations

from typing import Any

import numpy as np
from rasterio.enums import Resampling

from understory_core.line_reading import recall_at_rate
from understory_core.miss_anatomy import FALSE_ALARM_RATE, WATCH, opened_early
from understory_core.public_coherence import (
    CLEARING,
    DETECTION_INTERVAL_DAYS,
    HANSEN_BASE,
    MIN_DETECTION_CELLS,
    MIN_LOSS_FRACTION,
    MIN_TREECOVER_FOREST,
    STABLE,
    Site,
    _resample_to_site,
    hansen_tile,
    loss_history_masks,
    read_gssic,
    read_hansen,
    read_worldcover,
    share,
)
from understory_core.thresholds import calibrate, flag
from understory_core.two_signal_watch import BASELINE, GROWING, signal_ranks, watch_scores

SOME_2020_LOSS = 0.1  # a cell touches 2020 loss when this share of it was lost that year
OTHER_LOSS_SLACK = 0.1
CATEGORIES = (
    "2020 clearing",
    "other 2020 loss",
    "stable forest",
    "cleared 2001-2019",
    "cut 2021-2023",
    "other forest, mixed loss",
    "not forest in 2000: tree cover",
    "not forest in 2000: shrub, grass or crop",
    "not forest in 2000: other",
)
OPEN_LAND = {20, 30, 40}  # WorldCover shrubland, grassland, cropland
TREE_COVER = 10


def read_loss_shares(site: Site) -> dict[str, np.ndarray]:
    """Share of each cell lost in 2001-2019 and in 2021-2023."""
    west, _, _, north = site.bounds
    tile = hansen_tile(north - 1e-6, west + 1e-6)
    url = f"{HANSEN_BASE}/Hansen_GFC-2023-v1.11_lossyear_{tile}.tif"

    def share(lo: int, hi: int):
        return lambda year: ((year >= lo) & (year <= hi)).astype(np.float32)

    return {
        "2001-2019": _resample_to_site(
            url, site, Resampling.average, transform_values=share(1, 19)
        ),
        "2021-2023": _resample_to_site(
            url, site, Resampling.average, transform_values=share(21, 23)
        ),
    }


def categorize(
    hansen: dict[str, np.ndarray],
    masks: dict[str, np.ndarray],
    shares: dict[str, np.ndarray],
    cover: np.ndarray,
) -> dict[str, np.ndarray]:
    """Split every cell into one of CATEGORIES; the masks do not overlap."""
    with np.errstate(invalid="ignore"):
        forest = hansen["treecover2000"] >= MIN_TREECOVER_FOREST
        loss_2020 = hansen["cut-during-2020"]
        some_2020 = loss_2020 >= SOME_2020_LOSS
        older = shares["2001-2019"]
        later = shares["2021-2023"]
        lost = hansen["loss-any"]
        known_forest = ~np.isnan(hansen["treecover2000"])
        out = {"2020 clearing": masks[CLEARING]}
        out["other 2020 loss"] = some_2020 & ~masks[CLEARING]
        rest = ~some_2020 & known_forest
        out["stable forest"] = masks[STABLE] & rest
        out["cleared 2001-2019"] = (
            forest & rest & (older >= MIN_LOSS_FRACTION) & (lost - older <= OTHER_LOSS_SLACK)
        )
        out["cut 2021-2023"] = (
            forest & rest & (later >= MIN_LOSS_FRACTION) & (lost - later <= OTHER_LOSS_SLACK)
        )
        taken = out["stable forest"] | out["cleared 2001-2019"] | out["cut 2021-2023"]
        out["other forest, mixed loss"] = forest & rest & ~taken
        open_land = np.isin(cover, list(OPEN_LAND))
        sparse = ~forest & rest
        out["not forest in 2000: tree cover"] = sparse & (cover == TREE_COVER)
        out["not forest in 2000: shrub, grass or crop"] = sparse & open_land
        out["not forest in 2000: other"] = sparse & (cover != TREE_COVER) & ~open_land
    return out


def forest_mask(hansen: dict[str, np.ndarray], shares: dict[str, np.ndarray]) -> np.ndarray:
    """Forest at the start of 2020: 70 %+ cover in 2000, at most a tenth lost since."""
    with np.errstate(invalid="ignore"):
        return (hansen["treecover2000"] >= MIN_TREECOVER_FOREST) & (
            shares["2001-2019"] <= OTHER_LOSS_SLACK
        )


def where_alerts_land(
    flagged: np.ndarray, parts: dict[str, np.ndarray], valid: np.ndarray
) -> dict[str, Any]:
    """Alert count, and for each category its share of the alerts and of the area."""
    alerts = flagged & valid
    n = int(alerts.sum())
    area = int(valid.sum())
    rows: dict[str, Any] = {}
    for name, mask in parts.items():
        cells = mask & valid
        rows[name] = {
            "share of alerts": round(float((alerts & cells).sum() / n), 4) if n else None,
            "share of area": round(float(cells.sum() / area), 4) if area else None,
            "share flagged": round(float(alerts[cells].mean()), 4) if cells.any() else None,
        }
    touches = parts["2020 clearing"] | parts["other 2020 loss"]
    return {
        "alerts": n,
        "alerts on 2020 loss": int((alerts & touches).sum()),
        "share of area flagged": round(n / area, 4) if area else None,
        "share of alerts on 2020 loss": round(float((alerts & touches).sum() / n), 4)
        if n
        else None,
        "by category": rows,
    }


def site_inputs(site: Site) -> dict[str, Any]:
    """Read a site's radar and Hansen layers and score every cell with the watch.

    Returns a dict with ``status`` set when the site cannot be scored.
    """
    hansen = read_hansen(site)
    masks = loss_history_masks(hansen)
    seasons = (BASELINE, *GROWING)
    coherence: dict[str, np.ndarray] = {}
    vh: dict[str, np.ndarray] = {}
    vv: dict[str, np.ndarray] = {}
    for s in seasons:
        for store, layer, pol in ((coherence, "COH", "vv"), (vh, "AMP", "vh"), (vv, "AMP", "vv")):
            name = f"COH{DETECTION_INTERVAL_DAYS:02d}" if layer == "COH" else layer
            data = read_gssic(site, s, name, pol)
            if data is None:
                return {"site": site.name, "status": f"no-{layer.lower()}-{pol}-{s}"}
            store[s] = data
    grow_coh = {s: coherence[s] for s in GROWING}
    valid = np.ones(masks[STABLE].shape, bool)
    for layer in (*grow_coh.values(), *vh.values(), *vv.values()):
        valid &= np.isfinite(layer)
    stable, cleared = masks[STABLE] & valid, masks[CLEARING] & valid
    if stable.sum() < MIN_DETECTION_CELLS or cleared.sum() < MIN_DETECTION_CELLS:
        return {"site": site.name, "status": "too-few-cells"}
    score = watch_scores(signal_ranks(grow_coh, vh, stable, vv))[WATCH]
    return {
        "hansen": hansen,
        "masks": masks,
        "coherence": coherence,
        "vh": vh,
        "vv": vv,
        "valid": valid,
        "stable": stable,
        "cleared": cleared,
        "score": score,
    }


def site_alerts(site: Site) -> dict[str, Any]:
    """Score every cell with the two-signal watch and report where the alerts fall."""
    inputs = site_inputs(site)
    if "status" in inputs:
        return inputs
    hansen, masks, coherence, vh = (inputs[k] for k in ("hansen", "masks", "coherence", "vh"))
    valid, stable, cleared, score = (inputs[k] for k in ("valid", "stable", "cleared", "score"))
    threshold, found = recall_at_rate(score[cleared], score[stable], FALSE_ALARM_RATE)
    flagged = flag(score, threshold, calibrate(score[stable], FALSE_ALARM_RATE)[1])
    shares = read_loss_shares(site)
    parts = categorize(hansen, masks, shares, read_worldcover(site))
    winter_open = opened_early(coherence[BASELINE], vh[BASELINE], stable)
    mask = forest_mask(hansen, shares)
    with np.errstate(invalid="ignore"):
        forest_2000 = hansen["treecover2000"] >= MIN_TREECOVER_FOREST
    variants = {
        "all alerts": flagged,
        "dropping cells open in winter": flagged & ~winter_open,
        "inside a 2019 forest mask": flagged & mask,
        "forest mask, dropping cells open in winter": flagged & mask & ~winter_open,
        "forest in 2000, dropping cells open in winter": flagged & forest_2000 & ~winter_open,
    }
    out: dict[str, Any] = {"site": site.name, WATCH: round(found, 4)}
    for name, alerts in variants.items():
        out[name] = {
            "2020 clearings found": share(alerts[cleared]),
            "false alarms on stable forest": share(alerts[stable]),
            **where_alerts_land(alerts, parts, valid),
        }
    return out


def main(argv: list[str] | None = None) -> int:
    """Where the two-signal watch's alerts land across each whole site."""
    import argparse
    import json
    from pathlib import Path

    from understory_core.public_coherence import SITES, SOURCES

    parser = argparse.ArgumentParser(prog="understory-alert-anatomy", description=main.__doc__)
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    args = parser.parse_args(argv)
    summary = json.loads((args.dir / "summary.json").read_text())
    rows = []
    for row in summary["sites"]:
        result = site_alerts(SITES[row["site"]])
        rows.append(result)
        on_loss = [
            result.get(v, {}).get("share of alerts on 2020 loss")
            for v in ("all alerts", "dropping cells open in winter", "inside a 2019 forest mask")
        ]
        print(f"{row['site']:20s} alerts on 2020 loss {on_loss}", flush=True)
    out = args.dir / "alert-anatomy.json"
    out.write_text(
        json.dumps(
            {
                "interval_days": DETECTION_INTERVAL_DAYS,
                "watch": WATCH,
                "false_alarm_rate": FALSE_ALARM_RATE,
                "categories": list(CATEGORIES),
                "open_in_winter": "coherence higher or VH darker than 99 % of stable forest, "
                "Dec 2019 - Feb 2020",
                "sites": rows,
                "sources": SOURCES,
            },
            indent=2,
        )
        + "\n"
    )
    print(f"wrote {out}")
    return 0
