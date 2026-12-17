"""Can a monitor pick, without labels, the months in which the scene class confirms alerts?

Section 4.71 found that Sentinel-2's scene classification (SCL) confirms
alerts only in some months: in winter untouched northern forest reads
not vegetated, and in the wet season of the seasonal tropics cleared
ground reads as vegetation. A monitor needs to know which months to
trust at its own site, and it will not have labels.

This module picks the months from one year's images and the watch's own
alerts, with no labels, and tests them on the next year's images. For
each calendar month of 2020 it measures, among land looks (SCL 4 or 5):

- ``noise``: the share classed not vegetated on forest cells the watch
  never alerted on, which are nearly all untouched;
- ``contrast``: the share on alerted cells minus ``noise``.

A month is kept when ``noise`` is at most 5 % and ``contrast`` at least
20 points, each from at least 200 looks; with no month kept, all are
kept. The rule of section 4.68, not vegetated in at least half the
looks, is then applied to every 2020 alert on its 2021 looks (January to
December), once on all months and once on the kept months only, and
scored with the labels (Hansen 2020 loss against forest with no loss in
any year) for hidden alerts (no clear 2020 look after the alert,
section 4.67) and visible ones.

Prediction, committed before the run: (a) in Pará and the Chiquitania,
where the wet season greens cleared ground, the kept months will all
fall in June to November, and on visible alerts the kept-month rule will
mark at least 30 points more alerts on clearing than the all-month rule
does, with false alarms within 5 points; (b) in Virginia, Alberta and
Sweden no month from December to March will be kept, and the kept-month
rule will mark fewer false alarms than the all-month rule; (c) at every
site with at least 30 alerts on clearing and 30 false alarms with a kept
look, the area under the curve of the not-vegetated share on kept
months will be at least that on all months minus 0.02.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np

from understory_core.public_coherence import Site

LATE_CACHE = Path("data/scratch/s2-scene-2021-late")  # July to December 2021
LATE_MONTHS = (7, 8, 9, 10, 11, 12)
MAX_NOISE = 0.05  # largest not-vegetated share on unalerted forest for a month to be kept
MIN_CONTRAST = 0.20  # smallest gap between alerted and unalerted cells for a month to be kept
MIN_LOOKS = 200  # fewest land looks in a month for its shares to count


def month_shares(bare: np.ndarray, vegetated: np.ndarray, cells: np.ndarray) -> list[float | None]:
    """Per calendar month, the not-vegetated share of ``cells``' land looks (None if too few)."""
    out: list[float | None] = []
    for m in range(12):
        b = int(bare[m][cells].astype(np.int64).sum())
        v = int(vegetated[m][cells].astype(np.int64).sum())
        out.append(b / (b + v) if b + v >= MIN_LOOKS else None)
    return out


def pick_months(
    bare: np.ndarray, vegetated: np.ndarray, alerts: np.ndarray, forest: np.ndarray
) -> tuple[list[int], list[float | None], list[float | None]]:
    """Kept months (0-11) from one year's looks, with each month's noise and contrast."""
    noise = month_shares(bare, vegetated, forest & ~alerts)
    on_alerts = month_shares(bare, vegetated, alerts)
    contrast: list[float | None] = []
    kept: list[int] = []
    for m, (a, n) in enumerate(zip(on_alerts, noise, strict=True)):
        contrast.append(None if a is None or n is None else a - n)
        if a is not None and n is not None and n <= MAX_NOISE and a - n >= MIN_CONTRAST:
            kept.append(m)
    return kept or list(range(12)), noise, contrast


def site_season_window(site: Site) -> dict[str, Any]:
    """Months picked without labels from 2020, tested on every 2020 alert's 2021 looks."""
    from understory_core.confirm_watch import first_flag_season
    from understory_core.next_year_look import MONTH_NAMES, MONTHS, NEXT_CACHE, NEXT_YEAR, compare
    from understory_core.optical_wait import months_to_clear
    from understory_core.s2_cloud import site_cloud, site_scene
    from understory_core.two_signal_sequential import site_signals

    data = site_signals(site)
    if "status" in data:
        return data
    forest, stable, cleared = data["forest"], data["stable"], data["cleared"]
    first = np.where(forest, first_flag_season(data["signals"], forest), -1)
    wait = months_to_clear(first, site_cloud(site)["clear"])
    alerts = first >= 0
    now = site_scene(site)
    kept, noise, contrast = pick_months(now["bare"], now["vegetated"], alerts, forest)
    early = site_scene(site, NEXT_CACHE, year=NEXT_YEAR, months=MONTHS)
    late = site_scene(site, LATE_CACHE, year=NEXT_YEAR, months=LATE_MONTHS)
    bare = early["bare"].astype(np.int32) + late["bare"]
    veg = early["vegetated"].astype(np.int32) + late["vegetated"]
    all_bare, all_veg = bare.sum(axis=0), veg.sum(axis=0)
    kept_bare, kept_veg = bare[kept].sum(axis=0), veg[kept].sum(axis=0)

    def pct(x: float | None) -> float | None:
        return None if x is None else round(x, 3)

    out: dict[str, Any] = {
        "site": site.name,
        "products, 2021": early["products"] + late["products"],
        "kept months": [MONTH_NAMES[m] for m in kept],
        "2020 noise by month": {MONTH_NAMES[m]: pct(noise[m]) for m in range(12)},
        "2020 contrast by month": {MONTH_NAMES[m]: pct(contrast[m]) for m in range(12)},
    }
    for name, cells in (
        ("hidden alerts", alerts & (wait < 0)),
        ("visible alerts", alerts & (wait >= 0)),
    ):
        out[name] = {
            "all months of 2021": compare(all_bare, all_veg, cells, stable, cleared),
            "kept months of 2021": compare(kept_bare, kept_veg, cells, stable, cleared),
        }
    return out


def main(argv: list[str] | None = None) -> int:
    """Pick confirmation months without labels from 2020 and test them on 2021, at every site."""
    import argparse
    import json

    from understory_core.public_coherence import SITES, SOURCES
    from understory_core.s2_cloud import SOURCE

    parser = argparse.ArgumentParser(prog="understory-season-window", description=main.__doc__)
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    parser.add_argument(
        "--sites", nargs="*", help="run only these sites and keep the others from the last run"
    )
    args = parser.parse_args(argv)
    order = [s["site"] for s in json.loads((args.dir / "summary.json").read_text())["sites"]]
    out = args.dir / "season-window.json"
    kept = {}
    if args.sites and out.exists():
        kept = {s["site"]: s for s in json.loads(out.read_text())["sites"]}
    rows = []
    for name in order:
        if args.sites and name not in args.sites:
            if name in kept:
                rows.append(kept[name])
            continue
        result = site_season_window(SITES[name])
        rows.append(result)
        print(f"{name:20s} {json.dumps(result)}", flush=True)
    out.write_text(
        json.dumps(
            {
                "watch": "cleaned two-signal season watch, 1 % yearly budget (section 4.19)",
                "month choice": f"2020 looks, no labels: not-vegetated share on unalerted forest "
                f"at most {MAX_NOISE}, and at least {MIN_CONTRAST} higher on alerted cells, "
                f"each from at least {MIN_LOOKS} land looks",
                "rule": "not vegetated in at least half the land looks (section 4.68)",
                "test looks": "Sentinel-2 L2A products sensed January to December 2021",
                "sites": rows,
                "sources": {**SOURCES, "cloud": SOURCE},
            },
            indent=2,
        )
        + "\n"
    )
    print(f"wrote {out}")
    return 0
