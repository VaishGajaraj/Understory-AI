"""Can last year's loss map tell a user, before they start, how many alerts will be real?

Section 4.61 found that the watch keeps its false-alarm promise at new
tiles, yet in eastern Cameroon and Madagascar only 3 % of its alerts sit
on 2020 clearing. The share of alerts that are real follows from three
numbers::

    real share = r q / (r q + f (1 - q))

where ``r`` is the watch's recall, ``f`` its false-alarm rate and ``q`` the
share of watched forest cleared that year. A user knows none of them for
the coming year, but can take ``r`` and ``f`` from published tests (here,
the means at the twelve study sites) and ``q`` from last year's loss map.

This module reads, for each tile, Hansen's 2019 loss to get ``q`` as a
user starting in 2020 would have it, and the same for 2020 as a check. It
forecasts each tile's real share from the study sites' mean recall and
false-alarm rate, and compares it with the real share the watch actually
gave (``decay-grade.json``, ``decay-grade-new-sites.json`` and
``watch-new-sites.json``). The twelve tiles of sections 4.60 and 4.61
played no part in setting ``r`` and ``f``.

Cells are those used everywhere else: about 90 m, closed forest in 2000
(at least 70 % canopy). For a year Y, a cell is in the forest standing
at the start of Y when at most 5 % of it was lost before Y; it was cleared
in Y when half of it was lost in Y and at most a tenth in other years up
to Y; it was not cleared when none of it was lost up to Y.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from understory_core.public_coherence import (
    HANSEN_BASE,
    MIN_LOSS_FRACTION,
    MIN_TREECOVER_FOREST,
    Site,
    _resample_to_site,
    hansen_tile,
)

PRIOR_SHARE = 0.05
OTHER_SHARE = 0.1
REAL_MAJORITY = 0.5


def forecast_real_share(recall: float, false_alarm: float, cleared: float) -> float:
    """The share of alerts on clearing, given recall, false-alarm rate and the cleared share."""
    hits = recall * cleared
    false = false_alarm * (1 - cleared)
    return hits / (hits + false) if hits + false > 0 else 0.0


def cleared_share(
    treecover: np.ndarray, before: np.ndarray, during: np.ndarray, *, others: np.ndarray
) -> float | None:
    """Share of the forest standing at the start of a year that was cleared in it.

    ``before`` is each cell's share lost in earlier years, ``during`` its share
    lost in the year and ``others`` its share lost in any other year up to it.
    """
    with np.errstate(invalid="ignore"):
        standing = (treecover >= MIN_TREECOVER_FOREST) & (before <= PRIOR_SHARE)
        cleared = standing & (during >= MIN_LOSS_FRACTION) & (others <= OTHER_SHARE)
        kept = standing & (before == 0) & (during == 0)
    n = int((cleared | kept).sum())
    return float(cleared.sum() / n) if n else None


def labelled_share(
    treecover: np.ndarray, before: np.ndarray, during: np.ndarray, *, later: np.ndarray
) -> float | None:
    """The year's cleared share as the watch's own labels count it.

    The watch scores alerts against cells cleared in the year with at most a
    tenth lost in any other year, later years included, and against stable
    forest with no loss in any year (``public_coherence.loss_history_masks``).
    The real share it reports is hits over hits plus false alarms on those
    two groups, so this is the ``q`` that matches it. Only hindsight gives it:
    ``later`` is each cell's share lost after the year.
    """
    with np.errstate(invalid="ignore"):
        standing = (treecover >= MIN_TREECOVER_FOREST) & (before <= PRIOR_SHARE)
        cleared = standing & (during >= MIN_LOSS_FRACTION) & (before + later <= OTHER_SHARE)
        stable = standing & (before == 0) & (during == 0) & (later == 0)
    n = int((cleared | stable).sum())
    return float(cleared.sum() / n) if n else None


def site_cleared_shares(site: Site) -> dict[str, float | None]:
    """Hansen's cleared share of standing closed forest in 2019 and 2020, for one tile."""
    from rasterio.enums import Resampling

    west, _, _, north = site.bounds
    tile = hansen_tile(north - 1e-6, west + 1e-6)
    base = f"{HANSEN_BASE}/Hansen_GFC-2023-v1.11"
    treecover = _resample_to_site(f"{base}_treecover2000_{tile}.tif", site, Resampling.average)
    url = f"{base}_lossyear_{tile}.tif"

    def share(lo: int, hi: int) -> np.ndarray:
        return _resample_to_site(
            url,
            site,
            Resampling.average,
            transform_values=lambda y: ((y >= lo) & (y <= hi)).astype(np.float32),
        )

    to_2018, in_2019, in_2020 = share(1, 18), share(19, 19), share(20, 20)
    after_2020 = share(21, 99)
    return {
        "2019": cleared_share(treecover, to_2018, in_2019, others=to_2018),
        "2020": cleared_share(treecover, to_2018 + in_2019, in_2020, others=to_2018 + in_2019),
        "2020 labels": labelled_share(treecover, to_2018 + in_2019, in_2020, later=after_2020),
    }


MIN_ALERTS = 50


def _observed(directory: Any) -> dict[str, dict[str, Any]]:
    """Each tile's alerts on 2020 clearing and false alarms, from the earlier runs."""
    import json

    rows: dict[str, dict[str, Any]] = {}
    for s in json.loads((directory / "decay-grade.json").read_text())["sites"]:
        rows[s["site"]] = {"group": "study", **s}
    for s in json.loads((directory / "decay-grade-new-sites.json").read_text())["sites"]:
        rows[s["site"]] = {"group": "new, section 4.60", **s}
    for s in json.loads((directory / "watch-new-sites.json").read_text())["sites"]:
        rows[s["site"]] = {"group": "new, section 4.61", **s.get("decay grade", {})}
    return rows


def main(argv: list[str] | None = None) -> int:
    """Forecast each tile's share of real alerts from last year's loss, and check it."""
    import argparse
    import json
    from pathlib import Path

    from understory_core.decay_grade_new_sites import NEW_SITES as FIRST
    from understory_core.public_coherence import SITES, SOURCES
    from understory_core.watch_new_sites import NEW_SITES as SECOND

    parser = argparse.ArgumentParser(prog="understory-precision-forecast", description=main.__doc__)
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    parser.add_argument(
        "--sites", nargs="*", help="run only these sites and keep the others from the last run"
    )
    args = parser.parse_args(argv)
    study = json.loads((args.dir / "two-signal-sequential.json").read_text())["sites"]
    # A site with an empty class scores null; average the sites that have both.
    scored = [
        s["both cleaned-watch"]
        for s in study
        if "both cleaned-watch" in s
        and s["both cleaned-watch"]["recall"] is not None
        and s["both cleaned-watch"]["false_alarm"] is not None
    ]
    if len(scored) < len(study):
        print(f"{len(study) - len(scored)} site(s) left out of the average: no score")
    recall = float(np.mean([s["recall"] for s in scored]))
    false_alarm = float(np.mean([s["false_alarm"] for s in scored]))
    observed = _observed(args.dir)
    order = [s["site"] for s in json.loads((args.dir / "summary.json").read_text())["sites"]]
    tiles = {**{n: SITES[n] for n in order}, **FIRST, **SECOND}
    out = args.dir / "precision-forecast.json"
    kept = {}
    if args.sites and out.exists():
        kept = {s["site"]: s for s in json.loads(out.read_text())["sites"]}
    rows = []
    for name, site in tiles.items():
        if args.sites and name not in args.sites:
            if name in kept:
                rows.append(kept[name])
            continue
        seen = observed.get(name, {})
        hits, false = seen.get("alerts on 2020 clearing", 0), seen.get("false alarms", 0)
        q = site_cleared_shares(site)
        row: dict[str, Any] = {
            "site": name,
            "group": seen.get("group"),
            "cleared share 2019": None if q["2019"] is None else round(q["2019"], 5),
            "cleared share 2020": None if q["2020"] is None else round(q["2020"], 5),
            "cleared share 2020, as the watch's labels count it": None
            if q["2020 labels"] is None
            else round(q["2020 labels"], 5),
            "alerts on 2020 clearing": hits,
            "false alarms": false,
        }
        if hits + false >= MIN_ALERTS and q["2019"] is not None and q["2020"] is not None:
            real = hits / (hits + false)
            row["real share"] = round(real, 4)
            row["forecast from 2019 loss"] = round(
                forecast_real_share(recall, false_alarm, q["2019"]), 4
            )
            row["forecast from 2020 loss"] = round(
                forecast_real_share(recall, false_alarm, q["2020"]), 4
            )
            if q["2020 labels"] is not None:
                row["forecast from 2020 labels"] = round(
                    forecast_real_share(recall, false_alarm, q["2020 labels"]), 4
                )
            row["majority call right"] = (row["forecast from 2019 loss"] >= REAL_MAJORITY) == (
                real >= REAL_MAJORITY
            )
        else:
            row["status"] = "too few alerts to score"
        rows.append(row)
        print(f"{name:20s} {row}", flush=True)
    out.write_text(
        json.dumps(
            {
                "question": "forecast the share of real alerts from last year's loss map",
                "formula": "r q / (r q + f (1 - q))",
                "recall r, mean of the twelve study sites": round(recall, 4),
                "false-alarm rate f, mean of the twelve study sites": round(false_alarm, 5),
                "sites": rows,
                "sources": SOURCES,
            },
            indent=2,
        )
        + "\n"
    )
    print(f"wrote {out}")
    return 0
