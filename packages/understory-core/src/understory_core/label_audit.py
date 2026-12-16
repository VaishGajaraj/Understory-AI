"""Is checking only the top-scoring labels enough to hold a strict rate?

Sections 4.42 and 4.43 found that a strict threshold needs labels checked
for the year being watched: last year's forest map holds this year's
clearing, and labels drawn away from old clearing are too quiet. Checking
16,000 cells on this year's optical images is a lot of work. But a strict
threshold is set by the top of the labelled sample, about 16 cells at
0.1 %, and this year's clearings in the sample score far above stable
forest, so they should collect at the top.

This module draws 16,000 cells from forest standing at the end of 2019
(section 4.42), ranks them with the two-signal watch, and "checks" only
the top ``multiple`` times the cells the threshold sets aside: a checked
cell is dropped when Hansen records at least ``VISIBLE_LOSS`` of it as
lost in 2020, standing in for an analyst who sees the clearing on that
year's optical images. The threshold is then set on the rest. It reports
false alarms on stable forest, the share of 2020 clearings found, and how
many cells were checked and dropped, beside unchecked labels and labels
known after the fact (section 4.41).
"""

from __future__ import annotations

from typing import Any

import numpy as np

from understory_core.label_budget import EVAL_STABLE, sample_scores
from understory_core.local_calibration import calibrate, flagged_share
from understory_core.public_coherence import CLEARING, MIN_TREECOVER_FOREST, Site
from understory_core.standing_labels import POOL_CELLS, PRIOR_LOSS_SHARE
from understory_core.two_signal_watch import BASELINE, GROWING

TARGETS = (0.01, 0.001)
SAMPLE_SIZE = 16_000
MULTIPLES = (1, 4, 16, 64)  # cells checked, as multiples of the cells above the threshold
VISIBLE_LOSS = 0.25  # share of a ~90 m cell lost in 2020 that a checker would see
DRAWS = 30
SEED = 19
CLEAN = "clean labels"
UNCHECKED = "unchecked"


def checked_name(multiple: int) -> str:
    """The design that checks the top ``multiple`` times the cells above the threshold."""
    return f"top {multiple}x checked"


def audit(
    sample: np.ndarray,
    scores: np.ndarray,
    visible: np.ndarray,
    target: float,
    multiple: int,
) -> tuple[np.ndarray, int, int]:
    """The sample with visibly cleared cells dropped from its top; cells checked and dropped."""
    checked = max(1, round(multiple * target * sample.size))
    top = sample[np.argsort(-scores[sample], kind="stable")[:checked]]
    drop = top[visible[top]]
    kept = np.setdiff1d(sample, drop, assume_unique=True)
    return kept, checked, int(drop.size)


def trial(
    signals: np.ndarray,
    groups: dict[str, np.ndarray],
    pools: dict[str, np.ndarray],
    visible: np.ndarray,
    rng: np.random.Generator,
) -> dict[float, dict[str, tuple[float, float, int, int]]]:
    """For each target: false alarms, recall, cells checked and dropped, by design, one draw."""
    clean = rng.choice(pools[CLEAN], size=SAMPLE_SIZE, replace=False)
    sample = rng.choice(pools[UNCHECKED], size=SAMPLE_SIZE, replace=False)
    clean_scores = sample_scores(signals, clean)
    scores = sample_scores(signals, sample)

    def rate(s: np.ndarray, ref: np.ndarray, target: float) -> tuple[float, float]:
        threshold, share = calibrate(s[ref], target)
        return (
            flagged_share(s[groups["stable"]], threshold, share),
            flagged_share(s[groups["cleared"]], threshold, share),
        )

    out: dict[float, dict[str, tuple[float, float, int, int]]] = {}
    for target in TARGETS:
        row = {
            CLEAN: (*rate(clean_scores, clean, target), 0, 0),
            UNCHECKED: (*rate(scores, sample, target), 0, 0),
        }
        for multiple in MULTIPLES:
            kept, checked, dropped = audit(sample, scores, visible, target, multiple)
            rescored = scores if dropped == 0 else sample_scores(signals, kept)
            row[checked_name(multiple)] = (*rate(rescored, kept, target), checked, dropped)
        out[target] = row
    return out


def summarize(
    results: list[dict[float, dict[str, tuple[float, float, int, int]]]], target: float, name: str
) -> dict[str, float]:
    """Median false alarms, mean recall and mean cells checked and dropped over the draws."""
    rows = np.array([r[target][name] for r in results if name in r.get(target, {})], float)
    if rows.size == 0:
        return {}
    return {
        "median false alarms": round(float(np.median(rows[:, 0])), 5),
        "mean recall": round(float(rows[:, 1].mean()), 4),
        "cells checked": int(round(float(rows[:, 2].mean()))),
        "mean cells dropped": round(float(rows[:, 3].mean()), 1),
    }


def site_label_audit(site: Site) -> dict[str, Any]:
    """Unchecked, top-checked and clean labels at each target at one site."""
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
    visible = lost_2020.ravel()[cells] >= VISIBLE_LOSS
    flat_coh = {s: inputs["coherence"][s].ravel()[cells] for s in GROWING}
    flat_vh = {s: inputs["vh"][s].ravel()[cells] for s in (BASELINE, *GROWING)}
    signals = np.stack(
        [flat_coh[s] for s in GROWING] + [flat_vh[BASELINE] - flat_vh[s] for s in GROWING]
    )
    results = [trial(signals, groups, pools, visible, rng) for _ in range(DRAWS)]
    names = (CLEAN, UNCHECKED, *(checked_name(m) for m in MULTIPLES))
    return {
        "site": site.name,
        "share of labels visibly cleared in 2020": round(
            float(visible[pools[UNCHECKED]].mean()), 4
        ),
        "trials": [
            {"false alarm rate": t, **{n: summarize(results, t, n) for n in names}} for t in TARGETS
        ],
    }


def main(argv: list[str] | None = None) -> int:
    """The two-signal watch with only the top-scoring labels checked for the current year."""
    import argparse
    import json
    from pathlib import Path

    from understory_core.public_coherence import SITES, SOURCES

    parser = argparse.ArgumentParser(prog="understory-label-audit", description=main.__doc__)
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    parser.add_argument(
        "--sites", nargs="*", help="run only these sites and keep the others from the last run"
    )
    args = parser.parse_args(argv)
    summary = json.loads((args.dir / "summary.json").read_text())
    out = args.dir / "label-audit.json"
    kept = {}
    if args.sites and out.exists():
        kept = {s["site"]: s for s in json.loads(out.read_text())["sites"]}
    rows = []
    for row in summary["sites"]:
        if args.sites and row["site"] not in args.sites:
            if row["site"] in kept:
                rows.append(kept[row["site"]])
            continue
        result = site_label_audit(SITES[row["site"]])
        rows.append(result)
        line = [
            (
                t["false alarm rate"],
                *(
                    (n, t[n].get("median false alarms"), t[n].get("mean recall"))
                    for n in (CLEAN, UNCHECKED, checked_name(MULTIPLES[1]))
                ),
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
                    "N times the cells above the threshold are checked, and a checked cell is "
                    f"dropped when Hansen records at least {VISIBLE_LOSS:.0%} of it lost in 2020"
                ),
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
