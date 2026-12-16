"""Can the coherence data set's own decay fit grade the watch's alerts?

Section 4.58 found that most of the watch's false alarms last all year,
so a later look cannot tell them from clearings. The coherence data set
also fits, for each season and cell, a decay model
``gamma(t) = (1 - rho) * exp(-t / tau) + rho`` to its 6-48-day pairs and
stores the fit's error. A clearing in progress has a short-lived,
changing surface; land that has been open for years is steadier. This
module asks whether those fitted values, read in the season an alert was
raised, tell section 4.19's alerts on 2020 clearing from its false
alarms, and tests one rule: a longer decay time ``tau`` means a likelier
clearing, the direction physics suggests, because forest at C-band
decorrelates within days (section 4.2). All three values were looked at
before ``tau`` was picked, so the pick is not blind.

The rule needs no labels. Each site's alerts are split at their own
median ``tau`` into a high and a low grade; labels are used only to
score the grades.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from understory_core.public_coherence import Site

LAYERS = ("tau", "rho", "rmse")
RULE = "tau"


def auc(positive: np.ndarray, negative: np.ndarray) -> float | None:
    """Chance a random positive exceeds a random negative, ties counted half."""
    positive = positive[np.isfinite(positive)]
    negative = negative[np.isfinite(negative)]
    if positive.size == 0 or negative.size == 0:
        return None
    from understory_core.two_signal_held_out import _rank

    return float(_rank(negative, positive).mean())


def alert_season_values(first: np.ndarray, layers: list[np.ndarray | None]) -> np.ndarray:
    """Each alert's value from the season it was first raised in; NaN elsewhere."""
    out = np.full(first.shape, np.nan)
    for i, layer in enumerate(layers):
        if layer is not None:
            raised = first == i
            out[raised] = layer[raised]
    return out


def grades(
    value: np.ndarray, alerts: np.ndarray, stable: np.ndarray, cleared: np.ndarray
) -> dict[str, Any]:
    """Split the alerts at their median value and score the high and low halves."""
    known = alerts & np.isfinite(value)
    median = float(np.median(value[known]))
    high = known & (value >= median)
    low = known & (value < median)

    def on_clearing(cells: np.ndarray) -> float:
        labelled = (cells & (stable | cleared)).sum()
        return round(float((cells & cleared).sum() / labelled), 4) if labelled else 0.0

    return {
        "median": round(median, 4),
        "share of alerts on 2020 clearing, high grade": on_clearing(high),
        "share of alerts on 2020 clearing, low grade": on_clearing(low),
        "share of found clearings in the high grade": round(
            float((high & cleared).sum() / max(1, (known & cleared).sum())), 4
        ),
        "share of false alarms in the high grade": round(
            float((high & stable).sum() / max(1, (known & stable).sum())), 4
        ),
    }


def site_decay_grade(site: Site) -> dict[str, Any]:
    """The decay fit's values at the watch's alerts, and the ``tau`` grade, at one site."""
    from understory_core.confirm_watch import first_flag_season
    from understory_core.public_coherence import read_gssic
    from understory_core.two_signal_sequential import site_signals
    from understory_core.two_signal_watch import GROWING

    inputs = site_signals(site)
    if "status" in inputs:
        return inputs
    stable, cleared = inputs["stable"], inputs["cleared"]
    first = first_flag_season(inputs["signals"], inputs["forest"])
    alerts = first >= 0
    values = {
        layer: alert_season_values(first, [read_gssic(site, s, layer, "vv") for s in GROWING])
        for layer in LAYERS
    }
    return {
        "site": site.name,
        "alerts on 2020 clearing": int((alerts & cleared).sum()),
        "false alarms": int((alerts & stable).sum()),
        "share of alerts on 2020 clearing": round(
            float((alerts & cleared).sum() / max(1, (alerts & (stable | cleared)).sum())), 4
        ),
        "AUC, clearing above false alarm": {
            layer: (
                None if (a := auc(v[alerts & cleared], v[alerts & stable])) is None else round(a, 3)
            )
            for layer, v in values.items()
        },
        "grade by tau": grades(values[RULE], alerts, stable, cleared),
    }


def main(argv: list[str] | None = None) -> int:
    """Grade the no-label watch's alerts by the fitted decay time, at every site."""
    import argparse
    import json
    from pathlib import Path

    from understory_core.public_coherence import SITES, SOURCES

    parser = argparse.ArgumentParser(prog="understory-decay-grade", description=main.__doc__)
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    parser.add_argument(
        "--sites", nargs="*", help="run only these sites and keep the others from the last run"
    )
    args = parser.parse_args(argv)
    summary = json.loads((args.dir / "summary.json").read_text())
    out = args.dir / "decay-grade.json"
    kept = {}
    if args.sites and out.exists():
        kept = {s["site"]: s for s in json.loads(out.read_text())["sites"]}
    rows = []
    for row in summary["sites"]:
        if args.sites and row["site"] not in args.sites:
            if row["site"] in kept:
                rows.append(kept[row["site"]])
            continue
        result = site_decay_grade(SITES[row["site"]])
        rows.append(result)
        print(f"{row['site']:20s} {result.get('status') or result['grade by tau']}", flush=True)
    out.write_text(
        json.dumps(
            {
                "watch": "cleaned two-signal season watch, 1 % yearly budget (section 4.19)",
                "values": "the coherence data set's fitted tau (days), rho and fit rmse, VV, "
                "in the season each alert was first raised",
                "grade": "high when the alert's tau is at or above the median of the site's alerts",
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
