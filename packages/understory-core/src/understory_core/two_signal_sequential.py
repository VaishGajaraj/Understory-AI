"""Do the two no-label gains add up: a second signal, and dropping what is flagged?

Section 4.16 of the whitepaper found that a self-set season watch on
coherence finds more if each season drops the cells flagged earlier in
the year. Section 4.18 found that a self-set watch also finds more if it
reads the drop in VH backscatter beside coherence. This module does both,
on each whole tile, with no 2020 labels:

1. start from forest standing at the end of 2019;
2. in March-May, June-August and September-November in turn, rank each
   signal against the season's reference forest, take each cell's highest
   rank over the signals, and flag the cells above a threshold set on the
   same forest at a third of the 1 % yearly budget;
3. ``self-watch`` uses the whole forest every season; ``cleaned-watch``
   drops cells flagged in earlier seasons before ranking.

Coherence alone and coherence with the VH drop since December-February go
through the same steps. Labels are used only to score the result.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from understory_core.edge_threshold import PRIOR_LOSS_SHARE, read_loss_before_2020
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
from understory_core.sequential_calibration import YEAR_RATE, _flag, score
from understory_core.two_signal_held_out import _rank
from understory_core.two_signal_watch import BASELINE, GROWING

SIGNAL_SETS = {"coherence": ("coherence",), "both": ("coherence", "vh-drop")}


def season_score(
    signals: dict[str, dict[str, np.ndarray]],
    names: tuple[str, ...],
    season: str,
    reference: np.ndarray,
) -> np.ndarray:
    """Each cell's highest rank over ``names`` in one season, against the reference cells."""
    return np.max(
        np.stack([_rank(signals[n][season][reference], signals[n][season]) for n in names]), 0
    )


def sequential_flags(
    signals: dict[str, dict[str, np.ndarray]],
    forest: np.ndarray,
    *,
    rate: float = YEAR_RATE,
    seed: int = 0,
) -> dict[str, np.ndarray]:
    """Self-set and cleaned season watches for each signal set, over ``forest`` cells."""
    rng = np.random.default_rng(seed)
    per_season = rate / len(GROWING)
    flags: dict[str, np.ndarray] = {}
    for set_name, names in SIGNAL_SETS.items():
        self_watch = np.zeros(forest.shape, bool)
        cleaned = np.zeros(forest.shape, bool)
        for s in GROWING:
            whole = season_score(signals, names, s, forest)
            self_watch |= _flag(whole, whole[forest], per_season, rng) & forest
            unflagged = forest & ~cleaned
            kept = season_score(signals, names, s, unflagged)
            cleaned |= _flag(kept, kept[unflagged], per_season, rng) & unflagged
        flags[f"{set_name} self-watch"] = self_watch
        flags[f"{set_name} cleaned-watch"] = cleaned
    return flags


def site_two_signal_sequential(site: Site) -> dict[str, Any]:
    """Read one site's coherence, VH backscatter and labels, flag with no 2020 labels, score."""
    inputs = site_signals(site)
    if "status" in inputs:
        return inputs
    forest, stable, cleared = inputs["forest"], inputs["stable"], inputs["cleared"]
    return {
        "site": site.name,
        "forest_cells": int(forest.sum()),
        "forest_cleared_2020_share": (
            round(float(np.mean(cleared[forest])), 4) if forest.any() else None
        ),
        **score(sequential_flags(inputs["signals"], forest), stable, cleared),
    }


def site_signals(site: Site) -> dict[str, Any]:
    """One site's coherence and VH-drop layers, its watched forest and its labels.

    Returns a dict with ``status`` set when the site cannot be read.
    """
    hansen = read_hansen(site)
    masks = loss_history_masks(hansen)
    coherence: dict[str, np.ndarray] = {}
    vh: dict[str, np.ndarray] = {}
    for s in GROWING:
        layer = read_gssic(site, s, f"COH{DETECTION_INTERVAL_DAYS:02d}", "vv")
        if layer is None:
            return {"site": site.name, "status": f"no-coherence-{s}"}
        coherence[s] = layer
    for s in (BASELINE, *GROWING):
        layer = read_gssic(site, s, "AMP", "vh")
        if layer is None:
            return {"site": site.name, "status": f"no-vh-{s}"}
        vh[s] = layer
    signals = {"coherence": coherence, "vh-drop": {s: vh[BASELINE] - vh[s] for s in GROWING}}
    ok = np.ones(masks[STABLE].shape, bool)
    for layers in signals.values():
        for layer in layers.values():
            ok &= np.isfinite(layer)
    prior = read_loss_before_2020(site)
    with np.errstate(invalid="ignore"):
        forest = (
            ok
            & (hansen["treecover2000"] >= MIN_TREECOVER_FOREST)
            & (np.nan_to_num(prior, nan=1.0) <= PRIOR_LOSS_SHARE)
        )
    return {
        "signals": signals,
        "forest": forest,
        "stable": masks[STABLE] & forest,
        "cleared": masks[CLEARING] & forest,
        # 2020 clearing before the watch's forest mask, and the 2001-2019 loss share,
        # for studies that need whole clearings or the distance to earlier loss.
        "cleared-any": masks[CLEARING],
        "prior": prior,
        # Per-cell share of 30 m pixels Hansen marks lost in 2020, and 2000 tree cover (%).
        "loss-2020 share": hansen[CLEARING],
        "treecover2000": hansen["treecover2000"],
    }


def main(argv: list[str] | None = None) -> int:
    """Score self-set and cleaned season watches on coherence alone and with VH, at every site."""
    import argparse
    import json
    from pathlib import Path

    from understory_core.public_coherence import SITES, SOURCES

    parser = argparse.ArgumentParser(
        prog="understory-two-signal-sequential", description=main.__doc__
    )
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    args = parser.parse_args(argv)
    summary = json.loads((args.dir / "summary.json").read_text())
    rows = []
    for row in summary["sites"]:
        result = site_two_signal_sequential(SITES[row["site"]])
        rows.append(result)
        print(
            f"{row['site']:20s} "
            + "  ".join(
                f"{k}: {v.get('false_alarm')}/{v.get('recall')}"
                for k, v in result.items()
                if isinstance(v, dict)
            ),
            flush=True,
        )
    out = args.dir / "two-signal-sequential.json"
    out.write_text(
        json.dumps(
            {
                "interval_days": DETECTION_INTERVAL_DAYS,
                "target_false_alarm_rate_per_year": YEAR_RATE,
                "reference": "forest at the end of 2019: canopy >= 70 % in 2000, "
                "at most 5 % lost 2001-2019",
                "signal_sets": {k: list(v) for k, v in SIGNAL_SETS.items()},
                "seasons": list(GROWING),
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
