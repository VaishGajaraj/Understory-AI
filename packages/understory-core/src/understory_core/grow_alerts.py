"""Can a looser threshold next to an alert find partly cleared cells?

Section 4.27 found that most of the loss area the watch misses lies in
cells less than half cleared. Such a cell usually sits beside a cell that
was cleared outright, the edge of the same clearing. Image analysis has a
standard answer for edges: hysteresis thresholding. A strict threshold
picks seed alerts, and a looser one grows each seed into the touching
cells (eight-way) whose score is still unusual.

This module tries that on the two-signal watch. For each looser
threshold (a quantile of the stable-forest score) it raises the strict
one until the grown map again flags 1 % of stable forest, so every
variant is compared at the same false-alarm rate as the plain watch. It
reports the share of cleared cells found, the share of the 2020 loss
area found and the share of loss in cells less than half lost that is
flagged.

Two kinds of growth are tried: ``connected`` (classic hysteresis, which
follows loose cells as far as they reach) and ``ring`` (only the cells
touching a seed). A variant whose map cannot be brought back to 1 %
false alarms, because its loose cells join into one web across the
forest, is marked as not holding the rate and is never picked as best.
"""

from __future__ import annotations

from typing import Any, cast

import numpy as np
from scipy import ndimage

from understory_core.alert_anatomy import site_inputs
from understory_core.loss_area import area_found
from understory_core.miss_anatomy import FALSE_ALARM_RATE, WATCH
from understory_core.public_coherence import DETECTION_INTERVAL_DAYS, Site
from understory_core.public_coherence import share as share_of
from understory_core.thresholds import calibrate, flag

GROW_QUANTILES = (0.9, 0.95, 0.97, 0.98)
MODES = ("connected", "ring")
RATE_TOLERANCE = 1.05  # a variant holds the rate if its false alarms are within 5 % of it
EIGHT_WAY = np.ones((3, 3), bool)
BISECTION_STEPS = 25


def grow(score: np.ndarray, seed: float, loose: float, mode: str = "connected") -> np.ndarray:
    """Seed cells (above ``seed``) plus loose cells (above ``loose``) next to them.

    ``connected`` keeps every loose cell joined to a seed through other
    loose cells (hysteresis); ``ring`` keeps only loose cells that touch a
    seed directly.
    """
    with np.errstate(invalid="ignore"):
        low = score > loose
        high = score > seed
    if mode == "ring":
        near = np.asarray(ndimage.binary_dilation(high, structure=EIGHT_WAY), dtype=bool)
        return high | (low & near)
    labeled = cast(tuple[np.ndarray, int], ndimage.label(low, structure=EIGHT_WAY))
    labels = labeled[0].astype(np.int64)
    keep = np.zeros(labeled[1] + 1, bool)
    keep[np.unique(labels[high & low])] = True
    keep[0] = False
    return keep[labels] | high


def seed_for_rate(
    score: np.ndarray, stable: np.ndarray, loose_q: float, rate: float, mode: str = "connected"
) -> float:
    """Lowest seed threshold whose grown map flags at most ``rate`` of stable forest.

    A higher seed only removes seeds, so the grown map shrinks and the
    false-alarm share falls as the seed rises; a bisection on the
    stable-forest score quantile finds the edge.
    """
    negative = score[stable]
    loose = float(np.quantile(negative, loose_q))
    lo, hi = loose_q, 1.0
    for _ in range(BISECTION_STEPS):
        mid = (lo + hi) / 2
        if grow(score, float(np.quantile(negative, mid)), loose, mode)[stable].mean() <= rate:
            hi = mid
        else:
            lo = mid
    return float(np.quantile(negative, hi))


def scored(
    flagged: np.ndarray,
    stable: np.ndarray,
    cleared: np.ndarray,
    share: np.ndarray,
    valid: np.ndarray,
) -> dict[str, Any]:
    """False alarms, cleared cells found, loss area found and partial-cell area flagged."""
    loss = np.where(valid & np.isfinite(share), share, 0.0)
    partial = (loss > 0) & (loss < 0.5)
    area = area_found(share, flagged, valid)
    return {
        "false alarms": share_of(flagged[stable]),
        "2020 clearings found": share_of(flagged[cleared]),
        "loss area found": area["loss area found"],
        "partly cleared loss flagged": round(
            float(loss[partial & flagged].sum() / loss[partial].sum()), 4
        )
        if loss[partial].sum()
        else None,
    }


def site_growth(site: Site) -> dict[str, Any]:
    """The plain watch and each grown variant, all at 1 % false alarms."""
    inputs = site_inputs(site)
    if "status" in inputs:
        return inputs
    score, stable, cleared, valid = (inputs[k] for k in ("score", "stable", "cleared", "valid"))
    share = inputs["hansen"]["cut-during-2020"]
    plain, tie_share = calibrate(score[stable], FALSE_ALARM_RATE)
    flagged = valid & flag(score, plain, tie_share)
    out: dict[str, Any] = {
        "site": site.name,
        "plain": scored(flagged, stable, cleared, share, valid),
        "grown": {mode: {} for mode in MODES},
    }
    for mode in MODES:
        for q in GROW_QUANTILES:
            seed = seed_for_rate(score, stable, q, FALSE_ALARM_RATE, mode)
            grown = valid & grow(score, seed, float(np.quantile(score[stable], q)), mode)
            row = scored(grown, stable, cleared, share, valid)
            out["grown"][mode][f"{q:.2f}"] = {
                "seed quantile": round(float((score[stable] <= seed).mean()), 4),
                "holds the rate": row["false alarms"] <= FALSE_ALARM_RATE * RATE_TOLERANCE,
                **row,
            }
    return out


def best(variants: dict[str, dict[str, Any]]) -> tuple[str, dict[str, Any]] | None:
    """The variant that finds the most loss area while holding the false-alarm rate."""
    held = [(q, v) for q, v in variants.items() if v["holds the rate"]]
    return max(held, key=lambda qv: qv[1]["loss area found"] or 0) if held else None


def main(argv: list[str] | None = None) -> int:
    """Grow the watch's alerts into touching cells and compare at 1 % false alarms."""
    import argparse
    import json
    from pathlib import Path

    from understory_core.public_coherence import SITES, SOURCES

    parser = argparse.ArgumentParser(prog="understory-grow-alerts", description=main.__doc__)
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    args = parser.parse_args(argv)
    summary = json.loads((args.dir / "summary.json").read_text())
    rows = []
    for row in summary["sites"]:
        result = site_growth(SITES[row["site"]])
        rows.append(result)
        if "plain" in result:
            picks = {m: best(result["grown"][m]) for m in MODES}
            print(
                f"{row['site']:20s} plain {result['plain']['loss area found']} "
                + " ".join(
                    f"{m} {p[0]}:{p[1]['loss area found']}" if p else f"{m} none"
                    for m, p in picks.items()
                ),
                flush=True,
            )
    out = args.dir / "grow-alerts.json"
    out.write_text(
        json.dumps(
            {
                "interval_days": DETECTION_INTERVAL_DAYS,
                "watch": WATCH,
                "false_alarm_rate": FALSE_ALARM_RATE,
                "grow_quantiles": list(GROW_QUANTILES),
                "neighbours": "eight-way",
                "modes": {
                    "connected": "loose cells joined to a seed through loose cells",
                    "ring": "loose cells touching a seed",
                },
                "sites": rows,
                "sources": SOURCES,
            },
            indent=2,
        )
        + "\n"
    )
    print(f"wrote {out}")
    return 0
