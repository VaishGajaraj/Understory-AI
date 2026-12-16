"""Can a threshold be carried to the next forest, or set there without labels?

Section 4.14 of the whitepaper found that a threshold set from 1,000 stable
cells in one half of a tile overshoots in the other half at six of twelve
sites, mostly when the other half has more forest next to earlier clearing.
Where a region's earlier clearing is known from public labels, a user can
draw the calibration sample so that its share of cells near old loss
matches the region being watched. This module tests whether that fixes it:

1. split each tile into east and west halves, as in section 4.14;
2. measure the share of the watched half's stable forest that lies within
   two cells of loss recorded before 2020;
3. draw 1,000 stable cells in the other half with that same share near old
   loss (the plain draw of section 4.14 is kept for comparison);
4. set both detectors from the sample and score the watched half.

Two more options use the watched half's own forest, as a forest map from
before the scored year shows it, with no labels for that year: shifting
the plain threshold by the difference in each season's trimmed mean
(``shifted``), and drawing the 1,000 calibration cells from the watched
forest itself (``self``), so the few per cent of it cleared that year
stay in the sample. Only loss before 2020 is used in any of them.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from understory_core.edge_threshold import (
    PRIOR_LOSS_SHARE,
    distance_bands,
    read_loss_before_2020,
)
from understory_core.held_out import (
    DRAWS,
    HELD_OUT_FALSE_ALARM_RATE,
    REFERENCE_CELLS,
    WATCH_SEASONS,
    run_detectors,
)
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


def matched_draw(
    pool_near: np.ndarray,
    pool_far: np.ndarray,
    near_share: float,
    size: int,
    rng: np.random.Generator,
) -> np.ndarray | None:
    """Draw ``size`` cells with ``near_share`` of them from ``pool_near``; None if too few."""
    n_near = round(near_share * size)
    n_far = size - n_near
    if n_near > pool_near.size or n_far > pool_far.size:
        return None
    return np.concatenate(
        [
            rng.choice(pool_near, size=n_near, replace=False),
            rng.choice(pool_far, size=n_far, replace=False),
        ]
    )


TRIM = 0.1


def centre_shifted(
    layers: dict[str, np.ndarray],
    reference: np.ndarray,
    watched_forest: np.ndarray,
    watched: np.ndarray,
) -> dict[str, np.ndarray]:
    """Move the watched cells so each season's forest centre matches the reference's.

    The centre is the mean of the middle 80 % of values. Coherence is stored
    in 0.01 steps, which makes a plain median too coarse, and trimming the
    top tenth keeps the few per cent of watched forest that is cleared from
    moving it, so the shift needs no labels for the year being scored.
    """
    from scipy.stats import trim_mean

    out = {}
    for s, values in layers.items():
        delta = float(trim_mean(values[watched_forest], TRIM) - trim_mean(values[reference], TRIM))
        out[s] = np.where(watched, values - delta, values)
    return out


def matched_trials(
    layers: dict[str, np.ndarray],
    stable: np.ndarray,
    cleared: np.ndarray,
    near_old_loss: np.ndarray,
    forest_before: np.ndarray | None = None,
    *,
    draws: int = DRAWS,
    reference_cells: int = REFERENCE_CELLS,
    rng: np.random.Generator,
) -> dict[str, Any]:
    """Plain and matched east-west trials; median false alarms and recall per direction.

    With ``forest_before`` (forest still standing at the end of 2019, from
    public labels), a third sample is drawn from the watched half itself,
    with no knowledge of which cells are cleared later.
    """
    _, w = stable.shape
    ok = np.ones(stable.shape, bool)
    for s in WATCH_SEASONS:
        ok &= np.isfinite(layers[s])
    east = np.zeros(stable.shape, bool)
    east[:, w // 2 :] = True
    flat = {s: layers[s][ok] for s in WATCH_SEASONS}
    stable_f, cleared_f, east_f, near_f = stable[ok], cleared[ok], east[ok], near_old_loss[ok]
    before_f = forest_before[ok] if forest_before is not None else None
    out: dict[str, Any] = {"reference_cells": reference_cells}
    for calib_east in (True, False):
        name = "east-sets-west" if calib_east else "west-sets-east"
        calib_half = east_f if calib_east else ~east_f
        pool = np.flatnonzero(stable_f & calib_half)
        test_stable = np.flatnonzero(stable_f & ~calib_half)
        test_cleared = np.flatnonzero(cleared_f & ~calib_half)
        if pool.size < reference_cells or test_cleared.size == 0:
            out[name] = {"status": "too-few-cells"}
            continue
        target_share = float(np.mean(near_f[test_stable]))
        pool_near, pool_far = pool[near_f[pool]], pool[~near_f[pool]]
        watched_forest = (
            np.flatnonzero(before_f & ~calib_half) if before_f is not None else np.array([], int)
        )
        scores: dict[str, list[float]] = {}
        matched_ok = True
        for _ in range(draws):
            samples = {"plain": rng.choice(pool, size=reference_cells, replace=False)}
            matched = matched_draw(pool_near, pool_far, target_share, reference_cells, rng)
            if matched is None:
                matched_ok = False
            else:
                samples["matched"] = matched
            if watched_forest.size >= reference_cells:
                samples["self"] = rng.choice(watched_forest, size=reference_cells, replace=False)
            for sample_name, reference in samples.items():
                scored = run_detectors(flat, reference, test_stable, test_cleared)
                for d, vals in scored.items():
                    for k, v in vals.items():
                        scores.setdefault(f"{sample_name} {d} {k}", []).append(v)
            if watched_forest.size:
                shifted = centre_shifted(flat, samples["plain"], watched_forest, ~calib_half)
                scored = run_detectors(shifted, samples["plain"], test_stable, test_cleared)
                for d, vals in scored.items():
                    for k, v in vals.items():
                        scores.setdefault(f"shifted {d} {k}", []).append(v)
        out[name] = {
            "watched_near_old_loss_share": round(target_share, 4),
            "calibration_near_old_loss_share": round(float(np.mean(near_f[pool])), 4),
            "matched": "ok" if matched_ok else "too-few-cells",
            "watched_forest_cleared_2020_share": (
                round(float(np.mean(cleared_f[watched_forest])), 4) if watched_forest.size else None
            ),
            **{k: round(float(np.median(v)), 4) for k, v in scores.items()},
        }
    return out


def site_matched(site: Site, *, pol: str = "vv", seed: int = 0) -> dict[str, Any]:
    """Read one site's seasons, labels and earlier loss, and run the trials."""
    hansen = read_hansen(site)
    masks = loss_history_masks(hansen)
    layers = {}
    for s in WATCH_SEASONS:
        layer = read_gssic(site, s, f"COH{DETECTION_INTERVAL_DAYS:02d}", pol)
        if layer is None:
            return {"site": site.name, "status": f"no-{s}"}
        layers[s] = layer
    prior = read_loss_before_2020(site)
    near = distance_bands(prior)[0]
    with np.errstate(invalid="ignore"):
        forest_before = (hansen["treecover2000"] >= MIN_TREECOVER_FOREST) & (
            np.nan_to_num(prior, nan=1.0) <= PRIOR_LOSS_SHARE
        )
    rng = np.random.default_rng(seed)
    return {
        "site": site.name,
        **matched_trials(layers, masks[STABLE], masks[CLEARING], near, forest_before, rng=rng),
    }


def main(argv: list[str] | None = None) -> int:
    """Compare plain, edge-matched, shifted and self-set thresholds on held-out halves."""
    import argparse
    import json
    from pathlib import Path

    from understory_core.public_coherence import SITES, SOURCES

    parser = argparse.ArgumentParser(
        prog="understory-matched-calibration", description=main.__doc__
    )
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    args = parser.parse_args(argv)
    summary = json.loads((args.dir / "summary.json").read_text())
    rows = []
    for row in summary["sites"]:
        result = site_matched(SITES[row["site"]])
        rows.append(result)
        for direction in ("east-sets-west", "west-sets-east"):
            r = result.get(direction, {})
            fa = "  ".join(
                f"{sample} {r.get(f'{sample} year-end false_alarm')}"
                for sample in ("plain", "matched", "shifted", "self")
            )
            print(f"{row['site']:20s} {direction}: year-end false alarms {fa}")
    out = args.dir / "matched-calibration.json"
    out.write_text(
        json.dumps(
            {
                "interval_days": DETECTION_INTERVAL_DAYS,
                "target_false_alarm_rate": HELD_OUT_FALSE_ALARM_RATE,
                "split": "east and west halves of each tile, each calibrating the other",
                "match": "share of stable forest within 2 cells of loss recorded 2001-2019",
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
