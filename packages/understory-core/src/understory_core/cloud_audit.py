"""What does real cloud cost the person checking the labels?

Section 4.44 checked the top of a 16,000-cell label sample for this
year's clearing and section 4.45 asked how sharp that checker must be.
Both let the checker see every cell. A person checking on optical images
sees a cell only when the sky was clear over it, and needs a look before
the clearing and one after to call it cleared.

This module repeats section 4.45's quarter-checker (drops a checked cell
at least a quarter lost in 2020, as Hansen records it) under real 2020
cloud from Sentinel-2's scene classification (``s2_cloud``). A cell
counts as visible when it had a clear look in January to June and
another in July to December. Two checkers act on hidden cells:

* **keeps hidden cells**: a checked cell it cannot see stays in the
  sample, cleared or not;
* **drops hidden cells**: a checked cell it cannot see is dropped too,
  so no unchecked cell is kept from the top.

It reports false alarms on stable forest and the share of 2020
clearings found, beside clean labels, unchecked labels and the
cloud-free quarter-checker from the same draws.

Prediction, committed before any mask was read: with two Sentinel-2
satellites imaging every five days in 2020, at least 9 of the 12 sites
will have a clear look in both halves of the year at 90 % or more of the
label cells, and the sites below that will be among the Congo basin,
Central Kalimantan, Riau and the Mosquitia. Keeping hidden cells will
cost under 3 points of recall at 0.1 % against the cloud-free checker
at 10 or more sites. Dropping hidden cells will raise false alarms above
the cloud-free checker's at the sites where more than a tenth of the
checked cells are hidden.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from understory_core.audit_sensitivity import CLEAN, DRAWS, MULTIPLE, SEED, UNCHECKED, summarize
from understory_core.label_audit import SAMPLE_SIZE, audit
from understory_core.label_budget import EVAL_STABLE, sample_scores
from understory_core.local_calibration import calibrate, flagged_share
from understory_core.public_coherence import CLEARING, MIN_TREECOVER_FOREST, Site
from understory_core.standing_labels import POOL_CELLS, PRIOR_LOSS_SHARE
from understory_core.two_signal_watch import BASELINE, GROWING

QUARTER = 0.25
NO_CLOUD = "no cloud"
KEEPS = "keeps hidden cells"
DROPS = "drops hidden cells"


def views(lost: np.ndarray, visible: np.ndarray) -> dict[str, np.ndarray]:
    """Which checked cells each checker drops."""
    cleared = lost >= QUARTER
    return {NO_CLOUD: cleared, KEEPS: cleared & visible, DROPS: cleared | ~visible}


def trial(
    signals: np.ndarray,
    groups: dict[str, np.ndarray],
    pools: dict[str, np.ndarray],
    dropped_by: dict[str, np.ndarray],
    rng: np.random.Generator,
) -> tuple[dict[float, dict[str, tuple[float, float]]], dict[float, float]]:
    """False alarms and recall by checker for one draw, and the share of checked cells hidden."""
    clean = rng.choice(pools[CLEAN], size=SAMPLE_SIZE, replace=False)
    sample = rng.choice(pools[UNCHECKED], size=SAMPLE_SIZE, replace=False)
    clean_scores = sample_scores(signals, clean)
    scores = sample_scores(signals, sample)
    hidden = dropped_by[DROPS] & ~dropped_by[KEEPS]  # cells the checker cannot see

    def rate(s: np.ndarray, ref: np.ndarray, target: float) -> tuple[float, float]:
        threshold, share = calibrate(s[ref], target)
        return (
            flagged_share(s[groups["stable"]], threshold, share),
            flagged_share(s[groups["cleared"]], threshold, share),
        )

    out: dict[float, dict[str, tuple[float, float]]] = {}
    hidden_share: dict[float, float] = {}
    for target, multiple in MULTIPLE.items():
        row = {CLEAN: rate(clean_scores, clean, target), UNCHECKED: rate(scores, sample, target)}
        for name, drop in dropped_by.items():
            kept, _, dropped = audit(sample, scores, drop, target, multiple)
            rescored = scores if dropped == 0 else sample_scores(signals, kept)
            row[name] = rate(rescored, kept, target)
        checked = max(1, round(multiple * target * sample.size))
        top = sample[np.argsort(-scores[sample], kind="stable")[:checked]]
        hidden_share[target] = float(hidden[top].mean())
        out[target] = row
    return out, hidden_share


def site_cloud_audit(site: Site) -> dict[str, Any]:
    """Cloud over the labels, and each checker's false alarms and recall, at one site."""
    from understory_core.alert_anatomy import site_inputs
    from understory_core.edge_threshold import read_loss_before_2020
    from understory_core.s2_cloud import clear_in_every, site_cloud, visible_both_halves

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
    cloud = site_cloud(site)
    visible = visible_both_halves(cloud["clear"])
    clear_looks = cloud["clear"].sum(axis=0, dtype=np.int32)
    seen_looks = cloud["seen"].sum(axis=0, dtype=np.int32)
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
    seen = visible.ravel()[cells]
    flat_coh = {s: inputs["coherence"][s].ravel()[cells] for s in GROWING}
    flat_vh = {s: inputs["vh"][s].ravel()[cells] for s in (BASELINE, *GROWING)}
    signals = np.stack(
        [flat_coh[s] for s in GROWING] + [flat_vh[BASELINE] - flat_vh[s] for s in GROWING]
    )
    labels = pools[UNCHECKED]
    label_cells = cells[labels]
    runs = [trial(signals, groups, pools, views(lost, seen), rng) for _ in range(DRAWS)]
    results = [r[0] for r in runs]
    names = (CLEAN, UNCHECKED, NO_CLOUD, KEEPS, DROPS)
    cleared_labels = lost[labels] >= QUARTER
    return {
        "site": site.name,
        "Sentinel-2 products read": cloud["products"],
        "median clear looks in 2020, label cells": int(np.median(clear_looks.ravel()[label_cells])),
        "median looks in 2020, label cells": int(np.median(seen_looks.ravel()[label_cells])),
        "share of label cells visible in both halves": round(float(seen[labels].mean()), 4),
        "share of label cells with a clear look every quarter": round(
            float(clear_in_every(cloud["clear"], 3).ravel()[label_cells].mean()), 4
        ),
        "share of label cells with a clear look every month": round(
            float(clear_in_every(cloud["clear"], 1).ravel()[label_cells].mean()), 4
        ),
        "share of labels a quarter or more lost in 2020": round(float(cleared_labels.mean()), 4),
        "share of those visible in both halves": round(
            float(seen[labels][cleared_labels].mean()), 4
        )
        if cleared_labels.any()
        else None,
        "trials": [
            {
                "false alarm rate": t,
                "cells checked": int(round(MULTIPLE[t] * t * SAMPLE_SIZE)),
                "mean share of checked cells hidden": round(
                    float(np.mean([r[1][t] for r in runs])), 4
                ),
                **{n: summarize(results, t, n) for n in names},
            }
            for t in MULTIPLE
        ],
    }


def main(argv: list[str] | None = None) -> int:
    """Section 4.45's quarter-checker under real 2020 Sentinel-2 cloud."""
    import argparse
    import json
    import logging
    from pathlib import Path

    from understory_core.public_coherence import SITES, SOURCES
    from understory_core.s2_cloud import SOURCE

    logging.basicConfig(level=logging.INFO, format="%(message)s")
    parser = argparse.ArgumentParser(prog="understory-cloud-audit", description=main.__doc__)
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    parser.add_argument(
        "--sites", nargs="*", help="run only these sites and keep the others from the last run"
    )
    args = parser.parse_args(argv)
    order = [s["site"] for s in json.loads((args.dir / "summary.json").read_text())["sites"]]
    out = args.dir / "cloud-audit.json"
    kept = {}
    if args.sites and out.exists():
        kept = {s["site"]: s for s in json.loads(out.read_text())["sites"]}
    rows = []
    for name in order:
        if args.sites and name not in args.sites:
            if name in kept:
                rows.append(kept[name])
            continue
        result = site_cloud_audit(SITES[name])
        rows.append(result)
        print(f"{name:20s} {json.dumps(result)}", flush=True)
    out.write_text(
        json.dumps(
            {
                "visible": "a clear Sentinel-2 look (SCL 4, 5 or 6) in January-June 2020 and "
                "another in July-December 2020",
                "checker": "drops a checked cell at least a quarter lost in 2020 (section 4.45)",
                "sites": rows,
                "sources": {**SOURCES, "cloud": SOURCE},
            },
            indent=2,
        )
        + "\n"
    )
    print(f"wrote {out}")
    return 0
