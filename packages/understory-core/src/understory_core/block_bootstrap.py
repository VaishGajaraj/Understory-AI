"""How sure are the headline numbers, given that neighbouring cells are not independent?

Coherence is estimated over windows of up to 7 × 7 cells, and clearings
come in patches, so a site's 20,000 cleared cells are far fewer independent
samples. A confidence interval that resamples cells one at a time is too
narrow. This module resamples square blocks of cells instead (a spatial
block bootstrap): each replicate draws blocks with replacement, so cells
in a block stay together, sets the 1 % false-alarm threshold on that
replicate's stable forest, and scores that replicate's clearings.

It does this for two scores on the same cells: the September–November
12-day coherence level (section 4.8) and the two-signal watch (section
4.17), and for the watch's gain over the level, paired on the same blocks.
Each is run with blocks of 1 cell (the naive interval), 10 cells (~0.9 km,
a little more than the coherence window), 40 cells (~3.7 km) and 100
cells (~9 km, 144 blocks to a tile), so the widening shows how much the
naive interval understates and whether it levels off.

Replicates draw a multinomial count for each block rather than copying
cells, so each replicate is a weighted version of the site's own cells.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from understory_core.alert_anatomy import site_inputs
from understory_core.miss_anatomy import FALSE_ALARM_RATE
from understory_core.public_coherence import Site

BLOCK_SIZES = (1, 10, 40, 100)
REPLICATES = 200
LEVEL_SEASON = "fall"
SEED = 20201


def block_ids(shape: tuple[int, int], size: int) -> np.ndarray:
    """Each cell's block number, for square blocks of ``size`` cells."""
    rows, cols = np.indices(shape)
    per_row = -(-shape[1] // size)
    return (rows // size) * per_row + cols // size


def weighted_threshold(values: np.ndarray, weights: np.ndarray, rate: float) -> float:
    """Smallest value with at least ``1 - rate`` of the weight at or below it.

    ``values`` must be sorted ascending.
    """
    cum = np.cumsum(weights)
    i = int(np.searchsorted(cum, (1 - rate) * cum[-1], side="left"))
    return float(values[min(i, values.size - 1)])


def weighted_scores(
    pos: np.ndarray, pos_w: np.ndarray, neg: np.ndarray, neg_w: np.ndarray, rate: float
) -> tuple[float, float]:
    """AUC (ties half) and recall at the weighted 1 - ``rate`` quantile.

    As in ``thresholds.calibrate``: cells above the threshold are flagged, and
    cells tied at it in the share that makes the negatives' weighted rate
    exactly ``rate``. ``neg`` must be sorted ascending.
    """
    keep = neg_w > 0
    neg, neg_w = neg[keep], neg_w[keep]
    threshold = weighted_threshold(neg, neg_w, rate)
    total_neg = float(neg_w.sum())
    above = float(neg_w[neg > threshold].sum())
    tied = float(neg_w[neg == threshold].sum())
    share = 0.0 if tied == 0 else min(1.0, max(0.0, (rate * total_neg - above) / tied))
    total_pos = float(pos_w.sum())
    recall = float(
        (pos_w[pos > threshold].sum() + share * pos_w[pos == threshold].sum()) / total_pos
    )
    cum = np.concatenate([[0.0], np.cumsum(neg_w)])
    below = cum[np.searchsorted(neg, pos, side="left")]
    at_or_below = cum[np.searchsorted(neg, pos, side="right")]
    auc = float((pos_w * (below + 0.5 * (at_or_below - below))).sum() / (total_pos * cum[-1]))
    return auc, recall


def _interval(values: list[float]) -> list[float]:
    lo, hi = np.percentile(values, [2.5, 97.5])
    return [round(float(lo), 4), round(float(hi), 4)]


def bootstrap(
    scores: dict[str, np.ndarray],
    positive: np.ndarray,
    negative: np.ndarray,
    *,
    size: int,
    replicates: int = REPLICATES,
    rate: float = FALSE_ALARM_RATE,
    seed: int = SEED,
) -> dict[str, Any]:
    """95 % block-bootstrap intervals for each score's AUC and recall.

    With two scores, also the second's recall gain over the first, with both
    scored on the same replicate.
    """
    ids = block_ids(positive.shape, size)
    used = np.unique(ids[positive | negative])
    block_of = np.full(ids.max() + 1, -1)
    block_of[used] = np.arange(used.size)
    prepared = {}
    for name, score in scores.items():
        order = np.argsort(score[negative], kind="stable")
        prepared[name] = (
            score[positive],
            block_of[ids[positive]],
            score[negative][order],
            block_of[ids[negative]][order],
        )
    rng = np.random.default_rng(seed)
    draws: dict[str, dict[str, list[float]]] = {n: {"auc": [], "recall": []} for n in scores}
    for _ in range(replicates):
        weights = rng.multinomial(used.size, np.full(used.size, 1.0 / used.size)).astype(float)
        for name, (pos, pos_b, neg, neg_b) in prepared.items():
            pos_w = weights[pos_b]
            if pos_w.sum() == 0:
                continue
            auc, recall = weighted_scores(pos, pos_w, neg, weights[neg_b], rate)
            draws[name]["auc"].append(auc)
            draws[name]["recall"].append(recall)
    out: dict[str, Any] = {"block size (cells)": size, "blocks": int(used.size)}
    for name, d in draws.items():
        out[name] = {"auc": _interval(d["auc"]), "recall at 1 %": _interval(d["recall"])}
    names = list(scores)
    if len(names) == 2 and len(draws[names[0]]["recall"]) == len(draws[names[1]]["recall"]):
        gain = np.subtract(draws[names[1]]["recall"], draws[names[0]]["recall"])
        out[f"{names[1]} minus {names[0]}, recall"] = _interval(list(gain))
    return out


def point(scores: dict[str, np.ndarray], positive: np.ndarray, negative: np.ndarray) -> dict:
    """The estimates the intervals are around, with every cell weighted once."""
    out = {}
    for name, score in scores.items():
        neg = np.sort(score[negative])
        pos = score[positive]
        auc, recall = weighted_scores(
            pos, np.ones(pos.size), neg, np.ones(neg.size), FALSE_ALARM_RATE
        )
        out[name] = {"auc": round(auc, 4), "recall at 1 %": round(recall, 4)}
    return out


def site_intervals(site: Site) -> dict[str, Any]:
    """Block-bootstrap intervals for the coherence level and the watch at one site."""
    inputs = site_inputs(site)
    if "status" in inputs:
        return inputs
    stable, cleared = inputs["stable"], inputs["cleared"]
    scores = {
        "coherence level, Sep-Nov": inputs["coherence"][LEVEL_SEASON],
        "two-signal watch": inputs["score"],
    }
    return {
        "site": site.name,
        "n cleared": int(cleared.sum()),
        "n stable forest": int(stable.sum()),
        "estimate": point(scores, cleared, stable),
        "intervals": [bootstrap(scores, cleared, stable, size=s) for s in BLOCK_SIZES],
    }


def main(argv: list[str] | None = None) -> int:
    """95 % spatial block-bootstrap intervals for recall at 1 % false alarms and AUC."""
    import argparse
    import json
    from pathlib import Path

    from understory_core.public_coherence import SITES, SOURCES

    parser = argparse.ArgumentParser(prog="understory-block-bootstrap", description=main.__doc__)
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    args = parser.parse_args(argv)
    summary = json.loads((args.dir / "summary.json").read_text())
    rows = []
    for row in summary["sites"]:
        result = site_intervals(SITES[row["site"]])
        rows.append(result)
        widths = [
            (i["block size (cells)"], i.get("two-signal watch", {}).get("recall at 1 %"))
            for i in result.get("intervals", [])
        ]
        print(f"{row['site']:20s} {result.get('estimate')} {widths}", flush=True)
    out = args.dir / "block-bootstrap.json"
    out.write_text(
        json.dumps(
            {
                "false_alarm_rate": FALSE_ALARM_RATE,
                "replicates": REPLICATES,
                "block sizes (cells)": list(BLOCK_SIZES),
                "cell": "3 arcseconds, about 90 m",
                "interval": "2.5th to 97.5th percentile of the replicates",
                "sites": rows,
                "sources": SOURCES,
            },
            indent=2,
        )
        + "\n"
    )
    print(f"wrote {out}")
    return 0
