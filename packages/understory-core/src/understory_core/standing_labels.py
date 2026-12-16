"""Do the labels a user really has hold a strict false-alarm rate?

Section 4.41 found that about 15 labelled stable cells over the rate hold
the two-signal watch's false-alarm rate: 16,000 cells at 0.1 %. Its labels
were forest that Hansen records as standing through 2023, which nobody
watching 2020 can know. What a user has is forest still standing at the
end of the previous year, and that includes the year's clearings. A
clearing scores far above stable forest, so even a small share of them in
the sample lands exactly in the tail where a strict threshold is set.

This module draws labels from forest standing at the end of 2019 (at
least ``MIN_TREECOVER_FOREST`` % canopy in 2000 and at most
``PRIOR_LOSS_SHARE`` lost in 2001-2019), the watched forest of section
4.19, and sets the threshold three ways:

- ``clean labels``: stable through 2023, as in section 4.41;
- ``standing last year``: the realistic sample, at the target rate;
- ``standing last year, trimmed``: the same sample, with the threshold set
  at the target plus 2019's clearing share (section 4.40), so the top of
  the sample expected to be this year's clearing is set aside.

It reports the false-alarm rate each gives over stable forest and the
share of 2020 clearings found.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from understory_core.label_budget import EVAL_STABLE, sample_scores
from understory_core.local_calibration import calibrate, flagged_share
from understory_core.public_coherence import MIN_TREECOVER_FOREST, Site
from understory_core.two_signal_watch import BASELINE, GROWING

TARGETS = (0.01, 0.001)
SAMPLE_SIZES = (4_000, 16_000)
DRAWS = 50
POOL_CELLS = 300_000
PRIOR_LOSS_SHARE = 0.05
SEED = 13
DESIGNS = ("clean labels", "standing last year", "standing last year, trimmed")


def trial(
    signals: np.ndarray,
    groups: dict[str, np.ndarray],
    pools: dict[str, np.ndarray],
    size: int,
    target: float,
    forecast: float,
    rng: np.random.Generator,
) -> dict[str, tuple[float, float]]:
    """False alarms on stable forest and recall for each label design, from one draw each."""
    rates = {
        "clean labels": ("clean labels", target),
        "standing last year": ("standing last year", target),
        "standing last year, trimmed": ("standing last year", target + forecast),
    }
    drawn = {
        name: rng.choice(pool, size=size, replace=False)
        for name, pool in pools.items()
        if pool.size >= size
    }
    scored = {name: sample_scores(signals, sample) for name, sample in drawn.items()}
    out = {}
    for design, (pool, rate) in rates.items():
        if pool not in scored:
            continue
        scores = scored[pool]
        threshold, share = calibrate(scores[drawn[pool]], min(rate, 1.0))
        out[design] = (
            flagged_share(scores[groups["stable"]], threshold, share),
            flagged_share(scores[groups["cleared"]], threshold, share),
        )
    return out


def summarize_trials(
    results: list[dict[str, tuple[float, float]]], design: str
) -> dict[str, float]:
    """Median false alarms and mean recall of one design over the draws."""
    rows = [r[design] for r in results if design in r]
    if not rows:
        return {}
    fa = np.array([r[0] for r in rows])
    recall = np.array([r[1] for r in rows])
    return {
        "median false alarms": round(float(np.median(fa)), 5),
        "mean recall": round(float(recall.mean()), 4),
    }


def site_standing_labels(site: Site) -> dict[str, Any]:
    """The three label designs at each target and sample size at one site."""
    from understory_core.alert_anatomy import site_inputs
    from understory_core.edge_threshold import read_loss_before_2020
    from understory_core.forecast_budget import read_forecast_share

    inputs = site_inputs(site)
    if "status" in inputs:
        return inputs
    stable, cleared, valid = inputs["stable"], inputs["cleared"], inputs["valid"]
    prior = read_loss_before_2020(site)
    with np.errstate(invalid="ignore"):
        standing = (
            valid
            & (inputs["hansen"]["treecover2000"] >= MIN_TREECOVER_FOREST)
            & (np.nan_to_num(prior, nan=1.0) <= PRIOR_LOSS_SHARE)
        )
    forecast = read_forecast_share(site)
    rng = np.random.default_rng(SEED)

    def pick(mask: np.ndarray, n: int) -> np.ndarray:
        cells = np.flatnonzero(mask)
        return rng.choice(cells, size=n, replace=False) if cells.size > n else cells

    eval_stable = pick(stable, EVAL_STABLE)
    eval_cleared = np.flatnonzero(cleared)
    clean_pool = pick(stable, POOL_CELLS)
    standing_pool = pick(standing, POOL_CELLS)
    cells = np.concatenate([eval_stable, eval_cleared, clean_pool, standing_pool])
    offsets = np.cumsum([0, eval_stable.size, eval_cleared.size, clean_pool.size])
    groups = {
        "stable": np.arange(offsets[0], offsets[1]),
        "cleared": np.arange(offsets[1], offsets[2]),
    }
    pools = {
        "clean labels": np.arange(offsets[2], offsets[3]),
        "standing last year": np.arange(offsets[3], cells.size),
    }
    flat_coh = {s: inputs["coherence"][s].ravel()[cells] for s in GROWING}
    flat_vh = {s: inputs["vh"][s].ravel()[cells] for s in (BASELINE, *GROWING)}
    signals = np.stack(
        [flat_coh[s] for s in GROWING] + [flat_vh[BASELINE] - flat_vh[s] for s in GROWING]
    )
    flat_cleared = cleared.ravel()[standing_pool]
    rows = []
    for size in SAMPLE_SIZES:
        for target in TARGETS:
            results = [
                trial(signals, groups, pools, size, target, forecast, rng) for _ in range(DRAWS)
            ]
            row: dict[str, Any] = {"labelled cells": size, "false alarm rate": target}
            for design in DESIGNS:
                row[design] = summarize_trials(results, design)
            rows.append(row)
    return {
        "site": site.name,
        "share of labels cleared in 2020": round(float(flat_cleared.mean()), 4),
        "share of forest cleared in 2019": round(forecast, 4),
        "trials": rows,
    }


def main(argv: list[str] | None = None) -> int:
    """The two-signal watch with labels from forest standing last year, at 1 % and 0.1 %."""
    import argparse
    import json
    from pathlib import Path

    from understory_core.public_coherence import SITES, SOURCES

    parser = argparse.ArgumentParser(prog="understory-standing-labels", description=main.__doc__)
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    parser.add_argument(
        "--sites", nargs="*", help="run only these sites and keep the others from the last run"
    )
    args = parser.parse_args(argv)
    summary = json.loads((args.dir / "summary.json").read_text())
    out = args.dir / "standing-labels.json"
    kept = {}
    if args.sites and out.exists():
        kept = {s["site"]: s for s in json.loads(out.read_text())["sites"]}
    rows = []
    for row in summary["sites"]:
        if args.sites and row["site"] not in args.sites:
            if row["site"] in kept:
                rows.append(kept[row["site"]])
            continue
        result = site_standing_labels(SITES[row["site"]])
        rows.append(result)
        line = [
            (
                t["labelled cells"],
                t["false alarm rate"],
                *((t[d].get("median false alarms"), t[d].get("mean recall")) for d in DESIGNS),
            )
            for t in result.get("trials", [])
        ]
        print(
            f"{row['site']:20s} {result.get('share of labels cleared in 2020')} "
            f"{line or result.get('status')}",
            flush=True,
        )
    out.write_text(
        json.dumps(
            {
                "score": "two-signal watch (section 4.17), ranked against the labelled sample",
                "designs": {
                    "clean labels": "stable through 2023 (section 4.41)",
                    "standing last year": (
                        "forest standing at the end of 2019, which includes 2020's clearing"
                    ),
                    "standing last year, trimmed": (
                        "the same labels, threshold at the target plus 2019's clearing share"
                    ),
                },
                "draws": DRAWS,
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
