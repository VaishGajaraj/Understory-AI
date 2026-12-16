"""How much labelled stable forest does a stricter false-alarm rate need?

Sections 4.39 and 4.40 found that a watch with no labels cannot promise a
strict false-alarm rate, and section 4.11 found that about 1,000 stable
cells scattered across a region hold a 1 % rate. A rate ten times
stricter rests on a quantile ten times further into the tail, so the
sample that sets it should need to be about ten times larger. This module
measures that on real data for the two-signal watch of section 4.17.

At each site it draws stable cells at random across the tile, as a
labelling effort spread over the region would give, and uses only those
cells for everything that needs labels: each signal's season is ranked
against the sample, the watch takes each cell's highest rank, and the
threshold is the sample's own quantile for the target rate ("same
cells"). Because the sample's cells are ranked against themselves, they
score lower than unlabelled cells do, so the module also tries ranking
on one half of the sample and setting the threshold on the other
("split"). It then
measures the false-alarm rate that threshold gives over the site's
stable forest and the share of 2020 clearings it finds. Each sample size
is drawn ``DRAWS`` times.

To keep a draw quick, stable forest is measured on a fixed random set of
``EVAL_STABLE`` cells; at 0.03 % that still leaves about 60 false alarms
to count.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from understory_core.local_calibration import calibrate, flagged_share
from understory_core.operating_points import RATES
from understory_core.public_coherence import Site
from understory_core.two_signal_watch import BASELINE, GROWING

SAMPLE_SIZES = (250, 1_000, 4_000, 16_000)
DRAWS = 100
EVAL_STABLE = 200_000
TOLERANCE = (0.5, 2.0)  # realised false alarms within a factor of two of the target
SEED = 11
DESIGNS = ("same cells", "split")


def raw_signals(
    coherence: dict[str, np.ndarray], vh: dict[str, np.ndarray], cells: np.ndarray
) -> np.ndarray:
    """The six season signals (coherence and VH drop, three seasons) at ``cells``, one row each."""
    rows = [coherence[s][cells] for s in GROWING]
    rows += [(vh[BASELINE] - vh[s])[cells] for s in GROWING]
    return np.stack(rows)


def sample_scores(signals: np.ndarray, sample: np.ndarray) -> np.ndarray:
    """Each cell's highest rank among the sample's values of each signal, ties at their middle."""
    out = np.zeros(signals.shape[1])
    n = sample.size
    for row in signals:
        ref = np.sort(row[sample])
        lo = np.searchsorted(ref, row, side="left")
        hi = np.searchsorted(ref, row, side="right")
        np.maximum(out, (lo + hi) / (2.0 * n), out=out)
    return out


def draw(
    signals: np.ndarray,
    is_stable: np.ndarray,
    stable_pool: np.ndarray,
    size: int,
    rates: tuple[float, ...],
    rng: np.random.Generator,
) -> dict[str, dict[float, tuple[float, float]]]:
    """Realised false alarms and recall at each rate from one labelled sample of ``size`` cells.

    ``same cells`` ranks the signals and sets the threshold on the whole
    sample; ``split`` ranks on one half and sets the threshold on the other,
    so the threshold is set on cells scored the way unlabelled cells are.
    """
    sample = rng.choice(stable_pool, size=size, replace=False)
    half = size // 2
    designs = {
        "same cells": (sample, sample),
        "split": (sample[:half], sample[half:]),
    }
    stable_idx, cleared_idx = np.flatnonzero(is_stable), np.flatnonzero(~is_stable)
    out: dict[str, dict[float, tuple[float, float]]] = {}
    for name, (rank_on, set_on) in designs.items():
        scores = sample_scores(signals, rank_on)
        ref = scores[set_on]
        out[name] = {}
        for rate in rates:
            threshold, share = calibrate(ref, rate)
            out[name][rate] = (
                flagged_share(scores[stable_idx], threshold, share),
                flagged_share(scores[cleared_idx], threshold, share),
            )
    return out


def summarize(
    results: list[dict[float, tuple[float, float]]], rate: float
) -> dict[str, float | int]:
    """Spread of realised false alarms and mean recall over the draws at one rate."""
    fa = np.array([r[rate][0] for r in results])
    recall = np.array([r[rate][1] for r in results])
    lo, hi = TOLERANCE
    return {
        "draws within a factor of two": round(
            float(((fa >= lo * rate) & (fa <= hi * rate)).mean()), 3
        ),
        "median false alarms": round(float(np.median(fa)), 5),
        "90th percentile false alarms": round(float(np.quantile(fa, 0.9)), 5),
        "mean recall": round(float(recall.mean()), 4),
    }


def label_trials(
    signals: np.ndarray,
    is_stable: np.ndarray,
    *,
    sizes: tuple[int, ...] = SAMPLE_SIZES,
    rates: tuple[float, ...] = RATES,
    draws: int = DRAWS,
    seed: int = SEED,
) -> list[dict[str, Any]]:
    """Every sample size and rate for one set of evaluation cells."""
    rng = np.random.default_rng(seed)
    stable_pool = np.flatnonzero(is_stable)
    rows = []
    for size in sizes:
        if size > stable_pool.size:
            continue
        results = [draw(signals, is_stable, stable_pool, size, rates, rng) for _ in range(draws)]
        for rate in rates:
            row: dict[str, Any] = {"labelled cells": size, "false alarm rate": rate}
            for name in DESIGNS:
                row[name] = summarize([r[name] for r in results], rate)
            rows.append(row)
    return rows


def site_label_budget(site: Site) -> dict[str, Any]:
    """Labelled-sample trials for the two-signal watch at one site."""
    from understory_core.alert_anatomy import site_inputs

    inputs = site_inputs(site)
    if "status" in inputs:
        return inputs
    stable, cleared = inputs["stable"], inputs["cleared"]
    rng = np.random.default_rng(SEED)
    stable_cells = np.flatnonzero(stable)
    if stable_cells.size > EVAL_STABLE:
        stable_cells = rng.choice(stable_cells, size=EVAL_STABLE, replace=False)
    cells = np.concatenate([stable_cells, np.flatnonzero(cleared)])
    is_stable = np.zeros(cells.size, bool)
    is_stable[: stable_cells.size] = True
    flat = {k: {s: v.ravel() for s, v in inputs[k].items()} for k in ("coherence", "vh")}
    signals = raw_signals(flat["coherence"], flat["vh"], cells)
    return {
        "site": site.name,
        "stable cells": int(stable.sum()),
        "stable cells measured": int(stable_cells.size),
        "2020 clearings": int(cleared.sum()),
        "trials": label_trials(signals, is_stable),
    }


def main(argv: list[str] | None = None) -> int:
    """How many labelled stable cells hold the two-signal watch at stricter false-alarm rates."""
    import argparse
    import json
    from pathlib import Path

    from understory_core.public_coherence import SITES, SOURCES

    parser = argparse.ArgumentParser(prog="understory-label-budget", description=main.__doc__)
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    parser.add_argument(
        "--sites", nargs="*", help="run only these sites and keep the others from the last run"
    )
    args = parser.parse_args(argv)
    summary = json.loads((args.dir / "summary.json").read_text())
    out = args.dir / "label-budget.json"
    kept = {}
    if args.sites and out.exists():
        kept = {s["site"]: s for s in json.loads(out.read_text())["sites"]}
    rows = []
    for row in summary["sites"]:
        if args.sites and row["site"] not in args.sites:
            if row["site"] in kept:
                rows.append(kept[row["site"]])
            continue
        result = site_label_budget(SITES[row["site"]])
        rows.append(result)
        line = [
            (
                t["labelled cells"],
                t["false alarm rate"],
                t["same cells"]["median false alarms"],
                t["split"]["median false alarms"],
                t["split"]["draws within a factor of two"],
            )
            for t in result.get("trials", [])
            if t["false alarm rate"] in (0.01, 0.001)
        ]
        print(f"{row['site']:20s} {line or result.get('status')}", flush=True)
    out.write_text(
        json.dumps(
            {
                "score": "two-signal watch (section 4.17), ranked against the labelled sample",
                "sample sizes": list(SAMPLE_SIZES),
                "false alarm rates": list(RATES),
                "draws": DRAWS,
                "tolerance": "realised false alarms between half and twice the target",
                "designs": {
                    "same cells": "rank the signals and set the threshold on the whole sample",
                    "split": "rank on one half of the sample, set the threshold on the other",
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
