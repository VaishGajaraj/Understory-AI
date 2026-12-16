"""Can the overshoot from dropping cloud-hidden labels be corrected?

Section 4.45 found that a label checker who drops every checked cell it
could not see keeps a strict rate's recall, but overshoots the rate 1.3–2.6
times at 0.1 %. The hidden cells it drops are a random share of the top of
the sample, so most of them are stable forest with high scores, and losing
them lowers the threshold.

Because cloud hides cells at random, the cells seen in the checked top
stand for the hidden ones. If ``checked`` cells were checked, ``hidden``
could not be seen and ``seen`` were, each seen cell kept in the top stands
for ``checked / seen`` cells, and the hidden ones hold about the same share
of clearing as the seen ones. So the threshold is set on the kept sample at

    target * stable / (kept * checked / seen),

where ``stable`` is the estimated count of stable cells in the whole
sample: the kept cells plus the hidden ones times the share of seen cells
found stable. This is exact while the threshold lies inside the checked
top, which it does when ``checked`` is many times ``target * sample``.

This module repeats section 4.45's cloud cases, with the hidden cells
dropped, with and without that correction.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from understory_core.audit_sensitivity import MULTIPLE
from understory_core.label_audit import SAMPLE_SIZE
from understory_core.label_budget import EVAL_STABLE, sample_scores
from understory_core.local_calibration import calibrate, flagged_share
from understory_core.public_coherence import CLEARING, MIN_TREECOVER_FOREST, Site
from understory_core.standing_labels import POOL_CELLS, PRIOR_LOSS_SHARE
from understory_core.two_signal_watch import BASELINE, GROWING

VISIBLE_LOSS = 0.25
HIDDEN = {"a quarter": 0.25, "half": 0.5}
DRAWS = 30
SEED = 29
CLEAN = "clean labels"
UNCHECKED = "unchecked"


def design_names(share: str) -> tuple[str, str]:
    """The dropped and the corrected design for one share hidden by cloud."""
    return f"{share} hidden, dropped", f"{share} hidden, dropped and corrected"


def check_with_cloud(
    sample: np.ndarray,
    scores: np.ndarray,
    cleared: np.ndarray,
    hidden: np.ndarray,
    target: float,
    multiple: int,
) -> tuple[np.ndarray, float]:
    """The sample with cleared and hidden cells dropped from its top, and the corrected rate."""
    checked = max(1, round(multiple * target * sample.size))
    top = sample[np.argsort(-scores[sample], kind="stable")[:checked]]
    is_hidden = hidden[top]
    seen = top[~is_hidden]
    found = seen[cleared[seen]]
    drop = np.concatenate([top[is_hidden], found])
    kept = np.setdiff1d(sample, drop, assume_unique=True)
    if seen.size == 0:
        return kept, target
    stable_share = 1.0 - found.size / seen.size
    stable = kept.size + is_hidden.sum() * stable_share
    corrected = target * stable / (kept.size * checked / seen.size)
    return kept, float(min(corrected, 1.0))


def trial(
    signals: np.ndarray,
    groups: dict[str, np.ndarray],
    pools: dict[str, np.ndarray],
    cleared: np.ndarray,
    rng: np.random.Generator,
) -> dict[float, dict[str, tuple[float, float]]]:
    """For each target: false alarms and recall by design, from one draw."""
    clean = rng.choice(pools[CLEAN], size=SAMPLE_SIZE, replace=False)
    sample = rng.choice(pools[UNCHECKED], size=SAMPLE_SIZE, replace=False)
    clean_scores = sample_scores(signals, clean)
    scores = sample_scores(signals, sample)
    clouds = {share: rng.random(cleared.size) < miss for share, miss in HIDDEN.items()}

    def rate(s: np.ndarray, ref: np.ndarray, r: float) -> tuple[float, float]:
        threshold, share = calibrate(s[ref], r)
        return (
            flagged_share(s[groups["stable"]], threshold, share),
            flagged_share(s[groups["cleared"]], threshold, share),
        )

    out: dict[float, dict[str, tuple[float, float]]] = {}
    for target, multiple in MULTIPLE.items():
        row = {CLEAN: rate(clean_scores, clean, target), UNCHECKED: rate(scores, sample, target)}
        for share, hidden in clouds.items():
            kept, corrected = check_with_cloud(sample, scores, cleared, hidden, target, multiple)
            rescored = sample_scores(signals, kept)
            dropped_name, corrected_name = design_names(share)
            row[dropped_name] = rate(rescored, kept, target)
            row[corrected_name] = rate(rescored, kept, corrected)
        out[target] = row
    return out


def summarize(
    results: list[dict[float, dict[str, tuple[float, float]]]], target: float, name: str
) -> dict[str, float]:
    """Median false alarms and mean recall of one design over the draws."""
    rows = np.array([r[target][name] for r in results if name in r.get(target, {})], float)
    if rows.size == 0:
        return {}
    return {
        "median false alarms": round(float(np.median(rows[:, 0])), 5),
        "mean recall": round(float(rows[:, 1].mean()), 4),
    }


def site_cloud_correction(site: Site) -> dict[str, Any]:
    """Unchecked, clean, and dropped or corrected cloudy checks at each target at one site."""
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
    names = (CLEAN, UNCHECKED, *(n for share in HIDDEN for n in design_names(share)))
    return {
        "site": site.name,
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
    """Section 4.45's cloudy label check, with hidden cells dropped, corrected or not."""
    import argparse
    import json
    from pathlib import Path

    from understory_core.public_coherence import SITES, SOURCES

    parser = argparse.ArgumentParser(prog="understory-cloud-correction", description=main.__doc__)
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    parser.add_argument(
        "--sites", nargs="*", help="run only these sites and keep the others from the last run"
    )
    args = parser.parse_args(argv)
    summary = json.loads((args.dir / "summary.json").read_text())
    out = args.dir / "cloud-correction.json"
    kept = {}
    if args.sites and out.exists():
        kept = {s["site"]: s for s in json.loads(out.read_text())["sites"]}
    rows = []
    for row in summary["sites"]:
        if args.sites and row["site"] not in args.sites:
            if row["site"] in kept:
                rows.append(kept[row["site"]])
            continue
        result = site_cloud_correction(SITES[row["site"]])
        rows.append(result)
        line = [
            (
                t["false alarm rate"],
                *(
                    (v.get("median false alarms"), v.get("mean recall"))
                    for k, v in t.items()
                    if isinstance(v, dict)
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
                    "4 (1 %) or 64 (0.1 %) times the threshold's cells are checked; a random "
                    "share is hidden by cloud and dropped; seen cells at least "
                    f"{VISIBLE_LOSS:.0%} lost in 2020 are dropped"
                ),
                "correction": (
                    "threshold set on the kept sample at target * estimated stable cells / "
                    "(kept cells * checked / seen)"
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
