"""How good must the person checking the labels be?

Section 4.44 checked the top of a 16,000-cell label sample for this
year's clearing and dropped a cell when Hansen records at least a quarter
of it lost in 2020. That is a checker who sees every clearing of about
0.2 ha in a ~90 m cell. A real one sees less: small or partial
clearings are hard to spot on 10 m optical images.

This module repeats section 4.44's best check (the top 4 times the
threshold's cells at 1 %, the top 64 times at 0.1 %) with worse
checkers: ones who see only cells at least half, or three-quarters,
cleared, as Hansen's real loss fractions record them. Cloud is not
modelled: random cloud would be simulated data, and real cloud masks
are not among the data this repository reads yet.

It reports false alarms on stable forest and the share of 2020 clearings
found, beside unchecked and clean labels from the same draws.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from understory_core.label_audit import SAMPLE_SIZE, audit
from understory_core.label_budget import EVAL_STABLE, sample_scores
from understory_core.local_calibration import calibrate, flagged_share
from understory_core.public_coherence import CLEARING, MIN_TREECOVER_FOREST, Site
from understory_core.standing_labels import POOL_CELLS, PRIOR_LOSS_SHARE
from understory_core.two_signal_watch import BASELINE, GROWING

MULTIPLE = {0.01: 4, 0.001: 64}  # cells checked, as multiples of the threshold's cells
CHECKERS = {  # share of the cell lost in 2020 the checker can see
    "sees a quarter cleared": 0.25,
    "sees half cleared": 0.5,
    "sees three-quarters cleared": 0.75,
}
DRAWS = 30
SEED = 23
CLEAN = "clean labels"
UNCHECKED = "unchecked"


def checker_view(lost: np.ndarray, level: float) -> np.ndarray:
    """Which checked cells a checker drops: those at least ``level`` lost in 2020."""
    return lost >= level


def trial(
    signals: np.ndarray,
    groups: dict[str, np.ndarray],
    pools: dict[str, np.ndarray],
    lost: np.ndarray,
    rng: np.random.Generator,
) -> dict[float, dict[str, tuple[float, float]]]:
    """For each target: false alarms and recall by checker, from one draw."""
    clean = rng.choice(pools[CLEAN], size=SAMPLE_SIZE, replace=False)
    sample = rng.choice(pools[UNCHECKED], size=SAMPLE_SIZE, replace=False)
    clean_scores = sample_scores(signals, clean)
    scores = sample_scores(signals, sample)
    views = {name: checker_view(lost, level) for name, level in CHECKERS.items()}

    def rate(s: np.ndarray, ref: np.ndarray, target: float) -> tuple[float, float]:
        threshold, share = calibrate(s[ref], target)
        return (
            flagged_share(s[groups["stable"]], threshold, share),
            flagged_share(s[groups["cleared"]], threshold, share),
        )

    out: dict[float, dict[str, tuple[float, float]]] = {}
    for target, multiple in MULTIPLE.items():
        row = {CLEAN: rate(clean_scores, clean, target), UNCHECKED: rate(scores, sample, target)}
        for name, seen in views.items():
            kept, _, dropped = audit(sample, scores, seen, target, multiple)
            rescored = scores if dropped == 0 else sample_scores(signals, kept)
            row[name] = rate(rescored, kept, target)
        out[target] = row
    return out


def summarize(
    results: list[dict[float, dict[str, tuple[float, float]]]], target: float, name: str
) -> dict[str, float]:
    """Median false alarms and mean recall of one checker over the draws."""
    rows = np.array([r[target][name] for r in results if name in r.get(target, {})], float)
    if rows.size == 0:
        return {}
    return {
        "median false alarms": round(float(np.median(rows[:, 0])), 5),
        "mean recall": round(float(rows[:, 1].mean()), 4),
    }


def site_audit_sensitivity(site: Site) -> dict[str, Any]:
    """Unchecked, clean and each checker's labels at each target at one site."""
    from understory_core.alert_anatomy import site_inputs
    from understory_core.edge_threshold import read_loss_before_2020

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
        lost_2020 = np.nan_to_num(inputs["hansen"][CLEARING], nan=0.0)
    rng = np.random.default_rng(SEED)

    def pick(mask: np.ndarray, n: int) -> np.ndarray:
        cells = np.flatnonzero(mask)
        return rng.choice(cells, size=n, replace=False) if cells.size > n else cells

    parts = {
        "stable": pick(stable, EVAL_STABLE),
        "cleared": np.flatnonzero(cleared),
        CLEAN: pick(stable, POOL_CELLS),
        UNCHECKED: pick(standing, POOL_CELLS),
    }
    cells = np.concatenate(list(parts.values()))
    offsets = np.cumsum([0, *(p.size for p in parts.values())])
    index = {name: np.arange(offsets[i], offsets[i + 1]) for i, name in enumerate(parts)}
    groups = {k: index[k] for k in ("stable", "cleared")}
    pools = {k: index[k] for k in (CLEAN, UNCHECKED)}
    lost = lost_2020.ravel()[cells]
    flat_coh = {s: inputs["coherence"][s].ravel()[cells] for s in GROWING}
    flat_vh = {s: inputs["vh"][s].ravel()[cells] for s in (BASELINE, *GROWING)}
    signals = np.stack(
        [flat_coh[s] for s in GROWING] + [flat_vh[BASELINE] - flat_vh[s] for s in GROWING]
    )
    labels = lost[pools[UNCHECKED]]
    results = [trial(signals, groups, pools, lost, rng) for _ in range(DRAWS)]
    names = (CLEAN, UNCHECKED, *CHECKERS)
    return {
        "site": site.name,
        "share of labels with any 2020 loss": round(float((labels > 0).mean()), 4),
        "share of labels a quarter or more lost in 2020": round(float((labels >= 0.25).mean()), 4),
        "trials": [
            {
                "false alarm rate": t,
                "cells checked": int(round(MULTIPLE[t] * t * SAMPLE_SIZE)),
                **{n: summarize(results, t, n) for n in names},
            }
            for t in MULTIPLE
        ],
    }


def main(argv: list[str] | None = None) -> int:
    """Section 4.44's check of the top labels with checkers who see less."""
    import argparse
    import json
    from pathlib import Path

    from understory_core.public_coherence import SITES, SOURCES

    parser = argparse.ArgumentParser(prog="understory-audit-sensitivity", description=main.__doc__)
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    parser.add_argument(
        "--sites", nargs="*", help="run only these sites and keep the others from the last run"
    )
    args = parser.parse_args(argv)
    summary = json.loads((args.dir / "summary.json").read_text())
    out = args.dir / "audit-sensitivity.json"
    kept = {}
    if args.sites and out.exists():
        kept = {s["site"]: s for s in json.loads(out.read_text())["sites"]}
    rows = []
    for row in summary["sites"]:
        if args.sites and row["site"] not in args.sites:
            if row["site"] in kept:
                rows.append(kept[row["site"]])
            continue
        result = site_audit_sensitivity(SITES[row["site"]])
        rows.append(result)
        line = [
            (
                t["false alarm rate"],
                *(t[n].get("mean recall") for n in (CLEAN, UNCHECKED, *CHECKERS)),
            )
            for t in result.get("trials", [])
        ]
        print(f"{row['site']:20s} {line or result.get('status')}", flush=True)
    out.write_text(
        json.dumps(
            {
                "score": "two-signal watch (section 4.17), ranked against the labelled sample",
                "labels": (
                    "16,000 cells of forest standing at the end of 2019 (section 4.42); the top "
                    "4 (1 %) or 64 (0.1 %) times the threshold's cells are checked"
                ),
                "checkers": {
                    name: {"sees cells at least this share lost in 2020": level}
                    for name, level in CHECKERS.items()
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
