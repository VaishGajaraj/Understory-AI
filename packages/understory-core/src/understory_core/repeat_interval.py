"""Which repeat interval separates clearings from forest best at C-band?

Every detection result in the whitepaper uses 12-day coherence, because
12 days is NISAR's repeat cycle. The global Sentinel-1 coherence data set
also gives seasonal coherence at 6, 18, 24, 36 and 48 days, and the
parameters of an exponential decay fitted to them: ``rho`` (the coherence
the decay levels off at) and ``tau`` (its time constant, in days). A missed
pass turns a 12-day pair into a 24-day pair, and other missions repeat at
other intervals, so it matters whether 12 days is a good wait or only the
one NISAR happens to have.

For each site this module takes September–November, the season the 12-day
results are strongest in, and scores each interval's coherence, the fitted
``rho`` and ``tau``, and the mean over the intervals present, the same way
as section 4.8: 2020 clearings against stable forest, AUC, and recall at
1 % false alarms. Some intervals cover only part of a tile, so each is
also compared with 12-day coherence on the same cells. A layer can rank
clearings lower rather than higher (a time constant can run either way),
so each score is taken in the direction that ranks clearings higher and
that direction is reported. The 12-day row reproduces section 4.8.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from understory_core.public_coherence import (
    CLEARING,
    INTERVALS_DAYS,
    STABLE,
    Site,
    loss_history_masks,
    read_gssic,
    read_hansen,
    roc_summary,
)

SEASON = "fall"
FIT_LAYERS = ("rho", "tau")
FALSE_ALARM_RATE = 0.01
REFERENCE_DAYS = 12  # NISAR's repeat cycle


def score_layer(layer: np.ndarray | None, positive: np.ndarray, negative: np.ndarray) -> dict:
    """AUC and recall at 1 % false alarms, in whichever direction ranks positives higher."""
    if layer is None:
        return {"status": "missing"}
    pos, neg = layer[positive], layer[negative]
    out: dict[str, Any] = {
        "median, cleared": _median(pos),
        "median, stable forest": _median(neg),
    }
    higher = roc_summary(pos, neg, false_alarm_rates=(FALSE_ALARM_RATE,))
    if "auc" not in higher:
        return {**out, **higher}
    best, direction = higher, "higher"
    if higher["auc"] < 0.5:
        best, direction = roc_summary(-pos, -neg, false_alarm_rates=(FALSE_ALARM_RATE,)), "lower"
    point = best["operating_points"][0]
    return {
        **out,
        "clearings score": direction,
        "n cleared": best["n_positive"],
        "n stable forest": best["n_negative"],
        "auc": best["auc"],
        "recall at 1 %": point["recall"],
        "false alarms": point["false_alarm_rate"],
    }


def _median(values: np.ndarray) -> float | None:
    values = values[np.isfinite(values)]
    return round(float(np.median(values)), 4) if values.size else None


def mean_coherence(layers: dict[int, np.ndarray | None]) -> np.ndarray | None:
    """Each cell's mean over the intervals that have a value there."""
    present = [layer for layer in layers.values() if layer is not None]
    if not present:
        return None
    stack = np.stack(present)
    with np.errstate(invalid="ignore"):
        counts = np.isfinite(stack).sum(axis=0)
        total = np.nansum(stack, axis=0)
        return np.where(counts > 0, total / np.maximum(counts, 1), np.nan)


def best_interval(by_interval: dict[str, dict]) -> str | None:
    """The interval with the highest recall at 1 %, AUC breaking ties."""
    scored = {d: row for d, row in by_interval.items() if "auc" in row}
    if not scored:
        return None
    return max(scored, key=lambda d: (scored[d]["recall at 1 %"], scored[d]["auc"]))


def site_intervals(site: Site, *, pol: str = "vv") -> dict[str, Any]:
    """Sep-Nov coherence at each repeat interval, scored against stable forest."""
    masks = loss_history_masks(read_hansen(site))
    if CLEARING not in masks or STABLE not in masks:
        return {"site": site.name, "status": "missing-class"}
    pos, neg = masks[CLEARING], masks[STABLE]
    layers = {d: read_gssic(site, SEASON, f"COH{d:02d}", pol) for d in INTERVALS_DAYS}
    by_interval = {f"{d}": score_layer(layer, pos, neg) for d, layer in layers.items()}
    reference = layers.get(REFERENCE_DAYS)
    for d, layer in layers.items():
        row = by_interval[f"{d}"]
        if d == REFERENCE_DAYS or layer is None or reference is None or "auc" not in row:
            continue
        same = np.isfinite(layer)
        on_same = score_layer(reference, pos & same, neg & same)
        row[f"{REFERENCE_DAYS}-day on the same cells"] = {
            k: on_same.get(k) for k in ("auc", "recall at 1 %", "n cleared")
        }
    return {
        "site": site.name,
        "by interval (days)": by_interval,
        "best interval (days)": best_interval(by_interval),
        "mean over intervals": score_layer(mean_coherence(layers), pos, neg),
        "decay fit": {
            p: score_layer(read_gssic(site, SEASON, p, pol), pos, neg) for p in FIT_LAYERS
        },
    }


def main(argv: list[str] | None = None) -> int:
    """Which repeat interval of Sep-Nov coherence best separates 2020 clearings from forest."""
    import argparse
    import json
    from pathlib import Path

    from understory_core.public_coherence import SITES, SOURCES

    parser = argparse.ArgumentParser(prog="understory-repeat-interval", description=main.__doc__)
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    args = parser.parse_args(argv)
    summary = json.loads((args.dir / "summary.json").read_text())
    rows = []
    for row in summary["sites"]:
        result = site_intervals(SITES[row["site"]])
        rows.append(result)
        recalls = {
            d: r.get("recall at 1 %") for d, r in result.get("by interval (days)", {}).items()
        }
        print(f"{row['site']:20s} {recalls} best {result.get('best interval (days)')}", flush=True)
    out = args.dir / "repeat-interval.json"
    out.write_text(
        json.dumps(
            {
                "season": "Sep-Nov 2020",
                "score": "seasonal median coherence (or fitted rho, tau), stable forest negatives",
                "false_alarm_rate": FALSE_ALARM_RATE,
                "sites": rows,
                "sources": SOURCES,
            },
            indent=2,
        )
        + "\n"
    )
    print(f"wrote {out}")
    return 0
