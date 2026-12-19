"""Are the alerts the sky hides worth checking another way?

Section 4.66 found that some of the watch's alerts on 2020 clearing get
no clear Sentinel-2 look before the year ends, mostly fall alerts in
the boreal forest and the wet tropics. Its counts already show that
these hidden alerts are more often on 2020 clearing than the alerts an
analyst can check on optical images (in Pará 99 % against 73 %). This
module asks two questions about them:

1. Is that a season effect? Fall alerts are the ones the sky hides, and
   fall alerts may simply be likelier clearings. Comparing hidden and
   visible alerts within the fall season alone takes the season out.
2. Can the radar data's own decay grade (section 4.59, a longer fitted
   decay time ``tau`` means a likelier clearing) sort the hidden
   alerts, so an analyst without an optical look still has a ranking?

An alert is hidden when its cell has no clear Sentinel-2 look (SCL 4, 5
or 6) in any month of 2020 after its season ends (``optical_wait``).
Labels are used only to score.

Prediction, committed before the run: (a) within fall alerts, hidden and
visible alerts will be on 2020 clearing at shares within 10 points of
each other at every site with at least 30 of each, so the gap is mostly
the season; (b) on hidden alerts, the ``tau`` AUC (clearing above false
alarm) will be within 0.1 of the site's AUC over all alerts at every
site with at least 30 hidden alerts of each kind.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from understory_core.public_coherence import Site

MIN_CELLS = 30  # fewest alerts of each kind for a share or an AUC to be reported


def share_on_clearing(cells: np.ndarray, stable: np.ndarray, cleared: np.ndarray) -> dict:
    """Alerts on 2020 clearing and false alarms among ``cells``, and the clearing share."""
    on = int((cells & cleared).sum())
    off = int((cells & stable).sum())
    return {
        "alerts on 2020 clearing": on,
        "false alarms": off,
        "share on 2020 clearing": round(on / (on + off), 4) if on + off >= MIN_CELLS else None,
    }


def graded_auc(
    value: np.ndarray, cells: np.ndarray, stable: np.ndarray, cleared: np.ndarray
) -> float | None:
    """``tau`` AUC of clearing above false alarm among ``cells``; None if either is too few."""
    from understory_core.decay_grade import auc

    pos = value[cells & cleared]
    neg = value[cells & stable]
    if min(np.isfinite(pos).sum(), np.isfinite(neg).sum()) < MIN_CELLS:
        return None
    a = auc(pos, neg)
    return None if a is None else round(a, 3)


def split(
    first: np.ndarray, wait: np.ndarray, value: np.ndarray, stable: np.ndarray, cleared: np.ndarray
) -> dict[str, Any]:
    """Hidden against visible alerts, overall and within fall, with the ``tau`` AUC of each."""
    alerts = first >= 0
    hidden = alerts & (wait < 0)
    visible = alerts & (wait >= 0)
    from understory_core.two_signal_watch import GROWING

    fall = first == GROWING.index("fall")
    out: dict[str, Any] = {}
    for name, cells in (
        ("all alerts", alerts),
        ("hidden alerts", hidden),
        ("visible alerts", visible),
        ("hidden fall alerts", hidden & fall),
        ("visible fall alerts", visible & fall),
    ):
        out[name] = {
            **share_on_clearing(cells, stable, cleared),
            "tau AUC, clearing above false alarm": graded_auc(value, cells, stable, cleared),
        }
    return out


def site_hidden_alerts(site: Site) -> dict[str, Any]:
    """Hidden and visible alerts at one site, by clearing share and by the ``tau`` grade."""
    from understory_core.confirm_watch import first_flag_season
    from understory_core.decay_grade import RULE, alert_season_values
    from understory_core.optical_wait import months_to_clear
    from understory_core.public_coherence import read_gssic
    from understory_core.s2_cloud import site_cloud
    from understory_core.two_signal_sequential import site_signals
    from understory_core.two_signal_watch import GROWING

    data = site_signals(site)
    if "status" in data:
        return data
    forest, stable, cleared = data["forest"], data["stable"], data["cleared"]
    first = np.where(forest, first_flag_season(data["signals"], forest), -1)
    wait = months_to_clear(first, site_cloud(site)["clear"])
    tau = alert_season_values(first, [read_gssic(site, s, RULE, "vv") for s in GROWING])
    by_season = {s: share_on_clearing(first == i, stable, cleared) for i, s in enumerate(GROWING)}
    return {"site": site.name, **split(first, wait, tau, stable, cleared), "by season": by_season}


def main(argv: list[str] | None = None) -> int:
    """Compare the alerts with no clear optical look in 2020 against the rest, at every site."""
    import argparse
    import json
    from pathlib import Path

    from understory_core.public_coherence import SITES, SOURCES
    from understory_core.s2_cloud import SOURCE

    parser = argparse.ArgumentParser(prog="understory-hidden-alerts", description=main.__doc__)
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    parser.add_argument(
        "--sites", nargs="*", help="run only these sites and keep the others from the last run"
    )
    args = parser.parse_args(argv)
    order = [s["site"] for s in json.loads((args.dir / "summary.json").read_text())["sites"]]
    out = args.dir / "hidden-alerts.json"
    kept = {}
    if args.sites and out.exists():
        kept = {s["site"]: s for s in json.loads(out.read_text())["sites"]}
    rows = []
    for name in order:
        if args.sites and name not in args.sites:
            if name in kept:
                rows.append(kept[name])
            continue
        result = site_hidden_alerts(SITES[name])
        rows.append(result)
        print(f"{name:20s} {json.dumps(result)}", flush=True)
    out.write_text(
        json.dumps(
            {
                "watch": "cleaned two-signal season watch, 1 % yearly budget (section 4.19)",
                "hidden": "no Sentinel-2 look with SCL 4, 5 or 6 in any month of 2020 after the "
                "alert's season ends (sections 4.65 and 4.66)",
                "grade": "fitted decay time tau in the alert's season (section 4.59)",
                "min cells for an AUC": MIN_CELLS,
                "sites": rows,
                "sources": {**SOURCES, "cloud": SOURCE},
            },
            indent=2,
        )
        + "\n"
    )
    print(f"wrote {out}")
    return 0
