"""Does reading along lines find narrow clearings better than one cell at a time?

Roads, skid trails and strip clearings are long and narrow. One a few tens
of metres wide covers only part of each ~90 m cell it crosses, and section
4.4 of the whitepaper measures that such partly cleared cells are rarely
found one at a time. If the clearing is continuous, its cells line up, and
averaging along the line should lift the signal above the noise while
averaging stable forest leaves it at the floor.

This module tests that on real data. For each site it scores every cell
three ways, sets each score's threshold on stable forest at the same
false-alarm rate, and compares recall:

- ``cell``: the cell's own 12-day coherence (the paper's level score);
- ``box3``: the mean over the 3 x 3 block around the cell, the control for
  plain smoothing;
- ``line5``: the highest of four means along 5-cell lines through the cell
  (east-west, north-south and both diagonals).

Positives are closed-forest cells cleared only in 2020, split by shape
using the Hansen loss shares of their 8 neighbours:

- ``partial-linear``: 5-30 % cleared, with neighbours on two opposite
  sides cleared in 2020 and neighbours on the two sides across them with
  under 5 % lost in 2020, so a thin line of 2020 loss runs through the
  cell. The side neighbours are not checked for forest in 2000 or for loss
  in other years, so the line may run beside open ground;
- ``partial-edge``: 5-30 % cleared, next to a cell that is at least 75 %
  cleared, so the cell sits on the edge of a larger clearing;
- ``partial-other``: the remaining 5-30 % cleared cells;
- ``mostly-cleared``: 75-100 % cleared.

Coherence is stored in steps of 0.01, so many cells tie at a threshold.
Recall is therefore read at exactly the target false-alarm rate, counting
the tied cells in proportion (the randomised test of Neyman and Pearson).
Without that, a score with coarser steps would be judged at a lower
false-alarm rate than the others.

The shape test is a proxy: it finds cells on thin lines of loss, which
include roads but also strip clearings and narrow edges. No road map is
used.
"""

from __future__ import annotations

import warnings
from typing import Any

import numpy as np

from understory_core.public_coherence import (
    CLEARING,
    DETECTION_INTERVAL_DAYS,
    MIN_DETECTION_CELLS,
    MIN_TREECOVER_FOREST,
    STABLE,
    Site,
    loss_history_masks,
    read_gssic,
    read_hansen,
)

LINE_FALSE_ALARM_RATE = 0.01
PARTIAL = (0.05, 0.3)
MOSTLY = 0.75
NEIGHBOUR_LOSS = 0.05
LINE_LENGTH = 5
MIN_LINE_CELLS = 50  # fewer than MIN_DETECTION_CELLS: thin lines of loss are rare
CLASSES = ("partial-linear", "partial-edge", "partial-other", "mostly-cleared")
DIRECTIONS = ((0, 1), (1, 0), (1, 1), (1, -1))  # (dy, dx): E-W, N-S, both diagonals


def _shift(a: np.ndarray, dy: int, dx: int) -> np.ndarray:
    """``a`` moved so out[y, x] = a[y + dy, x + dx]; cells shifted in from outside are NaN."""
    out = np.full(a.shape, np.nan, dtype=np.float32)
    h, w = a.shape
    ys = slice(max(0, -dy), min(h, h - dy))
    xs = slice(max(0, -dx), min(w, w - dx))
    yd = slice(max(0, dy), min(h, h + dy))
    xd = slice(max(0, dx), min(w, w + dx))
    out[ys, xs] = a[yd, xd]
    return out


def _nanmean(stack: list[np.ndarray]) -> np.ndarray:
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", category=RuntimeWarning)
        return np.nanmean(np.stack(stack), axis=0)


def line_scores(layer: np.ndarray) -> dict[str, np.ndarray]:
    """The three scores for every cell of one coherence layer."""
    layer = layer.astype(np.float32)
    box = [_shift(layer, dy, dx) for dy in (-1, 0, 1) for dx in (-1, 0, 1)]
    half = LINE_LENGTH // 2
    lines = [
        _nanmean([_shift(layer, k * dy, k * dx) for k in range(-half, half + 1)])
        for dy, dx in DIRECTIONS
    ]
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", category=RuntimeWarning)
        line5 = np.nanmax(np.stack(lines), axis=0)
    line5[~np.isfinite(layer)] = np.nan
    box3 = _nanmean(box)
    box3[~np.isfinite(layer)] = np.nan
    return {"cell": layer, "box3": box3, "line5": line5}


def shape_masks(hansen: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
    """Positive cells by how much was cleared and how the loss around them is laid out."""
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", category=RuntimeWarning)
        forest = hansen["treecover2000"] >= MIN_TREECOVER_FOREST
        share = np.nan_to_num(hansen[CLEARING].astype(np.float32), nan=0.0)
        only_2020 = (hansen["loss-any"] - hansen[CLEARING]) <= 0.1
    base = forest & only_2020

    def around(mask: np.ndarray) -> dict[tuple[int, int], np.ndarray]:
        m = mask.astype(np.float32)
        return {
            (dy, dx): np.nan_to_num(_shift(m, dy, dx), nan=0.0) > 0
            for dy in (-1, 0, 1)
            for dx in (-1, 0, 1)
            if (dy, dx) != (0, 0)
        }

    lossy = around(share >= NEIGHBOUR_LOSS)
    cleared = around(share >= MOSTLY)
    perpendicular = {(0, 1): (1, 0), (1, 0): (0, 1), (1, 1): (1, -1), (1, -1): (1, 1)}
    linear = np.zeros(share.shape, bool)
    for (dy, dx), (py, px) in perpendicular.items():
        along = lossy[(dy, dx)] & lossy[(-dy, -dx)]
        across = ~lossy[(py, px)] & ~lossy[(-py, -px)]
        linear |= along & across
    edge = np.zeros(share.shape, bool)
    for n in cleared.values():
        edge |= n
    partial = base & (share >= PARTIAL[0]) & (share < PARTIAL[1])
    return {
        "partial-linear": partial & linear,
        "partial-edge": partial & ~linear & edge,
        "partial-other": partial & ~linear & ~edge,
        "mostly-cleared": base & (share >= MOSTLY),
    }


def recall_at_rate(
    positive: np.ndarray, negative: np.ndarray, false_alarm_rate: float
) -> tuple[float, float]:
    """Threshold and recall at exactly ``false_alarm_rate``, ties counted in proportion.

    The threshold is a value of ``negative`` (inverted-CDF quantile), as in
    ``local_calibration.calibrate``, so the in-sample rate is exact.
    """
    if negative.size == 0:
        raise ValueError("cannot set a threshold on an empty negative sample")
    threshold = float(np.quantile(negative, 1 - false_alarm_rate, method="inverted_cdf"))
    above = float((negative > threshold).mean())
    tied = float((negative == threshold).mean())
    share = 0.0 if tied == 0 else min(1.0, max(0.0, (false_alarm_rate - above) / tied))
    recall = float((positive > threshold).mean()) + share * float((positive == threshold).mean())
    return threshold, recall


def compare_scores(
    layer: np.ndarray,
    stable: np.ndarray,
    positives: dict[str, np.ndarray],
    *,
    false_alarm_rate: float = LINE_FALSE_ALARM_RATE,
) -> dict[str, Any]:
    """Recall of each score for each positive class, thresholds set on stable forest."""
    out: dict[str, Any] = {"target_false_alarm_rate": false_alarm_rate, "scores": {}}
    for name, score in line_scores(layer).items():
        neg = score[stable & np.isfinite(score)]
        if neg.size < MIN_DETECTION_CELLS:
            out["scores"][name] = {"status": "too-few-cells"}
            continue
        row: dict[str, Any] = {}
        for cls, mask in positives.items():
            cells = mask & np.isfinite(score)
            n = int(cells.sum())
            row[cls] = {"n": n}
            threshold, recall = recall_at_rate(score[cells], neg, false_alarm_rate)
            row["threshold"] = round(threshold, 4)
            if n >= MIN_LINE_CELLS:
                row[cls]["recall"] = round(recall, 4)
        out["scores"][name] = row
    return out


def site_line_reading(site: Site, season: str, *, pol: str = "vv") -> dict[str, Any]:
    """Read one site's coherence and labels and compare the three scores."""
    hansen = read_hansen(site)
    layer = read_gssic(site, season, f"COH{DETECTION_INTERVAL_DAYS:02d}", pol)
    if layer is None:
        return {"site": site.name, "season": season, "status": "no-coherence"}
    result = compare_scores(layer, loss_history_masks(hansen)[STABLE], shape_masks(hansen))
    return {"site": site.name, "season": season, **result}


def pooled_recall(rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Recall over all sites, each site's recall weighted by its number of positive cells."""
    out: dict[str, dict[str, Any]] = {}
    for name in ("cell", "box3", "line5"):
        out[name] = {}
        for cls in CLASSES:
            found = total = 0.0
            for row in rows:
                entry = row.get("scores", {}).get(name, {}).get(cls, {})
                if "recall" in entry:
                    found += entry["recall"] * entry["n"]
                    total += entry["n"]
            out[name][cls] = {"n": int(total), "recall": round(found / total, 4) if total else None}
    return out


def main(argv: list[str] | None = None) -> int:
    """Test line reading on every scored site, in its best season from summary.json."""
    import argparse
    import json
    from pathlib import Path

    from understory_core.public_coherence import SITES, SOURCES

    parser = argparse.ArgumentParser(prog="understory-line-reading", description=main.__doc__)
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    args = parser.parse_args(argv)
    summary = json.loads((args.dir / "summary.json").read_text())
    rows = []
    for row in summary["sites"]:
        result = site_line_reading(SITES[row["site"]], row["best_season"])
        rows.append(result)
        scores = result.get("scores", {})
        print(
            f"{row['site']:22s} {row['best_season']:6s} "
            + "  ".join(
                f"{name}: "
                + "/".join(str(scores.get(name, {}).get(c, {}).get("recall")) for c in CLASSES)
                for name in ("cell", "box3", "line5")
            )
        )
    out = args.dir / "line-reading.json"
    out.write_text(
        json.dumps(
            {
                "interval_days": DETECTION_INTERVAL_DAYS,
                "negative": STABLE,
                "line_length_cells": LINE_LENGTH,
                "partial_share": list(PARTIAL),
                "pooled": pooled_recall(rows),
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
