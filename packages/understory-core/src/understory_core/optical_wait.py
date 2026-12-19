"""How long does an analyst wait for a clear optical image after a watch alert?

Section 4.65 found that real 2020 cloud barely touches a yearly label
check, but that a clear Sentinel-2 look every month is rare in the wet
tropics. An analyst confirming a watch alert on optical images cares
about the second: how soon after the alert the sky clears over it.

The section 4.19 watch raises an alert when a season's coherence data
are in: the end of May (spring), August (summer) or November (fall)
2020. For each alert this module finds the first later month of 2020
with a clear Sentinel-2 look over its cell (``s2_cloud``), and reports
per site the share of alerts on 2020 clearing with a clear look in the
first month after their season, and the share with none by the end of
December. Months are whole calendar months, so a wait of one month
means a clear look within the next 31 days at most.

Prediction, committed before the run: at the four wet-tropical sites
(Riau, Central Kalimantan, the Congo basin and Pará) at least a fifth of
the alerts on 2020 clearing will have no clear look in the month after
their season; at Virginia, Georgia, Petén and the Chiquitania under a
tenth will.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from understory_core.public_coherence import Site

SEASON_END = (4, 7, 10)  # 0-based month in which each growing season ends: May, Aug, Nov


def months_to_clear(first: np.ndarray, clear: np.ndarray) -> np.ndarray:
    """Months from each alert's season end to the first clear month after it; -1 if none.

    ``first`` is the season index (0-2, or -1 for no alert) per cell and
    ``clear`` the monthly clear-look counts, shape (12, ...).
    """
    out = np.full(first.shape, -1, dtype=np.int8)
    for season, end in enumerate(SEASON_END):
        waiting = first == season
        for month in range(end + 1, 12):
            hit = waiting & (clear[month] > 0) & (out < 0)
            out[hit] = month - end
    return out


def summarize(wait: np.ndarray, first: np.ndarray, cells: np.ndarray) -> dict[str, Any]:
    """Alerts among ``cells``, and the share with a clear look in month one and by December."""
    alerts = (first >= 0) & cells
    n = int(alerts.sum())
    if n == 0:
        return {"alerts": 0}
    w = wait[alerts]
    return {
        "alerts": n,
        "share clear in the first month after the season": round(float((w == 1).mean()), 4),
        "share with no clear look by 31 December": round(float((w < 0).mean()), 4),
    }


def site_optical_wait(site: Site) -> dict[str, Any]:
    """Optical wait after the cleaned watch's alerts at one site, overall and by season."""
    from understory_core.confirm_watch import first_flag_season
    from understory_core.s2_cloud import site_cloud
    from understory_core.two_signal_sequential import site_signals
    from understory_core.two_signal_watch import GROWING

    data = site_signals(site)
    if "status" in data:
        return data
    forest, stable, cleared = data["forest"], data["stable"], data["cleared"]
    first = first_flag_season(data["signals"], forest)
    first = np.where(forest, first, -1)
    wait = months_to_clear(first, site_cloud(site)["clear"])
    return {
        "site": site.name,
        "alerts on 2020 clearing": summarize(wait, first, cleared),
        "false alarms": summarize(wait, first, stable),
        "alerts on 2020 clearing, by season": {
            s: summarize(wait, np.where(first == i, first, -1), cleared)
            for i, s in enumerate(GROWING)
        },
    }


def main(argv: list[str] | None = None) -> int:
    """Wait for a clear Sentinel-2 look after each 2020 watch alert, at the twelve sites."""
    import argparse
    import json
    from pathlib import Path

    from understory_core.public_coherence import SITES, SOURCES
    from understory_core.s2_cloud import SOURCE

    parser = argparse.ArgumentParser(prog="understory-optical-wait", description=main.__doc__)
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    parser.add_argument(
        "--sites", nargs="*", help="run only these sites and keep the others from the last run"
    )
    args = parser.parse_args(argv)
    order = [s["site"] for s in json.loads((args.dir / "summary.json").read_text())["sites"]]
    out = args.dir / "optical-wait.json"
    kept = {}
    if args.sites:
        known = order
        unknown = sorted(set(args.sites) - set(known))
        if unknown:
            parser.error(f"unknown sites: {', '.join(unknown)}")
        if out.exists():
            kept = {s["site"]: s for s in json.loads(out.read_text())["sites"]}
        missing = [n for n in known if n not in args.sites and n not in kept]
        if missing:
            parser.error(f"--sites would drop {', '.join(missing)}; run every site first")
    rows = []
    for name in order:
        if args.sites and name not in args.sites:
            if name in kept:
                rows.append(kept[name])
            continue
        result = site_optical_wait(SITES[name])
        rows.append(result)
        print(f"{name:20s} {json.dumps(result)}", flush=True)
    out.write_text(
        json.dumps(
            {
                "watch": "cleaned two-signal season watch, 1 % yearly budget (section 4.19); "
                "an alert is raised when its season ends (May, August or November 2020)",
                "clear": "a Sentinel-2 look with SCL 4, 5 or 6 in a calendar month (section 4.65)",
                "sites": rows,
                "sources": {**SOURCES, "cloud": SOURCE},
            },
            indent=2,
        )
        + "\n"
    )
    print(f"wrote {out}")
    return 0
