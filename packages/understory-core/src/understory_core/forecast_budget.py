"""Can last year's clearing set a no-label watch's budget?

Section 4.39 found that a self-set watch's yearly budget caps its alerts:
it spends the budget on the year's clearings first, so a 1 % budget gives
fewer than 1 % false alarms on stable forest, and a 0.1 % budget finds
almost nothing wherever more than 0.1 % of the forest is cleared. It
suggested a budget of the false-alarm target plus the share of forest
expected to be cleared. This module tests that with the one forecast a
user always has: the share of forest cleared the year before, from the
Hansen map (2019 for the 2020 watch).

For each target rate it runs the self-set two-signal watch of section
4.19 with three budgets: the target alone, the target plus 2019's
clearing share, and the target plus 2020's own clearing share, which no
user knows in advance and marks the most a forecast can give. It reports
recall and false alarms on stable forest for each, beside the labelled
watch of section 4.37 at the same target.
"""

from __future__ import annotations

from typing import Any

import numpy as np
from rasterio.enums import Resampling

from understory_core.public_coherence import (
    HANSEN_BASE,
    MIN_LOSS_FRACTION,
    MIN_TREECOVER_FOREST,
    Site,
    _resample_to_site,
    hansen_tile,
)
from understory_core.self_set_rates import WATCH
from understory_core.sequential_calibration import score
from understory_core.two_signal_sequential import sequential_flags, site_signals

TARGETS = (0.01, 0.001)
PRIOR_LOSS_SHARE = 0.05
FORECAST_YEAR = 19  # Hansen lossyear code for 2019
WATCHED_YEAR = 20  # Hansen lossyear code for 2020


def clearing_share(
    treecover: np.ndarray,
    loss_before: np.ndarray,
    loss_year: np.ndarray,
) -> float:
    """Share of the year's watchable forest that the year's loss mostly clears.

    Forest is a cell with at least ``MIN_TREECOVER_FOREST`` % canopy in 2000
    and at most ``PRIOR_LOSS_SHARE`` lost before the year; a cell counts as
    cleared when at least ``MIN_LOSS_FRACTION`` of it is lost that year, the
    rule section 4.1 uses for 2020 clearings.
    """
    with np.errstate(invalid="ignore"):
        forest = (treecover >= MIN_TREECOVER_FOREST) & (
            np.nan_to_num(loss_before, nan=1.0) <= PRIOR_LOSS_SHARE
        )
        cleared = np.nan_to_num(loss_year, nan=0.0) >= MIN_LOSS_FRACTION
    if not forest.any():
        return 0.0
    return float(cleared[forest].mean())


def read_forecast_share(site: Site, year: int = FORECAST_YEAR) -> float:
    """Share of the forest cleared in Hansen year ``year`` (19 = 2019) at one site."""
    west, _, _, north = site.bounds
    tile = hansen_tile(north - 1e-6, west + 1e-6)
    base = f"{HANSEN_BASE}/Hansen_GFC-2023-v1.11"
    loss_url = f"{base}_lossyear_{tile}.tif"
    treecover = _resample_to_site(f"{base}_treecover2000_{tile}.tif", site, Resampling.average)
    before = _resample_to_site(
        loss_url,
        site,
        Resampling.average,
        transform_values=lambda y: ((y >= 1) & (y < year)).astype(np.float32),
    )
    during = _resample_to_site(
        loss_url,
        site,
        Resampling.average,
        transform_values=lambda y: (y == year).astype(np.float32),
    )
    return clearing_share(treecover, before, during)


def budgets(target: float, forecast: float, actual: float) -> dict[str, float]:
    """The three yearly budgets compared for one target rate."""
    return {
        "target alone": target,
        "target plus last year's clearing": target + forecast,
        "target plus this year's clearing": target + actual,
    }


def site_forecast_budget(site: Site, targets: tuple[float, ...] = TARGETS) -> dict[str, Any]:
    """The self-set watch at each target with and without a clearing forecast at one site."""
    inputs = site_signals(site)
    if "status" in inputs:
        return inputs
    forest, stable, cleared = inputs["forest"], inputs["stable"], inputs["cleared"]
    # Both shares use one rule, so the forecast and the most it can give are
    # compared like for like. ``cleared`` (the recall labels) also drops cells
    # that lost more than a sliver in another year, 2021-2023 included; a user
    # forecasting in 2020 cannot know later loss, and a watch spends its budget
    # on those cells too.
    forecast = read_forecast_share(site, FORECAST_YEAR)
    actual = read_forecast_share(site, WATCHED_YEAR)
    rows = []
    for target in targets:
        for name, budget in budgets(target, forecast, actual).items():
            result = score(
                sequential_flags(inputs["signals"], forest, rate=budget), stable, cleared
            )[WATCH]
            rows.append(
                {
                    "target": target,
                    "budget": name,
                    "yearly budget": round(budget, 5),
                    "false alarms on stable forest": result["false_alarm"],
                    "recall": result["recall"],
                }
            )
    return {
        "site": site.name,
        "share of forest cleared in 2019": round(forecast, 4),
        "share of forest cleared in 2020": round(actual, 4),
        "rows": rows,
    }


def main(argv: list[str] | None = None) -> int:
    """The self-set watch with a budget raised by last year's clearing, at 1 % and 0.1 %."""
    import argparse
    import json
    from pathlib import Path

    from understory_core.public_coherence import SITES, SOURCES

    parser = argparse.ArgumentParser(prog="understory-forecast-budget", description=main.__doc__)
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    parser.add_argument(
        "--sites", nargs="*", help="run only these sites and keep the others from the last run"
    )
    args = parser.parse_args(argv)
    summary = json.loads((args.dir / "summary.json").read_text())
    out = args.dir / "forecast-budget.json"
    kept = {}
    if args.sites and out.exists():
        kept = {s["site"]: s for s in json.loads(out.read_text())["sites"]}
    labelled = {
        s["site"]: {p["false alarm rate"]: p["recall"] for p in s.get("points", [])}
        for s in json.loads((args.dir / "operating-points.json").read_text())["sites"]
    }
    rows = []
    for row in summary["sites"]:
        if args.sites and row["site"] not in args.sites:
            if row["site"] in kept:
                rows.append(kept[row["site"]])
            continue
        result = site_forecast_budget(SITES[row["site"]])
        for r in result.get("rows", []):
            r["labelled watch recall"] = labelled.get(row["site"], {}).get(r["target"])
        rows.append(result)
        line = [
            (r["target"], r["budget"][:22], r["false alarms on stable forest"], r["recall"])
            for r in result.get("rows", [])
        ]
        print(
            f"{row['site']:20s} {result.get('share of forest cleared in 2019')} "
            f"{result.get('share of forest cleared in 2020')} {line}",
            flush=True,
        )
    out.write_text(
        json.dumps(
            {
                "score": "self-set two-signal watch, dropping cells flagged earlier (section 4.19)",
                "targets": list(TARGETS),
                "forecast": (
                    "share of forest (2000 canopy >= 70 %, <= 5 % lost before) "
                    "at least half cleared in 2019, from Hansen"
                ),
                "labelled watch": (
                    "two-signal watch with thresholds on stable forest (section 4.37)"
                ),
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
