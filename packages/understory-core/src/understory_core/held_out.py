"""What would someone actually get? The best recipe, scored on forest it never saw.

Sections 4.3-4.12 of the whitepaper set each threshold on all of a site's
stable forest and score on the same site, which flatters every number a
little. This module runs the recipe the paper arrives at the way a user
would, with nothing tuned on the cells it is scored on:

1. split each 1 degree tile into an east and a west half;
2. in one half, draw 1,000 stable-forest cells at random (section 4.11);
3. from those cells alone, set the threshold, and for the season watch
   also the per-season ranks (section 4.10);
4. score the other half: false alarms on its stable forest and recall on
   its 2020 clearings;
5. repeat for 50 draws and both directions.

Two detectors go through the same steps: the Sep-Nov value alone and the
Mar-Nov season watch. Both target 1 % false alarms.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from understory_core.edge_threshold import distance_bands, read_loss_before_2020
from understory_core.local_calibration import calibrate, flagged_share
from understory_core.public_coherence import (
    CLEARING,
    DETECTION_INTERVAL_DAYS,
    STABLE,
    Site,
    loss_history_masks,
    read_gssic,
    read_hansen,
)

HELD_OUT_FALSE_ALARM_RATE = 0.01
REFERENCE_CELLS = 1000
DRAWS = 50
WATCH_SEASONS = ("spring", "summer", "fall")


def _rank(reference: np.ndarray, values: np.ndarray) -> np.ndarray:
    """Rank of each value among the reference values, 0 to 1, ties at their middle."""
    ref = np.sort(reference)
    lo = np.searchsorted(ref, values, side="left")
    hi = np.searchsorted(ref, values, side="right")
    return (lo + hi) / (2.0 * ref.size)


def run_detectors(
    layers: dict[str, np.ndarray],
    reference: np.ndarray,
    test_stable: np.ndarray,
    test_cleared: np.ndarray,
    *,
    rate: float = HELD_OUT_FALSE_ALARM_RATE,
) -> dict[str, dict[str, float]]:
    """Calibrate both detectors on the ``reference`` cells and score the test cells.

    ``layers`` hold every season as ``(cells,)`` arrays already flattened in
    the same order as the masks. ``reference`` indexes the calibration cells.
    """
    out: dict[str, dict[str, float]] = {}
    fall = layers["fall"]
    threshold, share = calibrate(fall[reference], rate)
    out["year-end"] = {
        "false_alarm": flagged_share(fall[test_stable], threshold, share),
        "recall": flagged_share(fall[test_cleared], threshold, share),
    }
    ref_watch = np.max(
        np.stack([_rank(layers[s][reference], layers[s][reference]) for s in WATCH_SEASONS]),
        axis=0,
    )
    threshold, share = calibrate(ref_watch, rate)

    def watch(cells: np.ndarray) -> np.ndarray:
        return np.max(
            np.stack([_rank(layers[s][reference], layers[s][cells]) for s in WATCH_SEASONS]),
            axis=0,
        )

    out["season-watch"] = {
        "false_alarm": flagged_share(watch(test_stable), threshold, share),
        "recall": flagged_share(watch(test_cleared), threshold, share),
    }
    return out


def held_out_trials(
    layers: dict[str, np.ndarray],
    stable: np.ndarray,
    cleared: np.ndarray,
    *,
    draws: int = DRAWS,
    reference_cells: int = REFERENCE_CELLS,
    rng: np.random.Generator,
    near_old_loss: np.ndarray | None = None,
) -> dict[str, Any]:
    """East-west held-out trials for both detectors; ``layers`` are 2-D season grids.

    ``near_old_loss`` optionally marks cells within two cells of earlier
    clearing, to report how much of each half's stable forest sits there.
    """
    h, w = stable.shape
    ok = np.ones(stable.shape, bool)
    for s in WATCH_SEASONS:
        ok &= np.isfinite(layers[s])
    east = np.zeros(stable.shape, bool)
    east[:, w // 2 :] = True
    flat = {s: layers[s][ok] for s in WATCH_SEASONS}
    stable_f, cleared_f, east_f = stable[ok], cleared[ok], east[ok]
    results: dict[str, dict[str, list[float]]] = {
        d: {"false_alarm": [], "recall": []} for d in ("year-end", "season-watch")
    }
    by_direction: dict[str, dict[str, list[float]]] = {}
    for calib_east in (True, False):
        calib_half = east_f if calib_east else ~east_f
        pool = np.flatnonzero(stable_f & calib_half)
        test_stable = np.flatnonzero(stable_f & ~calib_half)
        test_cleared = np.flatnonzero(cleared_f & ~calib_half)
        if pool.size < reference_cells or test_cleared.size == 0:
            continue
        name = "east-sets-west" if calib_east else "west-sets-east"
        direction: dict[str, list[float]] = {}
        for _ in range(draws):
            reference = rng.choice(pool, size=reference_cells, replace=False)
            scored = run_detectors(flat, reference, test_stable, test_cleared)
            for d, vals in scored.items():
                for k, v in vals.items():
                    results[d][k].append(v)
                    direction.setdefault(f"{d} {k}", []).append(v)
        by_direction[name] = direction
    out: dict[str, Any] = {"reference_cells": reference_cells}
    if near_old_loss is not None:
        out["stable_near_old_loss_share"] = {
            half: round(float(np.mean(near_old_loss[stable & side])), 4)
            for half, side in (("east", east), ("west", ~east))
        }
    out |= {
        "median_by_direction": {
            name: {k: round(float(np.median(v)), 4) for k, v in vals.items()}
            for name, vals in by_direction.items()
        },
    }
    for d, vals in results.items():
        if not vals["recall"]:
            out[d] = {"status": "too-few-cells"}
            continue
        fa, rc = np.array(vals["false_alarm"]), np.array(vals["recall"])
        q = [0.1, 0.5, 0.9]
        out[d] = {
            "trials": int(fa.size),
            "false_alarm_p10_p50_p90": [round(float(v), 4) for v in np.quantile(fa, q)],
            "recall_p10_p50_p90": [round(float(v), 4) for v in np.quantile(rc, q)],
        }
    return out


def site_held_out(site: Site, *, pol: str = "vv", seed: int = 0) -> dict[str, Any]:
    """Read one site's seasons and labels and run the held-out trials."""
    hansen = read_hansen(site)
    masks = loss_history_masks(hansen)
    layers = {}
    for s in WATCH_SEASONS:
        layer = read_gssic(site, s, f"COH{DETECTION_INTERVAL_DAYS:02d}", pol)
        if layer is None:
            return {"site": site.name, "status": f"no-{s}"}
        layers[s] = layer
    near = distance_bands(read_loss_before_2020(site))[0]
    rng = np.random.default_rng(seed)
    return {
        "site": site.name,
        **held_out_trials(layers, masks[STABLE], masks[CLEARING], rng=rng, near_old_loss=near),
    }


def main(argv: list[str] | None = None) -> int:
    """Score the year-end value and the season watch on held-out halves of every site."""
    import argparse
    import json
    from pathlib import Path

    from understory_core.public_coherence import SITES, SOURCES

    parser = argparse.ArgumentParser(prog="understory-held-out", description=main.__doc__)
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    args = parser.parse_args(argv)
    summary = json.loads((args.dir / "summary.json").read_text())
    rows = []
    for row in summary["sites"]:
        result = site_held_out(SITES[row["site"]])
        rows.append(result)
        print(
            f"{row['site']:22s} "
            + "  ".join(
                f"{d}: fa {result.get(d, {}).get('false_alarm_p10_p50_p90')}"
                f" recall {result.get(d, {}).get('recall_p10_p50_p90')}"
                for d in ("year-end", "season-watch")
            )
        )
    out = args.dir / "held-out.json"
    out.write_text(
        json.dumps(
            {
                "interval_days": DETECTION_INTERVAL_DAYS,
                "target_false_alarm_rate": HELD_OUT_FALSE_ALARM_RATE,
                "split": "east and west halves of each tile, each calibrating the other",
                "draws_per_direction": DRAWS,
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
