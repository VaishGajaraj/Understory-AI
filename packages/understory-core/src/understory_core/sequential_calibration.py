"""Win back recall from a self-set threshold by dropping cells already flagged.

Section 4.15 of the whitepaper found that a threshold set on the watched
forest itself, with no labels, never overshoots its false-alarm target but
finds fewer clearings, because the year's clearings sit in its sample and
push it up. A monitor that runs all year can remove what it has already
flagged before setting the next threshold. This module tests that on the
2020 seasons, in order:

1. start from forest standing at the end of 2019 (public labels, no
   knowledge of 2020);
2. for each of Mar-May, Jun-Aug and Sep-Nov, set the season's threshold
   on that forest, flag cells above it, and add them to the flagged set;
3. ``self-watch`` sets every season's threshold on the whole forest;
   ``cleaned-watch`` drops cells flagged in earlier seasons first.

Each season targets a third of the 1 % budget, so the year aims at 1 %.
Both are scored with labels only at the end: false alarms on stable
forest and recall on 2020 clearings. The year-end self-set threshold of
section 4.15 is kept for comparison.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from understory_core.edge_threshold import PRIOR_LOSS_SHARE, read_loss_before_2020
from understory_core.local_calibration import calibrate
from understory_core.public_coherence import (
    CLEARING,
    DETECTION_INTERVAL_DAYS,
    MIN_TREECOVER_FOREST,
    STABLE,
    Site,
    loss_history_masks,
    read_gssic,
    read_hansen,
)

YEAR_RATE = 0.01
SEASONS = ("spring", "summer", "fall")


def _flag(
    values: np.ndarray, reference: np.ndarray, rate: float, rng: np.random.Generator
) -> np.ndarray:
    """Boolean flags for ``values`` above the threshold set on ``reference``.

    Coherence is stored in 0.01 steps, so many cells tie at the threshold;
    a random draw of them, in the share ``calibrate`` reports, is flagged.
    """
    threshold, share = calibrate(reference, rate)
    above = values > threshold
    above |= (values == threshold) & (rng.random(values.shape) < share)
    return above


def sequential_flags(
    layers: dict[str, np.ndarray],
    forest: np.ndarray,
    *,
    rate: float = YEAR_RATE,
    seed: int = 0,
) -> dict[str, np.ndarray]:
    """Flags for the year-end, self-watch and cleaned-watch detectors over ``forest`` cells."""
    rng = np.random.default_rng(seed)
    per_season = rate / len(SEASONS)
    year_end = _flag(layers["fall"], layers["fall"][forest], rate, rng) & forest
    self_watch = np.zeros(forest.shape, bool)
    cleaned = np.zeros(forest.shape, bool)
    for s in SEASONS:
        values = layers[s]
        self_watch |= _flag(values, values[forest], per_season, rng) & forest
        unflagged = forest & ~cleaned
        cleaned |= _flag(values, values[unflagged], per_season, rng) & unflagged
    return {"self year-end": year_end, "self-watch": self_watch, "cleaned-watch": cleaned}


def score(flags: dict[str, np.ndarray], stable: np.ndarray, cleared: np.ndarray) -> dict[str, Any]:
    """False alarms on stable forest and recall on cleared cells, per detector."""

    def share(selection: np.ndarray) -> float | None:  # None, not NaN, for an empty class
        return round(float(selection.mean()), 4) if selection.size else None

    return {
        name: {"false_alarm": share(f[stable]), "recall": share(f[cleared])}
        for name, f in flags.items()
    }


def site_sequential(site: Site, *, pol: str = "vv") -> dict[str, Any]:
    """Read one site's seasons and labels, flag with no 2020 labels, then score."""
    hansen = read_hansen(site)
    masks = loss_history_masks(hansen)
    layers = {}
    ok = np.ones(masks[STABLE].shape, bool)
    for s in SEASONS:
        layer = read_gssic(site, s, f"COH{DETECTION_INTERVAL_DAYS:02d}", pol)
        if layer is None:
            return {"site": site.name, "status": f"no-{s}"}
        layers[s] = layer
        ok &= np.isfinite(layer)
    prior = read_loss_before_2020(site)
    with np.errstate(invalid="ignore"):
        forest = (
            ok
            & (hansen["treecover2000"] >= MIN_TREECOVER_FOREST)
            & (np.nan_to_num(prior, nan=1.0) <= PRIOR_LOSS_SHARE)
        )
    stable, cleared = masks[STABLE] & forest, masks[CLEARING] & forest
    flags = sequential_flags(layers, forest)
    return {
        "site": site.name,
        "forest_cells": int(forest.sum()),
        "forest_cleared_2020_share": round(float(np.mean(cleared[forest])), 4),
        **score(flags, stable, cleared),
    }


def main(argv: list[str] | None = None) -> int:
    """Score self-set thresholds that drop cells flagged in earlier seasons, at every site."""
    import argparse
    import json
    from pathlib import Path

    from understory_core.public_coherence import SITES, SOURCES

    parser = argparse.ArgumentParser(
        prog="understory-sequential-calibration", description=main.__doc__
    )
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    args = parser.parse_args(argv)
    summary = json.loads((args.dir / "summary.json").read_text())
    rows = []
    for row in summary["sites"]:
        result = site_sequential(SITES[row["site"]])
        rows.append(result)
        print(
            f"{row['site']:20s} "
            + "  ".join(
                f"{d}: fa {result.get(d, {}).get('false_alarm')} "
                f"recall {result.get(d, {}).get('recall')}"
                for d in ("self year-end", "self-watch", "cleaned-watch")
            )
        )
    out = args.dir / "sequential-calibration.json"
    out.write_text(
        json.dumps(
            {
                "interval_days": DETECTION_INTERVAL_DAYS,
                "target_false_alarm_rate_per_year": YEAR_RATE,
                "reference": "forest at the end of 2019: canopy >= 70 % in 2000, no loss 2001-2019",
                "seasons": list(SEASONS),
                "negative": STABLE,
                "positive": CLEARING,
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
