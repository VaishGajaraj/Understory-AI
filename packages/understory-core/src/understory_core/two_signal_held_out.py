"""Does the two-signal watch keep its promise on forest it never saw?

Section 4.17 of the whitepaper set every threshold on all of a site's
stable forest. Section 4.14 showed that the coherence watch, calibrated
on 1,000 stable cells in one half of a tile, overshoots 1 % false alarms
in the other half at half the sites. This module puts the coherence watch
and the two-signal watch (VV coherence and VH backscatter drop since
December-February) through the same steps, side by side:

1. split each tile into an east and a west half;
2. draw 1,000 calibration cells, either stable forest in the other half
   (``nearby``, labels needed) or any forest standing at the end of 2019
   in the watched half itself (``self``, no labels for 2020);
3. rank every season and signal against those cells, keep each cell's
   highest rank, and set the threshold on the same cells at 1 %;
4. score the watched half: false alarms on its stable forest, recall on
   its 2020 clearings;
5. repeat for 50 draws and both directions.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from understory_core.edge_threshold import read_loss_before_2020
from understory_core.held_out import DRAWS, HELD_OUT_FALSE_ALARM_RATE, REFERENCE_CELLS
from understory_core.local_calibration import calibrate, flagged_share
from understory_core.matched_calibration import PRIOR_LOSS_SHARE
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
from understory_core.two_signal_watch import BASELINE, GROWING

DETECTORS = {
    "coherence watch": tuple(f"coherence {s}" for s in GROWING),
    "both watch": tuple(f"{sig} {s}" for sig in ("coherence", "vh-drop") for s in GROWING),
}
SAMPLES = ("nearby", "self")


def _rank(reference: np.ndarray, values: np.ndarray) -> np.ndarray:
    """Rank of each value among the reference values, 0 to 1, ties at their middle."""
    ref = np.sort(reference)
    lo = np.searchsorted(ref, values, side="left")
    hi = np.searchsorted(ref, values, side="right")
    return (lo + hi) / (2.0 * ref.size)


def watch_detect(
    layers: dict[str, np.ndarray],
    keys: tuple[str, ...],
    reference: np.ndarray,
    test_stable: np.ndarray,
    test_cleared: np.ndarray,
    *,
    rate: float = HELD_OUT_FALSE_ALARM_RATE,
) -> dict[str, float]:
    """Calibrate a watch over ``keys`` on the reference cells and score the test cells."""

    def score(cells: np.ndarray) -> np.ndarray:
        return np.max(np.stack([_rank(layers[k][reference], layers[k][cells]) for k in keys]), 0)

    threshold, share = calibrate(score(reference), rate)
    return {
        "false_alarm": flagged_share(score(test_stable), threshold, share),
        "recall": flagged_share(score(test_cleared), threshold, share),
    }


def held_out_trials(
    layers: dict[str, np.ndarray],
    stable: np.ndarray,
    cleared: np.ndarray,
    forest_before: np.ndarray,
    *,
    rng: np.random.Generator,
    draws: int = DRAWS,
    reference_cells: int = REFERENCE_CELLS,
) -> dict[str, Any]:
    """East-west trials for every detector and calibration sample; layers are 2-D grids."""
    w = stable.shape[1]
    ok = np.ones(stable.shape, bool)
    for layer in layers.values():
        ok &= np.isfinite(layer)
    east = np.zeros(stable.shape, bool)
    east[:, w // 2 :] = True
    flat = {k: v[ok] for k, v in layers.items()}
    stable_f, cleared_f, east_f, before_f = stable[ok], cleared[ok], east[ok], forest_before[ok]
    pooled: dict[str, dict[str, list[float]]] = {}
    by_direction: dict[str, dict[str, float]] = {}
    for calib_east in (True, False):
        calib_half = east_f if calib_east else ~east_f
        pools = {
            "nearby": np.flatnonzero(stable_f & calib_half),
            "self": np.flatnonzero(before_f & ~calib_half),
        }
        test_stable = np.flatnonzero(stable_f & ~calib_half)
        test_cleared = np.flatnonzero(cleared_f & ~calib_half)
        if test_cleared.size == 0:
            continue
        direction: dict[str, list[float]] = {}
        for _ in range(draws):
            for sample, pool in pools.items():
                if pool.size < reference_cells:
                    continue
                reference = rng.choice(pool, size=reference_cells, replace=False)
                for name, keys in DETECTORS.items():
                    got = watch_detect(flat, keys, reference, test_stable, test_cleared)
                    for metric, value in got.items():
                        label = f"{sample} {name} {metric}"
                        direction.setdefault(label, []).append(value)
                        pooled.setdefault(f"{sample} {name}", {}).setdefault(metric, []).append(
                            value
                        )
        name = "east-sets-west" if calib_east else "west-sets-east"
        by_direction[name] = {k: round(float(np.median(v)), 4) for k, v in direction.items()}
    out: dict[str, Any] = {"reference_cells": reference_cells, "median_by_direction": by_direction}
    q = [0.1, 0.5, 0.9]
    for label, metrics in pooled.items():
        out[label] = {
            "trials": len(metrics["recall"]),
            **{
                f"{m}_p10_p50_p90": [round(float(v), 4) for v in np.quantile(np.array(vals), q)]
                for m, vals in metrics.items()
            },
        }
    return out


def site_two_signal_held_out(site: Site, *, seed: int = 0) -> dict[str, Any]:
    """Read one site's coherence, VH backscatter and labels, and run the trials."""
    hansen = read_hansen(site)
    masks = loss_history_masks(hansen)
    layers: dict[str, np.ndarray] = {}
    vh: dict[str, np.ndarray] = {}
    for s in GROWING:
        layer = read_gssic(site, s, f"COH{DETECTION_INTERVAL_DAYS:02d}", "vv")
        if layer is None:
            return {"site": site.name, "status": f"no-coherence-{s}"}
        layers[f"coherence {s}"] = layer
    for s in (BASELINE, *GROWING):
        layer = read_gssic(site, s, "AMP", "vh")
        if layer is None:
            return {"site": site.name, "status": f"no-vh-{s}"}
        vh[s] = layer
    for s in GROWING:
        layers[f"vh-drop {s}"] = vh[BASELINE] - vh[s]
    prior = read_loss_before_2020(site)
    with np.errstate(invalid="ignore"):
        forest_before = (hansen["treecover2000"] >= MIN_TREECOVER_FOREST) & (
            np.nan_to_num(prior, nan=1.0) <= PRIOR_LOSS_SHARE
        )
    rng = np.random.default_rng(seed)
    return {
        "site": site.name,
        **held_out_trials(layers, masks[STABLE], masks[CLEARING], forest_before, rng=rng),
    }


def main(argv: list[str] | None = None) -> int:
    """Score the coherence and two-signal watches on held-out halves of every site."""
    import argparse
    import json
    from pathlib import Path

    from understory_core.public_coherence import SITES, SOURCES

    parser = argparse.ArgumentParser(
        prog="understory-two-signal-held-out", description=main.__doc__
    )
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    args = parser.parse_args(argv)
    summary = json.loads((args.dir / "summary.json").read_text())
    rows = []
    for row in summary["sites"]:
        result = site_two_signal_held_out(SITES[row["site"]])
        rows.append(result)
        print(f"{row['site']:22s}", json.dumps(result.get("median_by_direction")), flush=True)
    out = args.dir / "two-signal-held-out.json"
    out.write_text(
        json.dumps(
            {
                "interval_days": DETECTION_INTERVAL_DAYS,
                "target_false_alarm_rate": HELD_OUT_FALSE_ALARM_RATE,
                "detectors": {k: list(v) for k, v in DETECTORS.items()},
                "samples": {
                    "nearby": "1,000 stable-forest cells in the other half of the tile",
                    "self": "1,000 cells of forest standing at the end of 2019 in the "
                    "watched half itself, no 2020 labels",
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


if __name__ == "__main__":
    raise SystemExit(main())
