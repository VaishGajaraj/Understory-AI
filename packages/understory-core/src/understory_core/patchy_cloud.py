"""Does the cloud correction hold when cloud comes in patches?

Section 4.46's correction scales a strict rate by the share of checked
labels the checker could see. It assumes cloud hides cells at random,
so the seen cells in the checked top stand for the hidden ones. Real
cloud comes in patches, and clearing clusters too, so a patch can hide
a cluster of clearing, or a cluster of high-scoring stable forest, and
the seen cells then stand for the hidden ones less well.

This module hides half of each site in smooth random patches about 1 km
or 10 km across, laid over the whole site independently of the forest,
and repeats section 4.46's dropped and corrected checks at 0.1 % and 1 %.
It does not model cloud that follows terrain, season or land use.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from understory_core.audit_sensitivity import MULTIPLE
from understory_core.cloud_correction import CLEAN, UNCHECKED, VISIBLE_LOSS, check_with_cloud
from understory_core.label_audit import SAMPLE_SIZE
from understory_core.label_budget import EVAL_STABLE, sample_scores
from understory_core.local_calibration import calibrate, flagged_share
from understory_core.public_coherence import CLEARING, MIN_TREECOVER_FOREST, Site
from understory_core.standing_labels import POOL_CELLS, PRIOR_LOSS_SHARE
from understory_core.two_signal_watch import BASELINE, GROWING

HIDDEN_SHARE = 0.5
# Gaussian smoothing scale in 90 m cells: 0 is cell-by-cell, 5 gives patches
# about 1 km across, 50 gives patches about 10 km across.
PATCHES = {"at random": 0.0, "in 1 km patches": 5.0, "in 10 km patches": 50.0}
DRAWS = 30
SEED = 31


def design_names(pattern: str) -> tuple[str, str]:
    """The dropped and the corrected design for one cloud pattern."""
    return f"half hidden {pattern}, dropped", f"half hidden {pattern}, corrected"


def cloud_mask(shape: tuple[int, ...], sigma: float, rng: np.random.Generator) -> np.ndarray:
    """A random mask hiding half the raster, smoothed into patches of scale ``sigma`` cells."""
    from scipy.ndimage import gaussian_filter

    field = rng.standard_normal(shape)
    if sigma > 0:
        field = gaussian_filter(field, sigma, mode="wrap")
    return field > np.quantile(field, 1.0 - HIDDEN_SHARE)


def trial(
    signals: np.ndarray,
    groups: dict[str, np.ndarray],
    pools: dict[str, np.ndarray],
    cleared: np.ndarray,
    clouds: dict[str, np.ndarray],
    rng: np.random.Generator,
) -> dict[float, dict[str, tuple[float, float]]]:
    """For each target: false alarms and recall by design, from one draw.

    ``clouds`` maps each pattern to a boolean hidden flag for every cell in
    ``signals``.
    """
    clean = rng.choice(pools[CLEAN], size=SAMPLE_SIZE, replace=False)
    sample = rng.choice(pools[UNCHECKED], size=SAMPLE_SIZE, replace=False)
    clean_scores = sample_scores(signals, clean)
    scores = sample_scores(signals, sample)

    def rate(s: np.ndarray, ref: np.ndarray, r: float) -> tuple[float, float]:
        threshold, share = calibrate(s[ref], r)
        return (
            flagged_share(s[groups["stable"]], threshold, share),
            flagged_share(s[groups["cleared"]], threshold, share),
        )

    out: dict[float, dict[str, tuple[float, float]]] = {}
    for target, multiple in MULTIPLE.items():
        row = {CLEAN: rate(clean_scores, clean, target), UNCHECKED: rate(scores, sample, target)}
        for pattern, hidden in clouds.items():
            kept, corrected = check_with_cloud(sample, scores, cleared, hidden, target, multiple)
            rescored = sample_scores(signals, kept)
            dropped_name, corrected_name = design_names(pattern)
            row[dropped_name] = rate(rescored, kept, target)
            row[corrected_name] = rate(rescored, kept, corrected)
        out[target] = row
    return out


def summarize(
    results: list[dict[float, dict[str, tuple[float, float]]]], target: float, name: str
) -> dict[str, float]:
    """Median and spread of false alarms, and mean recall, of one design over the draws."""
    rows = np.array([r[target][name] for r in results if name in r.get(target, {})], float)
    if rows.size == 0:
        return {}
    low, high = np.quantile(rows[:, 0], [0.1, 0.9])
    return {
        "median false alarms": round(float(np.median(rows[:, 0])), 5),
        "false alarms, 10th percentile": round(float(low), 5),
        "false alarms, 90th percentile": round(float(high), 5),
        "mean recall": round(float(rows[:, 1].mean()), 4),
    }


def site_patchy_cloud(site: Site) -> dict[str, Any]:
    """Clean, unchecked, and dropped or corrected checks under each cloud pattern at one site."""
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
    shape = valid.shape
    results = []
    for _ in range(DRAWS):
        clouds = {
            pattern: cloud_mask(shape, sigma, rng).ravel()[cells]
            for pattern, sigma in PATCHES.items()
        }
        results.append(trial(signals, groups, pools, visible, clouds, rng))
    names = (CLEAN, UNCHECKED, *(n for pattern in PATCHES for n in design_names(pattern)))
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
    """Section 4.46's cloud correction, with cloud at random or in 1 km or 10 km patches."""
    import argparse
    import json
    from pathlib import Path

    from understory_core.public_coherence import SITES, SOURCES

    parser = argparse.ArgumentParser(prog="understory-patchy-cloud", description=main.__doc__)
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    parser.add_argument(
        "--sites", nargs="*", help="run only these sites and keep the others from the last run"
    )
    args = parser.parse_args(argv)
    summary = json.loads((args.dir / "summary.json").read_text())
    out = args.dir / "patchy-cloud.json"
    kept = {}
    if args.sites and out.exists():
        kept = {s["site"]: s for s in json.loads(out.read_text())["sites"]}
    rows = []
    for row in summary["sites"]:
        if args.sites and row["site"] not in args.sites:
            if row["site"] in kept:
                rows.append(kept[row["site"]])
            continue
        result = site_patchy_cloud(SITES[row["site"]])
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
                    "4 (1 %) or 64 (0.1 %) times the threshold's cells are checked; half the site "
                    "is hidden by cloud at random or in smooth patches (Gaussian scale 5 or 50 "
                    "cells), and hidden checked cells are dropped; seen cells at least "
                    f"{VISIBLE_LOSS:.0%} lost in 2020 are dropped"
                ),
                "correction": "section 4.46",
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
