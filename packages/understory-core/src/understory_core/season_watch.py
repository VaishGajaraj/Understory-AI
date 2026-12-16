"""Does watching every season find clearings that a year-end value misses?

Section 4.8 of the whitepaper finds that 2020 clearings in Honduras's
Mosquitia and Guatemala's Petén stand out in June-August coherence and fade
by September-November, as pasture grows back. A detector that reads one
value at the end of the year misses them. One that watches every season
should not, but it pays for looking more often: stable forest also gets
more chances to look unusual, so its threshold has to rise.

This module measures the trade on real data. Each season's 12-day
coherence is turned into a rank against that season's own stable forest
(0 = lowest, 1 = highest), so a leaf-off winter does not read as change.
Scores:

- ``fall``: the Sep-Nov rank alone, the year-end value;
- ``best-season``: the single season with the highest recall, chosen after
  seeing the labels, so an optimistic ceiling and not a usable detector;
- ``watch``: the highest rank over Mar-May, Jun-Aug and Sep-Nov;
- ``watch-with-winter``: the same, also counting Dec 2019-Feb 2020.

Each score's threshold is set on stable forest at 1 % false alarms, ties
counted in proportion, so the watch scores carry the cost of looking three
or four times. Positives are closed-forest cells cleared only in 2020:
all of them, and those 75-100 % cleared.
"""

from __future__ import annotations

import warnings
from collections.abc import Mapping
from typing import Any

import numpy as np

from understory_core.line_reading import recall_at_rate
from understory_core.public_coherence import (
    CLEARING,
    DETECTION_INTERVAL_DAYS,
    MIN_DETECTION_CELLS,
    MIN_TREECOVER_FOREST,
    SEASONS,
    STABLE,
    Site,
    loss_history_masks,
    read_gssic,
    read_hansen,
)

WATCH_FALSE_ALARM_RATE = 0.01
GROWING = ("spring", "summer", "fall")
MOSTLY = 0.75


def stable_rank(layer: np.ndarray, stable: np.ndarray) -> np.ndarray:
    """Each cell's rank among that layer's stable-forest cells, 0 to 1, ties at their middle."""
    ref = np.sort(layer[stable & np.isfinite(layer)])
    out = np.full(layer.shape, np.nan, dtype=np.float64)
    if ref.size == 0:
        return out
    ok = np.isfinite(layer)
    lo = np.searchsorted(ref, layer[ok], side="left")
    hi = np.searchsorted(ref, layer[ok], side="right")
    out[ok] = (lo + hi) / (2.0 * ref.size)
    return out


def watch_scores(
    layers: Mapping[str, np.ndarray | None], stable: np.ndarray
) -> dict[str, np.ndarray]:
    """Per-season ranks plus the two watch scores; seasons with no data are left out."""
    ranks = {s: stable_rank(v, stable) for s, v in layers.items() if v is not None}
    scores: dict[str, np.ndarray] = dict(ranks)
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", category=RuntimeWarning)
        grow = [ranks[s] for s in GROWING if s in ranks]
        if len(grow) == len(GROWING):
            scores["watch"] = np.nanmax(np.stack(grow), axis=0)
            if "winter" in ranks:
                scores["watch-with-winter"] = np.nanmax(np.stack([*grow, ranks["winter"]]), axis=0)
    return scores


def positive_masks(hansen: dict[str, np.ndarray], clearing: np.ndarray) -> dict[str, np.ndarray]:
    """All 2020 clearings, and those 75-100 % cleared with no other loss."""
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", category=RuntimeWarning)
        forest = hansen["treecover2000"] >= MIN_TREECOVER_FOREST
        share = np.nan_to_num(hansen[CLEARING].astype(np.float32), nan=0.0)
        only_2020 = (hansen["loss-any"] - hansen[CLEARING]) <= 0.1
    return {"all-2020": clearing, "mostly-cleared": forest & only_2020 & (share >= MOSTLY)}


def compare_watch(
    scores: dict[str, np.ndarray],
    stable: np.ndarray,
    positives: dict[str, np.ndarray],
    *,
    false_alarm_rate: float = WATCH_FALSE_ALARM_RATE,
) -> dict[str, Any]:
    """Recall of each score at the same false-alarm rate, plus the post-hoc best season."""
    out: dict[str, Any] = {"target_false_alarm_rate": false_alarm_rate, "scores": {}}
    for name, score in scores.items():
        neg = score[stable & np.isfinite(score)]
        if neg.size < MIN_DETECTION_CELLS:
            continue
        row: dict[str, Any] = {}
        for cls, mask in positives.items():
            pos = score[mask & np.isfinite(score)]
            row[cls] = {"n": int(pos.size)}
            if pos.size >= MIN_DETECTION_CELLS:
                threshold, recall = recall_at_rate(pos, neg, false_alarm_rate)
                row[cls]["recall"] = round(recall, 4)
                row["threshold_rank"] = round(threshold, 5)
        out["scores"][name] = row
    for cls in positives:
        seasonal = {
            s: out["scores"][s][cls]["recall"]
            for s in GROWING
            if "recall" in out["scores"].get(s, {}).get(cls, {})
        }
        if seasonal:
            best = max(seasonal, key=lambda s: seasonal[s])
            out.setdefault("best_season", {})[cls] = {"season": best, "recall": seasonal[best]}
    return out


def site_watch(site: Site, *, pol: str = "vv") -> dict[str, Any]:
    """Read one site's four seasons and labels and compare the scores."""
    hansen = read_hansen(site)
    masks = loss_history_masks(hansen)
    layers = {s: read_gssic(site, s, f"COH{DETECTION_INTERVAL_DAYS:02d}", pol) for s in SEASONS}
    scores = watch_scores(layers, masks[STABLE])
    if "watch" not in scores:
        return {"site": site.name, "status": "missing-season"}
    result = compare_watch(scores, masks[STABLE], positive_masks(hansen, masks[CLEARING]))
    return {"site": site.name, **result}


def main(argv: list[str] | None = None) -> int:
    """Compare a year-end value with a season watch at every scored site."""
    import argparse
    import json
    from pathlib import Path

    from understory_core.public_coherence import SITES, SOURCES

    parser = argparse.ArgumentParser(prog="understory-season-watch", description=main.__doc__)
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    args = parser.parse_args(argv)
    summary = json.loads((args.dir / "summary.json").read_text())
    rows = []
    for row in summary["sites"]:
        result = site_watch(SITES[row["site"]])
        rows.append(result)
        sc = result.get("scores", {})
        best = result.get("best_season", {}).get("all-2020", {})
        print(
            f"{row['site']:22s} "
            + "  ".join(
                f"{name}: {sc.get(name, {}).get('all-2020', {}).get('recall')}"
                for name in ("fall", "watch", "watch-with-winter")
            )
            + f"  best: {best.get('season')} {best.get('recall')}"
        )
    out = args.dir / "season-watch.json"
    out.write_text(
        json.dumps(
            {
                "interval_days": DETECTION_INTERVAL_DAYS,
                "negative": STABLE,
                "growing_seasons": list(GROWING),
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
