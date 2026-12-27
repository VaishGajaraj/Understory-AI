"""Are labels taken far from last year's clearing clean enough for a strict rate?

Section 4.42 found that labels drawn from forest standing at the end of the
previous year hold enough of this year's clearing to wreck a 0.1 %
threshold. New clearing tends to sit next to old clearing (section 4.11),
so a user could draw labels only from forest some distance from any loss
recorded before the year being watched. That needs no knowledge of the
current year, only last year's loss map.

There is a catch. Section 4.11 also found that stable forest next to old
clearing scores higher than stable forest deep inside a block. Labels
taken far from clearing are then cleaner but quieter than the forest the
threshold is applied to, so the threshold may come out too low and flag
more than the target near edges. This module measures both effects.

It draws 16,000 cells, ``DRAWS`` times, from forest standing at the end of
2019 that lies at least ``MIN_DISTANCES`` cells from the nearest cell with
loss in 2001-2019, sets the two-signal watch's threshold on them at 1 % and
0.1 %, and reports false alarms on all stable forest and on stable forest
within two cells of old clearing, and the share of 2020 clearings found.
Labels known after the fact (section 4.41) are the reference.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from understory_core.label_budget import EVAL_STABLE, sample_scores
from understory_core.local_calibration import calibrate, flagged_share
from understory_core.public_coherence import MIN_TREECOVER_FOREST, Site
from understory_core.standing_labels import POOL_CELLS, PRIOR_LOSS_SHARE
from understory_core.two_signal_watch import BASELINE, GROWING

TARGETS = (0.01, 0.001)
SAMPLE_SIZE = 16_000
DRAWS = 30
MIN_DISTANCES = (0, 3, 10, 30)  # cells to the nearest loss in 2001-2019
NEAR_EDGE = 2  # cells; stable forest this close to old clearing is "near edges"
SEED = 17
CLEAN = "clean labels"


def pool_name(distance: int) -> str:
    """The name of the labels drawn at least ``distance`` cells from old clearing."""
    if distance == 0:
        return "standing last year"
    return f"standing last year, {distance}+ cells from old clearing"


def trial(
    signals: np.ndarray,
    groups: dict[str, np.ndarray],
    pools: dict[str, np.ndarray],
    size: int,
    target: float,
    rng: np.random.Generator,
) -> dict[str, tuple[float, float, float]]:
    """False alarms on stable forest and near edges, and recall, for each pool from one draw."""
    out = {}
    for name, pool in pools.items():
        if pool.size < size:
            continue
        sample = rng.choice(pool, size=size, replace=False)
        scores = sample_scores(signals, sample)
        threshold, share = calibrate(scores[sample], target)
        out[name] = (
            flagged_share(scores[groups["stable"]], threshold, share),
            flagged_share(scores[groups["near edges"]], threshold, share),
            flagged_share(scores[groups["cleared"]], threshold, share),
        )
    return out


def summarize(results: list[dict[str, tuple[float, float, float]]], name: str) -> dict[str, float]:
    """Median false alarms, overall and near edges, and mean recall of one pool over the draws."""
    rows = np.array([r[name] for r in results if name in r])
    if rows.size == 0:
        return {}
    return {
        "median false alarms": round(float(np.median(rows[:, 0])), 5),
        "median false alarms near edges": round(float(np.median(rows[:, 1])), 5),
        "mean recall": round(float(rows[:, 2].mean()), 4),
    }


def distance_to_old_clearing(prior: np.ndarray) -> np.ndarray:
    """Distance, in cells, to the nearest cell more than 5 % lost in 2001-2019.

    A 2020 clearing that itself lost 5-10 % before 2020 still counts as a
    clearing, and sits at distance 0.
    """
    from scipy import ndimage

    lossy = np.nan_to_num(prior, nan=0.0) > PRIOR_LOSS_SHARE
    if not lossy.any():
        return np.full(prior.shape, np.inf)
    return np.asarray(ndimage.distance_transform_edt(~lossy), dtype=np.float64)


def site_distant_labels(site: Site) -> dict[str, Any]:
    """Labels at each distance from old clearing, at each target, at one site."""
    from understory_core.alert_anatomy import site_inputs
    from understory_core.edge_threshold import read_loss_before_2020

    inputs = site_inputs(site)
    if "status" in inputs:
        return inputs
    stable, cleared, valid = inputs["stable"], inputs["cleared"], inputs["valid"]
    prior = read_loss_before_2020(site)
    distance = distance_to_old_clearing(prior)
    with np.errstate(invalid="ignore"):
        standing = (
            valid
            & (inputs["hansen"]["treecover2000"] >= MIN_TREECOVER_FOREST)
            & (np.nan_to_num(prior, nan=1.0) <= PRIOR_LOSS_SHARE)
        )
    rng = np.random.default_rng(SEED)

    def pick(mask: np.ndarray, n: int) -> np.ndarray:
        cells = np.flatnonzero(mask)
        return rng.choice(cells, size=n, replace=False) if cells.size > n else cells

    parts: dict[str, np.ndarray] = {
        "stable": pick(stable, EVAL_STABLE),
        "near edges": pick(stable & (distance <= NEAR_EDGE), EVAL_STABLE),
        "cleared": np.flatnonzero(cleared),
        CLEAN: pick(stable, POOL_CELLS),
    }
    pool_rows = []
    for d in MIN_DISTANCES:
        name = pool_name(d)
        parts[name] = pick(standing & (distance >= d), POOL_CELLS)
        flat_cleared = cleared.ravel()[parts[name]]
        pool_rows.append(
            {
                "labels": name,
                "minimum distance in cells": d,
                "cells available": int((standing & (distance >= d)).sum()),
                "share cleared in 2020": (
                    round(float(flat_cleared.mean()), 4) if flat_cleared.size else None
                ),
            }
        )
    cells = np.concatenate(list(parts.values()))
    offsets = np.cumsum([0, *(p.size for p in parts.values())])
    index = {name: np.arange(offsets[i], offsets[i + 1]) for i, name in enumerate(parts.keys())}
    groups = {k: index[k] for k in ("stable", "near edges", "cleared")}
    pools = {k: v for k, v in index.items() if k not in groups}
    flat_coh = {s: inputs["coherence"][s].ravel()[cells] for s in GROWING}
    flat_vh = {s: inputs["vh"][s].ravel()[cells] for s in (BASELINE, *GROWING)}
    signals = np.stack(
        [flat_coh[s] for s in GROWING] + [flat_vh[BASELINE] - flat_vh[s] for s in GROWING]
    )
    with np.errstate(invalid="ignore"):
        cleared_distance = distance[cleared]
    trials = []
    for target in TARGETS:
        results = [trial(signals, groups, pools, SAMPLE_SIZE, target, rng) for _ in range(DRAWS)]
        row: dict[str, Any] = {"false alarm rate": target}
        for name in pools:
            row[name] = summarize(results, name)
        trials.append(row)
    return {
        "site": site.name,
        "share of 2020 clearing within 2 cells of old clearing": (
            round(float((cleared_distance <= NEAR_EDGE).mean()), 4)
            if cleared_distance.size
            else None
        ),
        "pools": pool_rows,
        "trials": trials,
    }


def main(argv: list[str] | None = None) -> int:
    """The two-signal watch with labels taken far from last year's clearing."""
    import argparse
    import json
    from pathlib import Path

    from understory_core.public_coherence import SITES, SOURCES

    parser = argparse.ArgumentParser(prog="understory-distant-labels", description=main.__doc__)
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    parser.add_argument(
        "--sites", nargs="*", help="run only these sites and keep the others from the last run"
    )
    args = parser.parse_args(argv)
    summary = json.loads((args.dir / "summary.json").read_text())
    out = args.dir / "distant-labels.json"
    kept = {}
    if args.sites and out.exists():
        kept = {s["site"]: s for s in json.loads(out.read_text())["sites"]}
    rows = []
    for row in summary["sites"]:
        if args.sites and row["site"] not in args.sites:
            if row["site"] in kept:
                rows.append(kept[row["site"]])
            continue
        result = site_distant_labels(SITES[row["site"]])
        rows.append(result)
        line = [
            (p["minimum distance in cells"], p["cells available"], p["share cleared in 2020"])
            for p in result.get("pools", [])
        ]
        print(f"{row['site']:20s} {line or result.get('status')}", flush=True)
    out.write_text(
        json.dumps(
            {
                "score": "two-signal watch (section 4.17), ranked against the labelled sample",
                "labels": (
                    "forest standing at the end of 2019, at least the given distance from "
                    "the nearest cell more than 5 % lost in 2001-2019 (Hansen); clean labels are "
                    "stable "
                    "through 2023 (section 4.41)"
                ),
                "labelled cells": SAMPLE_SIZE,
                "draws": DRAWS,
                "near edges": f"stable forest within {NEAR_EDGE} cells of loss in 2001-2019",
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
