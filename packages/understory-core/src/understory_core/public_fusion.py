"""Does coherence add anything to backscatter? Real C-band data, public products.

Operational radar disturbance alerts (for example OPERA DIST-ALERT-S1 and
RADD) read backscatter, chiefly the drop in cross-polarised (VH) return when
canopy is removed. NISAR delivers both backscatter and coherence. This module
asks, on the same cells and labels as ``public_coherence``, whether 12-day
coherence separates 2020 clearings from stable forest better than seasonal
backscatter does, and whether combining them helps.

Three feature sets, each fitted the same way (logistic regression, balanced
classes, light L2, standardised features):

- ``coherence``: 12-day coherence in the test season and in the winter baseline;
- ``backscatter``: VH and VV gamma0 (dB) in the test season and in winter;
- ``both``: all six.

Cells are correlated over a few hundred metres (coherence is estimated over
windows of up to 7 x 7 cells), so a random split would leak. The model is
fitted on one half of the 1-degree tile and scored on the other, in both
directions (west to east and east to west). Two unfitted single scores,
coherence level and the VH drop since winter, are scored on the same test
halves for reference.
"""

from __future__ import annotations

from typing import Any

import numpy as np
from scipy.optimize import minimize
from scipy.special import expit

from understory_core.public_coherence import (
    BASELINE_SEASON,
    CLEARING,
    DETECTION_INTERVAL_DAYS,
    MIN_DETECTION_CELLS,
    STABLE,
    Site,
    loss_history_masks,
    read_gssic,
    read_hansen,
    roc_summary,
)
from understory_core.thresholds import calibrate, flagged_share

FUSION_SEASONS = ("summer", "fall")
FEATURE_SETS = {
    "coherence": ("coh", "coh_base"),
    "backscatter": ("vh", "vh_base", "vv", "vv_base"),
    "both": ("coh", "coh_base", "vh", "vh_base", "vv", "vv_base"),
}
L2 = 1e-3


def fit_logistic(x: np.ndarray, y: np.ndarray, *, l2: float = L2) -> dict[str, np.ndarray]:
    """Class-balanced logistic regression on standardised features."""
    mean = x.mean(axis=0)
    std = x.std(axis=0)
    std[std == 0] = 1.0
    design = np.column_stack([np.ones(len(x)), (x - mean) / std])
    positive_share = float(y.mean())
    if not 0.0 < positive_share < 1.0:
        raise ValueError("need both classes to fit")
    weight = np.where(y == 1, 0.5 / positive_share, 0.5 / (1 - positive_share)) / len(y)

    def loss(beta: np.ndarray) -> tuple[float, np.ndarray]:
        z = design @ beta
        value = float(np.sum(weight * (np.logaddexp(0.0, z) - y * z)))
        value += l2 * float(np.sum(beta[1:] ** 2))
        grad = design.T @ (weight * (expit(z) - y))
        grad[1:] += 2 * l2 * beta[1:]
        return value, grad

    result = minimize(loss, np.zeros(design.shape[1]), jac=True, method="L-BFGS-B")
    return {"mean": mean, "std": std, "beta": result.x}


def score_logistic(model: dict[str, np.ndarray], x: np.ndarray) -> np.ndarray:
    """The fitted log-odds; rank-equivalent to the probability."""
    z = (x - model["mean"]) / model["std"]
    return model["beta"][0] + z @ model["beta"][1:]


def fusion_scores(
    features: dict[str, np.ndarray],
    positives: np.ndarray,
    negatives: np.ndarray,
) -> dict[str, Any]:
    """Fit on one half of the grid, score on the other, both ways round.

    ``features`` maps names (see ``FEATURE_SETS``) to 2-D layers on one
    grid; ``positives`` and ``negatives`` are boolean masks on the same grid.
    """
    shape = positives.shape
    stack = np.stack([features[k] for k in FEATURE_SETS["both"]], axis=-1)
    valid = np.all(np.isfinite(stack), axis=-1)
    columns = np.arange(shape[1])[None, :].repeat(shape[0], axis=0)
    west = columns < shape[1] // 2
    halves = {"west": west, "east": ~west}
    unfitted = {
        "coherence-level": features["coh"],
        "vh-drop": features["vh_base"] - features["vh"],
    }
    splits = []
    for train_name, test_name in (("west", "east"), ("east", "west")):
        train, test = halves[train_name] & valid, halves[test_name] & valid
        row: dict[str, Any] = {
            "train": train_name,
            "test": test_name,
            "n_train_positive": int((train & positives).sum()),
            "n_train_negative": int((train & negatives).sum()),
            "scores": {},
        }
        if row["n_train_positive"] < MIN_DETECTION_CELLS:
            row["status"] = "too-few-cells"
            splits.append(row)
            continue
        for name, layer in unfitted.items():
            row["scores"][name] = roc_summary(layer[test & positives], layer[test & negatives])
        for name, keys in FEATURE_SETS.items():
            idx = [FEATURE_SETS["both"].index(k) for k in keys]
            x_train = np.concatenate(
                [stack[train & positives][:, idx], stack[train & negatives][:, idx]]
            )
            y_train = np.concatenate(
                [np.ones((train & positives).sum()), np.zeros((train & negatives).sum())]
            )
            model = fit_logistic(x_train, y_train)
            row["scores"][name] = roc_summary(
                score_logistic(model, stack[test & positives][:, idx]),
                score_logistic(model, stack[test & negatives][:, idx]),
            )
            row["scores"][name]["standardised_coefficients"] = {
                k: round(float(b), 3) for k, b in zip(keys, model["beta"][1:], strict=True)
            }
        splits.append(row)
    return {"splits": splits}


def site_fusion(site: Site) -> dict[str, Any]:
    """Read one site's coherence and backscatter and compare them on the 2020 clearings."""
    masks = loss_history_masks(read_hansen(site))
    coherence = f"COH{DETECTION_INTERVAL_DAYS:02d}"

    def layers(season: str) -> dict[str, np.ndarray | None]:
        return {
            "coh": read_gssic(site, season, coherence),
            "vh": read_gssic(site, season, "AMP", "vh"),
            "vv": read_gssic(site, season, "AMP", "vv"),
        }

    base = layers(BASELINE_SEASON)
    out: dict[str, Any] = {
        "interval_days": DETECTION_INTERVAL_DAYS,
        "baseline_season": BASELINE_SEASON,
        "positive": CLEARING,
        "negative": STABLE,
        "backscatter_units": "gamma0 dB, terrain-flattened",
        "split": "fit on one half of the tile (by longitude), score on the other",
        "seasons": {},
    }
    if CLEARING not in masks:
        out["status"] = "missing-class"
        return out
    for season in FUSION_SEASONS:
        now = layers(season)
        merged = {**now, **{f"{k}_base": v for k, v in base.items()}}
        if any(v is None for v in merged.values()):
            out["seasons"][season] = {"status": "missing-layer"}
            continue
        features = {k: v for k, v in merged.items() if v is not None}
        out["seasons"][season] = fusion_scores(features, masks[CLEARING], masks[STABLE])
    return out


TRANSFER_SITES = ("amazon-para", "oregon-coast-range", "eastern-woodland")
ALL_TRANSFER_SITES = (
    *TRANSFER_SITES,
    "sumatra-riau",
    "central-kalimantan",
    "congo-basin",
    "bolivia-chiquitania",
    "alberta-boreal",
    "sweden-boreal",
    "georgia-pine",
    "honduras-moskitia",
    "guatemala-peten",
)
TRANSFER_FALSE_ALARM_RATE = 0.01

SiteData = tuple[np.ndarray, np.ndarray, np.ndarray]  # features (n, 6), positive, negative


def read_site_cells(site: Site, season: str) -> SiteData:
    """Every valid closed-forest cell of one site: the six features and its label."""
    masks = loss_history_masks(read_hansen(site))
    coherence = f"COH{DETECTION_INTERVAL_DAYS:02d}"
    layers: dict[str, np.ndarray | None] = {}
    for suffix, when in (("", season), ("_base", BASELINE_SEASON)):
        layers[f"coh{suffix}"] = read_gssic(site, when, coherence)
        layers[f"vh{suffix}"] = read_gssic(site, when, "AMP", "vh")
        layers[f"vv{suffix}"] = read_gssic(site, when, "AMP", "vv")
    missing = [k for k, v in layers.items() if v is None]
    if missing or CLEARING not in masks:
        raise ValueError(f"{site.name}: missing {missing or [CLEARING]}")
    stack = np.stack([layers[k] for k in FEATURE_SETS["both"]], axis=-1)
    valid = np.all(np.isfinite(stack), axis=-1)
    positive = masks[CLEARING] & valid
    negative = masks[STABLE] & valid
    keep = positive | negative
    return stack[keep], positive[keep], negative[keep]


def transfer_scores(
    cells: dict[str, SiteData], *, false_alarm_rate: float = TRANSFER_FALSE_ALARM_RATE
) -> dict[str, Any]:
    """Fit at some sites, test at another: ranking quality and whether the threshold carries.

    For every test site, the model is fitted on each other site alone and on
    all other sites pooled. ``local`` sets the threshold on the test site's
    own stable forest (possible wherever a forest mask exists); ``carried``
    keeps the threshold that gave ``false_alarm_rate`` at the training
    sites, which is what shipping a fitted detector to a new region does.
    """
    rows = []
    names = list(cells)
    for test in names:
        others = [n for n in names if n != test]
        trainings = [[n] for n in others] + ([others] if len(others) > 1 else [])
        x_test, pos_test, neg_test = cells[test]
        for train in trainings:
            x_train = np.concatenate([cells[n][0] for n in train])
            pos_train = np.concatenate([cells[n][1] for n in train])
            neg_train = np.concatenate([cells[n][2] for n in train])
            row: dict[str, Any] = {"train": train, "test": test, "sets": {}}
            for name, keys in FEATURE_SETS.items():
                idx = [FEATURE_SETS["both"].index(k) for k in keys]
                fit_rows = pos_train | neg_train
                model = fit_logistic(x_train[fit_rows][:, idx], pos_train[fit_rows].astype(float))
                train_neg_scores = score_logistic(model, x_train[neg_train][:, idx])
                carried, carried_share = calibrate(train_neg_scores, false_alarm_rate)
                s_pos = score_logistic(model, x_test[pos_test][:, idx])
                s_neg = score_logistic(model, x_test[neg_test][:, idx])
                local = roc_summary(s_pos, s_neg, false_alarm_rates=[false_alarm_rate])
                row["sets"][name] = {
                    "auc": local.get("auc"),
                    "local": {
                        "false_alarm_rate": local["operating_points"][0]["false_alarm_rate"],
                        "recall": local["operating_points"][0]["recall"],
                    }
                    if "operating_points" in local
                    else {"status": local.get("status")},
                    "carried": {
                        "false_alarm_rate": round(flagged_share(s_neg, carried, carried_share), 5),
                        "recall": round(flagged_share(s_pos, carried, carried_share), 4),
                    },
                }
            rows.append(row)
    return {"target_false_alarm_rate": false_alarm_rate, "runs": rows}


def main_transfer(argv: list[str] | None = None) -> int:
    """Fit a clearing detector on real data at some sites and test it at another."""
    import argparse
    import json
    from pathlib import Path

    from understory_core.public_coherence import SITES, SOURCES

    parser = argparse.ArgumentParser(
        prog="understory-public-transfer", description=main_transfer.__doc__
    )
    parser.add_argument("--season", choices=FUSION_SEASONS, default="fall")
    parser.add_argument(
        "--sites",
        choices=("original", "all"),
        default="original",
        help="the paper's first three sites, or all twelve scored sites",
    )
    parser.add_argument(
        "--out", type=Path, default=Path("results/public-coherence/transfer-fall.json")
    )
    args = parser.parse_args(argv)
    names = TRANSFER_SITES if args.sites == "original" else ALL_TRANSFER_SITES
    cells = {name: read_site_cells(SITES[name], args.season) for name in names}
    result = {
        "season": args.season,
        "baseline_season": BASELINE_SEASON,
        "interval_days": DETECTION_INTERVAL_DAYS,
        "positive": CLEARING,
        "negative": STABLE,
        "cells": {
            n: {"positive": int(c[1].sum()), "negative": int(c[2].sum())} for n, c in cells.items()
        },
        **transfer_scores(cells),
        "sources": SOURCES,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2) + "\n")
    print(f"wrote {args.out}")
    return 0


SUMMARY_SEASONS = ("spring", "summer", "fall")


def _recall_at_1pct(score: dict[str, Any]) -> float | None:
    points = score.get("operating_points") or []
    return points[0].get("recall") if points else None


def site_summary(result: dict[str, Any]) -> dict[str, Any]:
    """One row per site: how well each season's 12-day coherence level finds 2020 clearings.

    Reads a ``understory-public-coherence`` result. ``best_season`` is the
    season with the highest AUC against stable forest; ``fall`` is reported
    beside it because Sep-Nov is the end-of-year window the paper uses.
    """
    seasons = result["detection"]["seasons"]
    by_season = {}
    for season in SUMMARY_SEASONS:
        level = seasons.get(season, {}).get("level", {}).get(STABLE, {})
        if level.get("auc") is not None:
            by_season[season] = {"auc": level["auc"], "recall_1pct": _recall_at_1pct(level)}
    best = max(by_season, key=lambda s: by_season[s]["auc"]) if by_season else None
    bins = result["detection"]["by_loss_share"]["fall"]["operating_points"][0]["bins"]
    fusion: dict[str, Any] = {}
    for split in (
        result.get("backscatter_fusion", {}).get("seasons", {}).get("fall", {}).get("splits", [])
    ):
        for name in ("coherence", "backscatter", "both"):
            score = split["scores"].get(name, {})
            if score.get("auc") is not None:
                fusion.setdefault(name, []).append(_recall_at_1pct(score) or 0.0)
    history = result["groups"]["loss-history"]
    return {
        "site": result["site"],
        "biome": result["biome"],
        "cells": {k: history[k]["n_cells"] for k in (STABLE, CLEARING) if k in history},
        "seasons": by_season,
        "best_season": best,
        "fall_recall_mostly_cleared": bins[-1].get("recall"),
        "fall_fusion_mean_recall": {k: round(sum(v) / len(v), 3) for k, v in fusion.items()},
    }


def main_summary(argv: list[str] | None = None) -> int:
    """Summarize every site result in a directory into one table."""
    import argparse
    import json
    from pathlib import Path

    from understory_core.public_coherence import SITES

    parser = argparse.ArgumentParser(
        prog="understory-public-summary", description=main_summary.__doc__
    )
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    args = parser.parse_args(argv)
    rows = []
    for name in SITES:
        path = args.dir / f"{name}.json"
        result = json.loads(path.read_text()) if path.exists() else {}
        row = site_summary(result) if result.get("detection", {}).get("seasons") else None
        if row and row["seasons"]:  # a site with too few clearings has no scores
            rows.append(row)
    out = args.dir / "summary.json"
    out.write_text(
        json.dumps({"positive": CLEARING, "negative": STABLE, "sites": rows}, indent=2) + "\n"
    )
    print(f"wrote {out}")
    for row in rows:
        best = row["best_season"]
        fall = row["seasons"].get("fall", {})
        print(
            f"{row['site']:22s} fall AUC {fall.get('auc')} recall {fall.get('recall_1pct')}  "
            f"best {best} AUC {row['seasons'].get(best, {}).get('auc')} "
            f"recall {row['seasons'].get(best, {}).get('recall_1pct')}  "
            f"fusion {row['fall_fusion_mean_recall']}"
        )
    return 0
