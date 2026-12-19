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
from understory_core.thresholds import calibrate, flag, tie_draw

RATES = (0.01, 0.001)
PRIOR_LOSS_SHARE = 0.05
# Distance bands, in ~90 m cells, to the nearest cell with loss in 2001-2020.
BANDS = ((0, 2), (2, 10), (10, None))
LATER = {"2021": (21, 21), "2022-2023": (22, 23)}
PRIOR = (1, 20)
GROWING = ("spring", "summer", "fall")


def band_name(lo: int, hi: int | None) -> str:
    """A distance band's name in cells (Euclidean, so a band can hold 2.24 or 2.83)."""
    if hi is None:
        return f"over {lo} cells"
    return f"up to {hi} cells" if lo == 0 else f"over {lo} to {hi} cells"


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


def _share(values: np.ndarray, digits: int) -> float | None:
    """Mean of a boolean selection, or None when it is empty (never NaN in the JSON)."""
    return round(float(values.mean()), digits) if values.size else None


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
    # The matched lift compares like with like: only bands with both flagged and
    # unflagged cells count, in the observed cuts as well as in the expected ones.
    cut_matched = 0
    per_band: dict[str, Any] = {}
    for name, band in bands.items():
        f, r = flag & band, rest & band
        nf, nr = int(f.sum()), int(r.sum())
        rr = float((r & later).sum()) / nr if nr else float("nan")
        rf = float((f & later).sum()) / nf if nf else float("nan")
        if nf and nr:
            expected += nf * rr
            cut_matched += int((f & later).sum())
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
            "lift matched on distance": round(cut_matched / expected, 3) if expected > 0 else None,
            "by distance": per_band,
        }
    )
    return out


def first_alert_season(
    ranks: dict[str, np.ndarray], threshold: float, draw: np.ndarray | None = None
) -> np.ndarray:
    """Index into ``GROWING`` of the first season a cell's watch score passes ``threshold``.

    Each season's score is the higher of its coherence and VH-drop ranks,
    as in the two-signal watch; cells that never pass get -1. A season tied
    at the threshold passes where ``draw`` (the map's tie draw) is true, so
    the seasons agree with the map flagged at the same threshold.
    """
    import warnings

    passed = []
    for s in GROWING:
        with warnings.catch_warnings():
            warnings.filterwarnings("ignore", category=RuntimeWarning)
            season = np.nanmax(np.stack([ranks[f"coherence {s}"], ranks[f"vh-drop {s}"]]), axis=0)
        season = np.nan_to_num(season, nan=-np.inf)
        tied = (season == threshold) & draw if draw is not None else False
        passed.append((season > threshold) | tied)
    stack = np.stack(passed)
    return np.where(stack.any(axis=0), stack.argmax(axis=0), -1)


def season_shares(first: np.ndarray, cells: np.ndarray) -> dict[str, Any]:
    """Share of ``cells`` first flagged in each season, among those flagged at all."""
    picked = first[cells]
    picked = picked[picked >= 0]
    out: dict[str, Any] = {"cells": int(picked.size)}
    for i, s in enumerate(GROWING):
        out[s] = round(float((picked == i).mean()), 4) if picked.size else None
    return out


def site_later_clearing(site: Site) -> dict[str, Any]:
    """Later clearing of forest the watch flags in 2020, by rate and later period, at one site."""
    from understory_core.alert_anatomy import site_inputs
    from understory_core.line_reading import recall_at_rate
    from understory_core.two_signal_watch import BASELINE, signal_ranks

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
    # Missing prior-loss values count as lost here too, as in the standing mask.
    bands = band_masks(distance_to_loss(np.nan_to_num(prior, nan=1.0)))
    grow = {s: inputs["coherence"][s] for s in GROWING}
    vh = {s: inputs["vh"][s] for s in (BASELINE, *GROWING)}
    ranks = signal_ranks(grow, vh, stable)
    out: dict[str, Any] = {
        "site": site.name,
        "standing forest cells": int(standing.sum()),
        **{
            f"cut {name}, share of standing forest": _share(c[standing], 5)
            for name, c in cut.items()
        },
        "rates": [],
    }
    for rate in RATES:
        threshold, found = recall_at_rate(score[cleared], score[stable], rate)
        _, share = calibrate(score[stable], rate)
        draw = tie_draw(score.shape, share)
        flagged = flag(score, threshold, share, draw)
        first = first_alert_season(ranks, threshold, draw)
        never_cut = standing & ~np.logical_or.reduce(list(cut.values()))
        out["rates"].append(
            {
                "false alarm rate": rate,
                "2020 clearings found": round(found, 4),
                "standing forest flagged": _share(flagged[standing], 5),
                **{
                    f"cut {name}, flagged in 2020": _share(flagged[standing & c], 4)
                    for name, c in cut.items()
                },
                **{f"cut {name}": lift(flagged, c, standing, bands) for name, c in cut.items()},
                "first alert season": {
                    "2020 clearings": season_shares(first, cleared & flagged),
                    **{
                        f"forest cut {name}": season_shares(first, standing & flagged & c)
                        for name, c in cut.items()
                    },
                    "forest not cut by 2023": season_shares(first, never_cut & flagged),
                },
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
