"""Where the two-signal watch misses: land cover, patch size and loss share.

Section 4.17 of the whitepaper left Petén the hardest of twelve forests:
the two-signal season watch finds 20 % of its 2020 clearings. This module
breaks every site's 2020 clearings down by things the labels and a public
land-cover map record, and reports the share the watch finds in each part,
so a miss can be traced to the kind of loss rather than guessed at:

* WorldCover 2020's majority class in the cell (still tree cover, or
  already shrub, grass or crop);
* the size of the 8-connected patch of 2020-cleared cells it belongs to;
* the share of the cell's 30 m pixels lost in 2020.

For loss WorldCover 2020 still maps as tree cover, it also reports the
share that WorldCover 2021 still maps as tree cover, split by whether the
watch found it, with stable forest as the reference. The 2021 map uses a
newer algorithm, so this mixes real change with method change.

It also reports two checks on the reading itself: how many 2020 clearings
already look open in December-February (so were cut before the baseline),
with the share the watch finds among those and among the rest,
and the best single season and signal picked after the fact, an upper
bound on what any one rule could have found.
"""

from __future__ import annotations

from typing import Any, cast

import numpy as np

from understory_core.line_reading import recall_at_rate
from understory_core.public_coherence import (
    CLEARING,
    DETECTION_INTERVAL_DAYS,
    MIN_DETECTION_CELLS,
    STABLE,
    WORLDCOVER_CLASSES,
    Site,
    loss_history_masks,
    read_gssic,
    read_hansen,
    read_worldcover,
)
from understory_core.season_watch import stable_rank
from understory_core.thresholds import calibrate, flag
from understory_core.two_signal_watch import BASELINE, GROWING, signal_ranks, watch_scores

FALSE_ALARM_RATE = 0.01
WATCH = "both watch"
COVER_GROUPS = ("tree-cover", "shrubland", "grassland", "cropland")
PATCH_BINS = ((1, 5), (5, 25), (25, 100), (100, None))
SHARE_BINS = ((0.5, 0.75), (0.75, 0.95), (0.95, None))
MIN_GROUP_CELLS = 100
TREE_COVER = 10  # WorldCover class code
EARLY_CONTROLS = ("forest-cut-later", "cut-2016-2018")


def patch_sizes(mask: np.ndarray) -> np.ndarray:
    """Each cell's 8-connected patch size within ``mask``; 0 outside it."""
    from scipy import ndimage

    labeled = cast(tuple[np.ndarray, int], ndimage.label(mask, structure=np.ones((3, 3), bool)))
    labels = labeled[0].astype(np.int64)
    sizes = np.bincount(labels.ravel())
    sizes[0] = 0
    return sizes[labels]


def _bin_label(lo: float, hi: float | None, unit: str = "") -> str:
    return f"{lo:g}{unit} and up" if hi is None else f"{lo:g}-{hi:g}{unit}"


def groups(
    cover: np.ndarray, patches: np.ndarray, share: np.ndarray
) -> dict[str, dict[str, np.ndarray]]:
    """Masks for each breakdown: WorldCover class, patch size and loss share."""
    names = {name: code for code, name in WORLDCOVER_CLASSES.items()}
    by_cover = {g: cover == names[g] for g in COVER_GROUPS}
    by_cover["other"] = ~np.isin(cover, [names[g] for g in COVER_GROUPS])
    by_patch = {
        _bin_label(lo, None if hi is None else hi - 1, " cells"): (patches >= lo)
        & (patches < (hi or np.iinfo(np.int64).max))
        for lo, hi in PATCH_BINS
    }
    by_share = {
        _bin_label(lo, hi): (share >= lo) & (share < (hi or np.inf)) for lo, hi in SHARE_BINS
    }
    return {"land cover 2020": by_cover, "patch size": by_patch, "loss share": by_share}


def breakdown(
    flagged: np.ndarray, cleared: np.ndarray, parts: dict[str, np.ndarray]
) -> dict[str, dict[str, Any]]:
    """For each part: its cleared cells, their share of all, and the share flagged."""
    total = int(cleared.sum())
    out: dict[str, dict[str, Any]] = {}
    for name, mask in parts.items():
        cells = cleared & mask
        n = int(cells.sum())
        row: dict[str, Any] = {"n": n, "share of cleared": round(n / total, 4) if total else 0.0}
        if n >= MIN_GROUP_CELLS:
            row["found"] = round(float(flagged[cells].mean()), 4)
        out[name] = row
    return out


def best_single(
    ranks: dict[str, np.ndarray], stable: np.ndarray, cleared: np.ndarray
) -> dict[str, Any]:
    """The one season-and-signal rank that finds most, picked after the fact."""
    found = {
        k: recall_at_rate(v[cleared], v[stable], FALSE_ALARM_RATE)[1] for k, v in ranks.items()
    }
    name = max(found, key=lambda k: found[k])
    return {"score": name, "found": round(found[name], 4)}


def season_means(
    layers: dict[str, dict[str, np.ndarray]], stable: np.ndarray, cleared: np.ndarray
) -> dict[str, dict[str, list[float]]]:
    """Mean of each layer per season, for stable forest and 2020 clearings."""
    out: dict[str, dict[str, list[float]]] = {}
    for name, by_season in layers.items():
        out[name] = {
            s: [round(float(v[stable].mean()), 3), round(float(v[cleared].mean()), 3)]
            for s, v in by_season.items()
        }
    return out


def open_before_baseline(
    coherence: np.ndarray, vh: np.ndarray, stable: np.ndarray, cleared: np.ndarray
) -> dict[str, float]:
    """Share of 2020 clearings already unusual in Dec-Feb, at 1 % false alarms.

    Near 1 % means the clearings still looked like forest before the year
    started; well above it means many were opened before the baseline.
    """
    out = {}
    for name, layer in (("coherence high", coherence), ("vh low", -vh)):
        rank = stable_rank(layer, stable)
        out[name] = round(recall_at_rate(rank[cleared], rank[stable], FALSE_ALARM_RATE)[1], 4)
    return out


def opened_early(coherence: np.ndarray, vh: np.ndarray, stable: np.ndarray) -> np.ndarray:
    """Cells that already look open in Dec-Feb on either signal.

    A cell counts when its winter coherence is higher, or its winter VH
    backscatter darker, than 99 % of stable forest. On stable forest this
    flags about 2 % by construction.
    """
    cutoff = 1.0 - FALSE_ALARM_RATE
    winter = np.isfinite(coherence) & np.isfinite(vh)
    high = stable_rank(coherence, stable & winter) > cutoff
    dark = stable_rank(-vh, stable & winter) > cutoff
    return winter & (high | dark)


def early_split(
    flagged: np.ndarray,
    cleared: np.ndarray,
    stable: np.ndarray,
    early: np.ndarray,
    controls: dict[str, np.ndarray],
) -> dict[str, float | int]:
    """What share of 2020 loss looked open before the year, and how each part fares.

    ``controls`` are other loss histories; their open share says whether the
    test is specific (forest cut in later years should sit near chance) and
    sensitive (forest cut years earlier should not). The recall split is a
    diagnostic: the open part is chosen from radar data, so neither number
    is a fair recall on its own.
    """
    open_cleared = cleared & early
    out: dict[str, float | int] = {
        "open share": round(float(early[cleared].mean()), 4),
        "chance, stable forest": round(float(early[stable].mean()), 4),
        "n open": int(open_cleared.sum()),
        "found, not open": round(float(flagged[cleared & ~early].mean()), 4),
    }
    if open_cleared.sum() >= MIN_GROUP_CELLS:
        out["found, open"] = round(float(flagged[open_cleared].mean()), 4)
    for name, mask in controls.items():
        if mask.sum() >= MIN_GROUP_CELLS:
            out[f"open share, {name}"] = round(float(early[mask].mean()), 4)
    return out


def still_tree_cover(
    flagged: np.ndarray,
    cleared: np.ndarray,
    stable: np.ndarray,
    cover2020: np.ndarray,
    cover2021: np.ndarray,
) -> dict[str, dict[str, float | int]]:
    """Of cells mapped as tree cover in 2020, the share still tree cover in 2021.

    Reported for stable forest, for loss the watch found and for loss it
    missed; parts under ``MIN_GROUP_CELLS`` give only their count.
    """
    tree = cover2020 == TREE_COVER
    parts = {
        "stable forest": stable & tree,
        "loss, found": cleared & tree & flagged,
        "loss, missed": cleared & tree & ~flagged,
    }
    out: dict[str, dict[str, float | int]] = {}
    for name, cells in parts.items():
        n = int(cells.sum())
        row: dict[str, float | int] = {"n": n}
        if n >= MIN_GROUP_CELLS:
            row["share"] = round(float((cover2021[cells] == TREE_COVER).mean()), 4)
        out[name] = row
    return out


def site_anatomy(site: Site) -> dict[str, Any]:
    """Read one site and break its 2020 clearings down by what the watch finds."""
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
    # The same cells section 4.17 scored: winter coherence is not required.
    grow_coh = {s: coherence[s] for s in GROWING}
    valid = np.ones(masks[STABLE].shape, bool)
    for layer in (*grow_coh.values(), *vh.values(), *vv.values()):
        valid &= np.isfinite(layer)
    stable, cleared = masks[STABLE] & valid, masks[CLEARING] & valid
    if stable.sum() < MIN_DETECTION_CELLS or cleared.sum() < MIN_DETECTION_CELLS:
        return {"site": site.name, "status": "too-few-cells"}
    ranks = signal_ranks(grow_coh, vh, stable, vv)
    winter = np.isfinite(coherence[BASELINE])
    score = watch_scores(ranks)[WATCH]
    threshold, found = recall_at_rate(score[cleared], score[stable], FALSE_ALARM_RATE)
    flagged = flag(score, threshold, calibrate(score[stable], FALSE_ALARM_RATE)[1])
    winter_both = winter & np.isfinite(vh[BASELINE])
    cover = read_worldcover(site)
    parts = groups(cover, patch_sizes(masks[CLEARING]), hansen[CLEARING])
    return {
        "site": site.name,
        "n_cleared": int(cleared.sum()),
        WATCH: round(found, 4),
        "best single, picked after the fact": best_single(ranks, stable, cleared),
        "open before baseline": open_before_baseline(
            coherence[BASELINE], vh[BASELINE], stable & winter, cleared & winter
        ),
        "opened early, either signal": early_split(
            flagged,
            cleared & winter_both,
            stable & winter_both,
            opened_early(coherence[BASELINE], vh[BASELINE], stable),
            {name: masks[name] & valid & winter_both for name in EARLY_CONTROLS},
        ),
        "season means [stable, cleared]": season_means(
            {"coherence": grow_coh, "vh dB": vh, "vv dB": vv}, stable, cleared
        ),
        **{name: breakdown(flagged, cleared, p) for name, p in parts.items()},
        "tree cover 2020, still tree cover 2021": still_tree_cover(
            flagged, cleared, stable, cover, read_worldcover(site, 2021)
        ),
    }


def main(argv: list[str] | None = None) -> int:
    """Break every site's 2020 clearings down by land cover, patch size and loss share."""
    import argparse
    import json
    from pathlib import Path

    from understory_core.public_coherence import SITES, SOURCES, WORLDCOVER_ROOT

    cover_2021_url = f"{WORLDCOVER_ROOT}/v200/2021/map"

    parser = argparse.ArgumentParser(prog="understory-miss-anatomy", description=main.__doc__)
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    args = parser.parse_args(argv)
    summary = json.loads((args.dir / "summary.json").read_text())
    rows = []
    for row in summary["sites"]:
        result = site_anatomy(SITES[row["site"]])
        rows.append(result)
        cover = result.get("land cover 2020", {}).get("tree-cover", {})
        print(
            f"{row['site']:20s} {WATCH}={result.get(WATCH)} "
            f"tree-cover share={cover.get('share of cleared')} found={cover.get('found')}",
            flush=True,
        )
    out = args.dir / "miss-anatomy.json"
    out.write_text(
        json.dumps(
            {
                "interval_days": DETECTION_INTERVAL_DAYS,
                "target_false_alarm_rate": FALSE_ALARM_RATE,
                "watch": "VV coherence and VH backscatter drop, every season (section 4.17)",
                "negative": STABLE,
                "positive": CLEARING,
                "sites": rows,
                "sources": {
                    **SOURCES,
                    "land_cover_2021": {
                        "name": "ESA WorldCover 2021 v200",
                        "citation": "Zanaga et al. 2022, doi:10.5281/zenodo.7254221",
                        "license": "CC BY 4.0",
                        "url": cover_2021_url,
                    },
                },
            },
            indent=2,
        )
        + "\n"
    )
    print(f"wrote {out}")
    return 0
