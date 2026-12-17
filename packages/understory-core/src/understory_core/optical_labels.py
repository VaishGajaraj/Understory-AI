"""Can free Sentinel-2 scene classes stand in for loss labels when scoring a watch?

Every score in this paper uses Hansen's loss map as truth. A monitor
starting in a new region may have no such map for the current year, or
may not trust it. Sections 4.68 to 4.72 found that Sentinel-2's scene
classification (SCL) tells cleared from standing forest in most forests
when it is read over several looks and in the right months. This module
asks whether the same layer can score the watch itself: label each
forest cell from 2020's looks alone and estimate the watch's precision
(share of alerts that are real) and recall (share of clearings alerted),
then compare those estimates with the Hansen scores.

Months are chosen without labels and without the alerts' own looks: a
calendar month is ``quiet`` when at most 5 % of land looks (SCL 4 or 5)
on forest the watch never alerted on are classed not vegetated, from at
least 200 looks (section 4.72's noise). A forest cell is an optical
clearing when most of its land looks in the quiet months of January to
June 2020 are vegetation (at least one look) and at least half of those
in the quiet months of July to December 2020 are not vegetated (at least
two looks, section 4.68's majority rule); it is optically stable when most looks in both halves are
vegetation. Every other cell has no optical label. Hansen is used only
to score the estimates.

Prediction, committed before the run: (a) at every site where at least
30 alerts carry an optical label of each kind, the optical precision
will be within 10 points of the Hansen precision; (b) at the Congo
basin, Mosquitia and Petén, where the scene class does not see clearing
(section 4.68), fewer than 30 alerts will carry an optical clearing
label; (c) where both recalls can be computed, the optical recall will
be higher than the Hansen recall at every site, because the clearings
the scene class sees are the complete, bare ones the radar finds best.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from understory_core.public_coherence import Site

MAX_NOISE = 0.05  # largest not-vegetated share on unalerted forest for a month to be quiet
MIN_LOOKS = 200  # fewest land looks in a month for its noise to count
MIN_CELLS = 30  # fewest labelled alerts of each kind for a score to be compared


def quiet_months(bare: np.ndarray, vegetated: np.ndarray, quiet_cells: np.ndarray) -> list[int]:
    """Months (0-11) in which at most ``MAX_NOISE`` of ``quiet_cells``' land looks are bare."""
    from understory_core.season_window import month_shares

    noise = month_shares(bare, vegetated, quiet_cells)
    return [m for m, share in enumerate(noise) if share is not None and share <= MAX_NOISE]


def optical_labels(
    bare: np.ndarray, vegetated: np.ndarray, months: list[int], forest: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    """Optical clearing and optical stable forest, from looks in ``months`` of one year."""
    first = [m for m in months if m < 6]
    second = [m for m in months if m >= 6]
    if not first or not second:
        empty = np.zeros(forest.shape, bool)
        return empty, empty
    b1, v1 = bare[first].sum(axis=0, dtype=np.int32), vegetated[first].sum(axis=0, dtype=np.int32)
    b2, v2 = bare[second].sum(axis=0, dtype=np.int32), vegetated[second].sum(axis=0, dtype=np.int32)
    green_before = (b1 + v1 >= 1) & (v1 > b1)
    clearing = forest & green_before & (b2 + v2 >= 2) & (b2 >= v2)
    stable = forest & green_before & (b2 + v2 >= 1) & (v2 > b2)
    return clearing, stable


def scores(alerts: np.ndarray, positive: np.ndarray, negative: np.ndarray) -> dict[str, Any]:
    """Precision and recall of ``alerts`` against one set of labels."""
    tp = int((alerts & positive).sum())
    fp = int((alerts & negative).sum())
    pos = int(positive.sum())
    return {
        "alerts on clearing": tp,
        "alerts on stable forest": fp,
        "clearing cells": pos,
        "precision": round(tp / (tp + fp), 4) if min(tp, fp) >= MIN_CELLS else None,
        "recall": round(tp / pos, 4) if pos >= MIN_CELLS else None,
    }


def site_optical_labels(site: Site) -> dict[str, Any]:
    """The watch scored on optical labels from 2020 and on Hansen's, at one site."""
    from understory_core.confirm_watch import first_flag_season
    from understory_core.next_year_look import MONTH_NAMES
    from understory_core.s2_cloud import site_scene
    from understory_core.two_signal_sequential import site_signals

    data = site_signals(site)
    if "status" in data:
        return data
    forest, stable, cleared = data["forest"], data["stable"], data["cleared"]
    first = np.where(forest, first_flag_season(data["signals"], forest), -1)
    alerts = first >= 0
    scene = site_scene(site)
    months = quiet_months(scene["bare"], scene["vegetated"], forest & ~alerts)
    clearing, steady = optical_labels(scene["bare"], scene["vegetated"], months, forest)
    labelled = int((clearing | steady).sum())
    return {
        "site": site.name,
        "quiet months": [MONTH_NAMES[m] for m in months],
        "forest cells with an optical label": labelled,
        "optical": scores(alerts, clearing, steady),
        "Hansen": scores(alerts, cleared, stable),
        "agreement": {
            "optical clearing that Hansen calls 2020 clearing": round(
                float((clearing & cleared).sum() / max(int(clearing.sum()), 1)), 4
            ),
            "optical clearing that Hansen calls stable forest": round(
                float((clearing & stable).sum() / max(int(clearing.sum()), 1)), 4
            ),
            "Hansen 2020 clearing with an optical clearing label": round(
                float((clearing & cleared).sum() / max(int(cleared.sum()), 1)), 4
            ),
            "Hansen 2020 clearing with an optical stable label": round(
                float((steady & cleared).sum() / max(int(cleared.sum()), 1)), 4
            ),
            "alerts on optical stable forest that Hansen calls 2020 clearing": round(
                float((alerts & steady & cleared).sum() / max(int((alerts & steady).sum()), 1)), 4
            ),
            "alerts on optical stable forest that Hansen calls stable forest": round(
                float((alerts & steady & stable).sum() / max(int((alerts & steady).sum()), 1)), 4
            ),
        },
    }


def main(argv: list[str] | None = None) -> int:
    """Score the watch on Sentinel-2 scene labels and on Hansen labels, at every site."""
    import argparse
    import json
    from pathlib import Path

    from understory_core.public_coherence import SITES, SOURCES
    from understory_core.s2_cloud import SOURCE

    parser = argparse.ArgumentParser(prog="understory-optical-labels", description=main.__doc__)
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    args = parser.parse_args(argv)
    order = [s["site"] for s in json.loads((args.dir / "summary.json").read_text())["sites"]]
    rows = []
    for name in order:
        result = site_optical_labels(SITES[name])
        rows.append(result)
        print(f"{name:20s} {json.dumps(result)}", flush=True)
    out = args.dir / "optical-labels.json"
    out.write_text(
        json.dumps(
            {
                "watch": "cleaned two-signal season watch, 1 % yearly budget (section 4.19)",
                "quiet month": f"at most {MAX_NOISE} of land looks on forest the watch never "
                f"alerted on classed not vegetated, from at least {MIN_LOOKS} looks",
                "optical clearing": "most land looks in quiet months of January to June 2020 "
                "vegetation (at least 1) and at least half in quiet months of July to December "
                "2020 not vegetated (at least 2)",
                "optical stable": "most land looks vegetation in both halves of 2020",
                "min alerts for a precision": MIN_CELLS,
                "sites": rows,
                "sources": {**SOURCES, "cloud": SOURCE},
            },
            indent=2,
        )
        + "\n"
    )
    print(f"wrote {out}")
    return 0
