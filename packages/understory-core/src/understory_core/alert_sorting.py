"""Can one year of radar tell a new clearing from old open land among the alerts?

Section 4.22 found that most of a whole site's alerts land on land cleared
before 2020 or never forest, and that a forest mask fixes this at the cost
of dropping land cleared again from fallow. This module asks whether the
radar itself can sort the alerts: among the cells the two-signal watch
flags, does the year's pattern of coherence and backscatter tell cells
with 2020 loss from old clearings and farmland?

Each layer (coherence, VH and VV in each of the four seasons) is turned
into a robust score against the site's own stable forest: its distance
from the stable-forest median in units of the stable-forest interquartile
range. A straight-line fit of "has 2020 loss" on the twelve scores is
tested two ways:

* fit on the alerts in the western half of a tile and tested on the
  eastern half, which needs a local loss map to train on;
* fit on the other eleven sites and tested on the whole of this one,
  which needs no loss map for the site being watched.

The fitted score keeps the alerts above a cut set to keep 90 % of the
training alerts on 2020 loss; the module reports the AUC, the share of the
kept alerts that are 2020 loss and the share of alerts on 2020 loss kept.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from understory_core.alert_anatomy import categorize, read_loss_shares, site_inputs
from understory_core.harvest_age import auc
from understory_core.miss_anatomy import FALSE_ALARM_RATE, MIN_GROUP_CELLS, WATCH, opened_early
from understory_core.public_coherence import DETECTION_INTERVAL_DAYS, Site, read_worldcover
from understory_core.thresholds import calibrate, flag
from understory_core.two_signal_watch import BASELINE, GROWING

SEASONS = (BASELINE, *GROWING)
LAYERS = ("coherence", "vh", "vv")
KEEP_TRUE = 0.9  # the cut keeps this share of the training alerts on 2020 loss
OLD_OPEN = (
    "cleared 2001-2019",
    "not forest in 2000: tree cover",
    "not forest in 2000: shrub, grass or crop",
    "not forest in 2000: other",
)
SAMPLE_PER_SITE = 60_000
SEED = 2020


def robust_scores(layer: np.ndarray, stable: np.ndarray) -> np.ndarray:
    """Distance from the stable-forest median in stable-forest interquartile ranges."""
    ref = layer[stable & np.isfinite(layer)]
    q1, median, q3 = np.quantile(ref, [0.25, 0.5, 0.75])
    spread = float(q3 - q1) or 1.0
    return (layer - median) / spread


def features(inputs: dict[str, Any]) -> np.ndarray:
    """Twelve robust scores per cell, columns ordered layer by season, shape (rows, cols, 12)."""
    stable = inputs["stable"]
    columns = [
        robust_scores(inputs[layer][season], stable) for layer in LAYERS for season in SEASONS
    ]
    return np.stack(columns, axis=-1).astype(np.float32)


def fit(x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Least-squares straight-line fit of y on the columns of x; returns the coefficients."""
    design = np.column_stack([np.ones(len(x)), x])
    coef, *_ = np.linalg.lstsq(design, y.astype(np.float64), rcond=None)
    return coef


def predict(coef: np.ndarray, x: np.ndarray) -> np.ndarray:
    return np.column_stack([np.ones(len(x)), x]) @ coef


def sorted_alerts(
    train_score: np.ndarray,
    train_new: np.ndarray,
    test_score: np.ndarray,
    test_new: np.ndarray,
    test_old: np.ndarray,
    test_winter: np.ndarray | None = None,
) -> dict[str, Any] | None:
    """Score the cut that keeps KEEP_TRUE of the training alerts on 2020 loss.

    ``test_new`` and ``test_old`` mark the test alerts on 2020 loss and on
    old open land; the rest (stable forest, later cuts, mixed loss) count
    in the shares but not in the AUC. With ``test_winter``, the alerts on
    cells already open in December-February, the fitted score is also
    compared with section 4.22's rule of dropping those cells, at the cut
    that keeps the same share of alerts on 2020 loss as the rule does.
    """
    if test_new.sum() < MIN_GROUP_CELLS or test_old.sum() < MIN_GROUP_CELLS:
        return None
    cut = float(np.quantile(train_score[train_new], 1 - KEEP_TRUE))
    kept = test_score >= cut
    n_kept = int(kept.sum())
    out: dict[str, Any] = {}
    if test_winter is not None:
        rule = ~test_winter
        found = float(rule[test_new].mean())
        same = test_score >= float(np.quantile(test_score[test_new], 1 - found))
        out["at the winter rule's share of alerts on 2020 loss kept"] = {
            "alerts on 2020 loss kept": round(found, 4),
            "share of alerts on 2020 loss, winter rule": round(
                float(test_new[rule].sum() / max(int(rule.sum()), 1)), 4
            ),
            "share of alerts on 2020 loss, fitted score": round(
                float(test_new[same].sum() / max(int(same.sum()), 1)), 4
            ),
        }
    return {
        "AUC, 2020 loss vs old open land": round(
            auc(test_score[test_new], test_score[test_old]), 4
        ),
        "share of alerts kept": round(float(kept.mean()), 4),
        "share of alerts on 2020 loss, before": round(float(test_new.mean()), 4),
        "share of alerts on 2020 loss, kept": round(float(test_new[kept].sum() / n_kept), 4)
        if n_kept
        else None,
        "alerts on 2020 loss kept": round(float(kept[test_new].mean()), 4),
        **out,
    }


def site_samples(site: Site) -> dict[str, Any]:
    """Every alert at a site: its twelve scores, whether it is 2020 loss or old open land."""
    inputs = site_inputs(site)
    if "status" in inputs:
        return inputs
    score, stable, valid = inputs["score"], inputs["stable"], inputs["valid"]
    parts = categorize(
        inputs["hansen"], inputs["masks"], read_loss_shares(site), read_worldcover(site)
    )
    threshold, share = calibrate(score[stable], FALSE_ALARM_RATE)
    alerts = valid & flag(score, threshold, share)
    new = parts["2020 clearing"] | parts["other 2020 loss"]
    old = np.zeros_like(new)
    for name in OLD_OPEN:
        old |= parts[name]
    winter = opened_early(inputs["coherence"][BASELINE], inputs["vh"][BASELINE], stable)
    west = np.zeros(alerts.shape, bool)
    west[:, : alerts.shape[1] // 2] = True
    x = features(inputs)[alerts]
    finite = np.isfinite(x).all(axis=1)
    return {
        "site": site.name,
        "x": x[finite],
        "new": new[alerts][finite],
        "old": old[alerts][finite],
        "west": west[alerts][finite],
        "winter": winter[alerts][finite],
    }


def within_tile(sample: dict[str, Any]) -> dict[str, Any] | None:
    """Fit on the western half's alerts, test on the eastern half's."""
    x, new, old, west = sample["x"], sample["new"], sample["old"], sample["west"]
    train = west & (new | old)
    if new[train].sum() < MIN_GROUP_CELLS or old[train].sum() < MIN_GROUP_CELLS:
        return None
    coef = fit(x[train], new[train])
    east = ~west
    return sorted_alerts(
        predict(coef, x[train]),
        new[train],
        predict(coef, x[east]),
        new[east],
        old[east],
        sample["winter"][east],
    )


def _subsample(n: int, size: int, rng: np.random.Generator) -> np.ndarray:
    return rng.choice(n, size=size, replace=False) if n > size else np.arange(n)


def across_sites(samples: list[dict[str, Any]]) -> dict[str, dict[str, Any] | None]:
    """For each site, fit on the other sites' alerts and test on all of this one's."""
    rng = np.random.default_rng(SEED)
    pools = []
    for s in samples:
        labelled = np.flatnonzero(s["new"] | s["old"])
        pick = labelled[_subsample(labelled.size, SAMPLE_PER_SITE, rng)]
        pools.append((s["x"][pick], s["new"][pick]))
    out: dict[str, dict[str, Any] | None] = {}
    for i, s in enumerate(samples):
        x_train = np.concatenate([p[0] for j, p in enumerate(pools) if j != i])
        y_train = np.concatenate([p[1] for j, p in enumerate(pools) if j != i])
        coef = fit(x_train, y_train)
        out[s["site"]] = sorted_alerts(
            predict(coef, x_train),
            y_train,
            predict(coef, s["x"]),
            s["new"],
            s["old"],
            s["winter"],
        )
    return out


def main(argv: list[str] | None = None) -> int:
    """Sort each site's alerts into 2020 loss and old open land with one year of radar."""
    import argparse
    import json
    from pathlib import Path

    from understory_core.public_coherence import SITES, SOURCES

    parser = argparse.ArgumentParser(prog="understory-alert-sorting", description=main.__doc__)
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    args = parser.parse_args(argv)
    summary = json.loads((args.dir / "summary.json").read_text())
    samples, rows = [], []
    for row in summary["sites"]:
        sample = site_samples(SITES[row["site"]])
        if "status" in sample:
            rows.append(sample)
            continue
        samples.append(sample)
        result = {
            "site": sample["site"],
            "alerts": int(sample["x"].shape[0]),
            "within the tile": within_tile(sample),
        }
        rows.append(result)
        print(f"{row['site']:20s} within {result['within the tile']}", flush=True)
    across = across_sites(samples)
    for result in rows:
        if result["site"] in across:
            result["from the other sites"] = across[result["site"]]
            print(f"{result['site']:20s} across {across[result['site']]}", flush=True)
    out = args.dir / "alert-sorting.json"
    out.write_text(
        json.dumps(
            {
                "interval_days": DETECTION_INTERVAL_DAYS,
                "watch": WATCH,
                "false_alarm_rate": FALSE_ALARM_RATE,
                "features": [f"{layer} {season}" for layer in LAYERS for season in SEASONS],
                "scaling": "distance from the stable-forest median in interquartile ranges",
                "old open land": list(OLD_OPEN),
                "cut": f"keeps {KEEP_TRUE:.0%} of the training alerts on 2020 loss",
                "sites": rows,
                "sources": SOURCES,
            },
            indent=2,
        )
        + "\n"
    )
    print(f"wrote {out}")
    return 0
