"""Do the alerts the sky hid in 2020 get a clear look early in 2021, and what does it show?

Section 4.67 found that the watch's alerts with no clear Sentinel-2 look
before the end of 2020 (``hidden``) are often the likeliest clearings,
and section 4.68 found that Sentinel-2's own scene classification (SCL)
confirms an alert when the clear looks after it are mostly class 5, "not
vegetated". A hidden alert has no such look in 2020 by definition. This
module reads the same public archive for January to June 2021 and asks:

1. How soon after New Year does a hidden alert's cell get its first clear
   land look (SCL 4, vegetation, or 5, not vegetated)?
2. On those 2021 looks, does the majority rule of section 4.68 still
   separate alerts on 2020 clearing from false alarms, so hidden alerts
   can be confirmed a few months late instead of not at all?
3. For the alerts that did have a clear look in 2020 (``visible``), is a
   look in early 2021 as good a check as the 2020 one, or has the ground
   greened over by then?

Snow (SCL 11), water, cloud and shadow are not land looks. Labels
(Hansen 2020 loss, and forest with no loss in any year as stable) are
used only to score.

Prediction, committed before the run: (a) at Alberta and Sweden fewer
than half of the hidden alerts get a clear land look in January to March
2021, because the ground is under snow; at every other site with at
least 30 hidden alerts at least half do; (b) on the hidden alerts' 2021
looks, at every site with at least 30 alerts on clearing and 30 false
alarms that have one, the share classed not vegetated in at least half
the looks will be at least 20 points higher on clearing than on false
alarms; (c) for visible alerts on clearing, that share in early 2021
will be at least 10 points lower than after the alert in 2020 at Pará,
Riau and Central Kalimantan, where cleared ground greens over fast, and
within 10 points of it at every other site with at least 30 of them.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np

from understory_core.public_coherence import Site

NEXT_YEAR = 2021
MONTHS = (1, 2, 3, 4, 5, 6)  # January to June 2021
NEXT_CACHE = Path("data/scratch/s2-scene-2021")
MIN_CELLS = 30  # fewest cells of each kind for a share or an AUC to be compared
MIN_LOOKS = 200  # fewest land looks in a month for a monthly share to be reported
MONTH_NAMES = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def first_land_month(bare: np.ndarray, vegetated: np.ndarray) -> np.ndarray:
    """Per cell, the first month (0-based) with a land look (SCL 4 or 5); -1 if none."""
    looked = (bare.astype(np.int32) + vegetated) > 0
    return np.where(looked.any(axis=0), looked.argmax(axis=0), -1)


def wait_shares(month: np.ndarray, cells: np.ndarray) -> dict[str, Any]:
    """Among ``cells``, the share with a land look by the end of March and of June."""
    n = int(cells.sum())
    if n == 0:
        return {"alerts": 0}
    m = month[cells]
    return {
        "alerts": n,
        "share with a land look by end of March": round(float(((m >= 0) & (m <= 2)).mean()), 4),
        "share with a land look by end of June": round(float((m >= 0).mean()), 4),
    }


def monthly_bare_share(
    bare: np.ndarray, vegetated: np.ndarray, cells: np.ndarray, months: range
) -> dict[str, float | None]:
    """Per month, the share of ``cells``' land looks classed not vegetated (None if too few)."""
    out: dict[str, float | None] = {}
    for m in months:
        b = int(bare[m][cells].astype(np.int64).sum())
        v = int(vegetated[m][cells].astype(np.int64).sum())
        out[MONTH_NAMES[m]] = round(b / (b + v), 3) if b + v >= MIN_LOOKS else None
    return out


def compare(
    bare: np.ndarray,
    vegetated: np.ndarray,
    cells: np.ndarray,
    stable: np.ndarray,
    cleared: np.ndarray,
) -> dict[str, Any]:
    """Scene shares on clearing and on false alarms among ``cells``, and the AUC between them."""
    from understory_core.scene_check import bare_share_auc, scene_shares

    return {
        "alerts on 2020 clearing": scene_shares(bare, vegetated, cells & cleared),
        "false alarms": scene_shares(bare, vegetated, cells & stable),
        "AUC, not-vegetated share, clearing above false alarm": bare_share_auc(
            bare, vegetated, cells & cleared, cells & stable
        ),
    }


def site_next_year_look(site: Site) -> dict[str, Any]:
    """Hidden and visible alerts at one site, judged on Sentinel-2's January to June 2021 looks."""
    from understory_core.confirm_watch import first_flag_season
    from understory_core.optical_wait import months_to_clear
    from understory_core.s2_cloud import site_cloud, site_scene
    from understory_core.scene_check import looks_after
    from understory_core.two_signal_sequential import site_signals

    data = site_signals(site)
    if "status" in data:
        return data
    forest, stable, cleared = data["forest"], data["stable"], data["cleared"]
    first = np.where(forest, first_flag_season(data["signals"], forest), -1)
    wait = months_to_clear(first, site_cloud(site)["clear"])
    alerts = first >= 0
    hidden = alerts & (wait < 0)
    visible = alerts & (wait >= 0)
    now = site_scene(site)
    bare20, veg20 = looks_after(first, now["bare"]), looks_after(first, now["vegetated"])
    later = site_scene(site, NEXT_CACHE, year=NEXT_YEAR, months=MONTHS)
    bare21 = later["bare"].sum(axis=0).astype(np.int32)
    veg21 = later["vegetated"].sum(axis=0).astype(np.int32)
    month = first_land_month(later["bare"], later["vegetated"])
    return {
        "site": site.name,
        "products, January to June 2021": later["products"],
        "first land look in 2021": {
            "hidden alerts": wait_shares(month, hidden),
            "hidden alerts on 2020 clearing": wait_shares(month, hidden & cleared),
            "hidden false alarms": wait_shares(month, hidden & stable),
        },
        "hidden alerts, January to June 2021": compare(bare21, veg21, hidden, stable, cleared),
        "visible alerts, after the alert in 2020": compare(bare20, veg20, visible, stable, cleared),
        "visible alerts, January to June 2021": compare(bare21, veg21, visible, stable, cleared),
        "monthly not-vegetated share of land looks": {
            kind: {
                "July to December 2020": monthly_bare_share(
                    now["bare"], now["vegetated"], cells, range(6, 12)
                ),
                "January to June 2021": monthly_bare_share(
                    later["bare"], later["vegetated"], cells, range(6)
                ),
            }
            for kind, cells in (("2020 clearing", cleared), ("stable forest", stable))
        },
    }


def main(argv: list[str] | None = None) -> int:
    """Judge the watch's 2020 alerts on Sentinel-2's January to June 2021 looks, at every site."""
    import argparse
    import json

    from understory_core.public_coherence import SITES, SOURCES
    from understory_core.s2_cloud import SOURCE

    parser = argparse.ArgumentParser(prog="understory-next-year-look", description=main.__doc__)
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    parser.add_argument(
        "--sites", nargs="*", help="run only these sites and keep the others from the last run"
    )
    args = parser.parse_args(argv)
    order = [s["site"] for s in json.loads((args.dir / "summary.json").read_text())["sites"]]
    out = args.dir / "next-year-look.json"
    kept = {}
    if args.sites and out.exists():
        kept = {s["site"]: s for s in json.loads(out.read_text())["sites"]}
    rows = []
    for name in order:
        if args.sites and name not in args.sites:
            if name in kept:
                rows.append(kept[name])
            continue
        result = site_next_year_look(SITES[name])
        rows.append(result)
        print(f"{name:20s} {json.dumps(result)}", flush=True)
    out.write_text(
        json.dumps(
            {
                "watch": "cleaned two-signal season watch, 1 % yearly budget (section 4.19)",
                "hidden": "no Sentinel-2 look with SCL 4, 5 or 6 in any month of 2020 after the "
                "alert's season ends (section 4.67)",
                "land look": "Sentinel-2 L2A scene class 4 (vegetation) or 5 (not vegetated)",
                "next-year window": "products sensed January to June 2021",
                "min cells for an AUC": MIN_CELLS,
                "min land looks for a monthly share": MIN_LOOKS,
                "sites": rows,
                "sources": {**SOURCES, "cloud": SOURCE},
            },
            indent=2,
        )
        + "\n"
    )
    print(f"wrote {out}")
    return 0
