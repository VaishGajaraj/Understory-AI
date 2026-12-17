"""Does the radar's decay grade plus Sentinel-2's scene class beat either alone?

Two label-free graders of the watch's alerts are now measured on the
same twelve sites: the radar's fitted decay time ``tau`` in the alert's
season (section 4.59) and the share of Sentinel-2's clear looks after
the alert that are classed not vegetated (section 4.68). They fail in
different places: the radar grade fails in the Chiquitania, where the
scene class scores 0.92. This module scores, on the same alerts, each
grader alone and a combined grade, the mean of each alert's rank (0 to
1) among its own site's alerts on the two graders. The combination
needs no labels and no fitted weights.

Only alerts with a ``tau`` value and at least one clear land look after
their season count, so all three grades are scored on the same alerts.
Labels are used only to score.

Prediction, committed before the run: (a) the combined grade's area
under the curve will be at least as high as the better single grader's,
less 0.02, at every site; (b) it will beat the better single grader by
at least 0.02 at every site where both single graders score 0.75 or
more.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from understory_core.public_coherence import Site

MIN_CELLS = 30


def site_ranks(values: np.ndarray) -> np.ndarray:
    """Each value's rank among all of them, 0 to 1, ties at their middle."""
    from understory_core.two_signal_held_out import _rank

    return _rank(values, values)


def combine(tau: np.ndarray, bare_share: np.ndarray, cells: np.ndarray) -> np.ndarray:
    """Mean rank of ``tau`` and of the not-vegetated share among ``cells``; NaN elsewhere."""
    out = np.full(cells.shape, np.nan)
    out[cells] = (site_ranks(tau[cells]) + site_ranks(bare_share[cells])) / 2
    return out


def scores(
    graders: dict[str, np.ndarray], cells: np.ndarray, stable: np.ndarray, cleared: np.ndarray
) -> dict[str, Any]:
    """Area under the curve of each grader, clearing above false alarm, among ``cells``."""
    from understory_core.decay_grade import auc

    pos, neg = cells & cleared, cells & stable
    out: dict[str, Any] = {
        "alerts on 2020 clearing": int(pos.sum()),
        "false alarms": int(neg.sum()),
    }
    for name, value in graders.items():
        ok = min(int(pos.sum()), int(neg.sum())) >= MIN_CELLS
        a = auc(value[pos], value[neg]) if ok else None
        out[f"AUC, {name}"] = None if a is None else round(a, 3)
    return out


def site_graded_alerts(site: Site) -> dict[str, Any]:
    """One site's scored alerts: the three grades, the cells scored and the labels."""
    from understory_core.confirm_watch import first_flag_season
    from understory_core.decay_grade import RULE, alert_season_values
    from understory_core.public_coherence import read_gssic
    from understory_core.s2_cloud import site_scene
    from understory_core.scene_check import looks_after
    from understory_core.two_signal_sequential import site_signals
    from understory_core.two_signal_watch import GROWING

    data = site_signals(site)
    if "status" in data:
        return data
    forest, stable, cleared = data["forest"], data["stable"], data["cleared"]
    first = np.where(forest, first_flag_season(data["signals"], forest), -1)
    tau = alert_season_values(first, [read_gssic(site, s, RULE, "vv") for s in GROWING])
    scene = site_scene(site)
    bare = looks_after(first, scene["bare"])
    looks = bare + looks_after(first, scene["vegetated"])
    share = np.where(looks > 0, bare / np.maximum(looks, 1), np.nan)
    cells = (first >= 0) & np.isfinite(tau) & (looks > 0)
    return {
        "graders": {
            "radar decay time": tau,
            "scene not-vegetated share": share,
            "combined": combine(tau, share, cells),
        },
        "cells": cells,
        "stable": stable,
        "cleared": cleared,
    }


def site_combined_grade(site: Site) -> dict[str, Any]:
    """The radar grade, the scene grade and their combination, on the same alerts at one site."""
    data = site_graded_alerts(site)
    if "status" in data:
        return data
    return {
        "site": site.name,
        **scores(data["graders"], data["cells"], data["stable"], data["cleared"]),
    }


def main(argv: list[str] | None = None) -> int:
    """Score the radar grade, the scene grade and their combination at every site."""
    import argparse
    import json
    from pathlib import Path

    from understory_core.public_coherence import SITES, SOURCES
    from understory_core.s2_cloud import SOURCE

    parser = argparse.ArgumentParser(prog="understory-combined-grade", description=main.__doc__)
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    parser.add_argument(
        "--sites", nargs="*", help="run only these sites and keep the others from the last run"
    )
    args = parser.parse_args(argv)
    order = [s["site"] for s in json.loads((args.dir / "summary.json").read_text())["sites"]]
    out = args.dir / "combined-grade.json"
    kept = {}
    if args.sites and out.exists():
        kept = {s["site"]: s for s in json.loads(out.read_text())["sites"]}
    rows = []
    for name in order:
        if args.sites and name not in args.sites:
            if name in kept:
                rows.append(kept[name])
            continue
        result = site_combined_grade(SITES[name])
        rows.append(result)
        print(f"{name:20s} {json.dumps(result)}", flush=True)
    out.write_text(
        json.dumps(
            {
                "watch": "cleaned two-signal season watch, 1 % yearly budget (section 4.19)",
                "graders": "radar: fitted decay time tau in the alert's season (section 4.59); "
                "scene: share of Sentinel-2 clear land looks after the alert's season classed "
                "not vegetated (section 4.68); combined: mean of each alert's rank on the two "
                "among the site's scored alerts",
                "scored alerts": "alerts with a tau value and at least one clear land look after",
                "sites": rows,
                "sources": {**SOURCES, "scene": SOURCE},
            },
            indent=2,
        )
        + "\n"
    )
    print(f"wrote {out}")
    return 0
