"""How few checked alerts decide whether to add the radar grade?

Section 4.69 found that ranking alerts by the mean of the radar
decay-time rank and the Sentinel-2 scene rank beats the scene class
alone where the radar grade works, and loses to it where the radar
grade fails (by 0.15 in the Chiquitania). A monitor at a new site has
to choose between the two without knowing which case it is in. The
cheapest way to choose is to check a few alerts by hand and keep the
grade that sorts those better.

This module simulates that check on the real alerts. At each site it
draws, 500 times, a random set of ``n`` labelled alerts from those
section 4.69 scored (n = 25, 50, 100 or 200), scores both grades on the
draw, and keeps the combined grade only if it sorts the draw better. It
reports the share of draws that keep the grade that is better over all
the site's alerts, and the mean loss in area under the curve against
always keeping that better grade. A draw with no alert of one kind
keeps the scene class. The draws are of real alerts with their real
labels; nothing is simulated but the choice of which alerts to check.

Prediction, committed before the run: (a) with 100 checked alerts the
better grade is kept in at least 90 % of draws at every site where the
two grades differ by 0.03 or more over all alerts; (b) with 100 checked
alerts the mean loss is under 0.01 at every site.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from understory_core.public_coherence import Site

SIZES = (25, 50, 100, 200)
DRAWS = 500
SCENE, COMBINED = "scene not-vegetated share", "combined"


def choose(scene: np.ndarray, combined: np.ndarray, label: np.ndarray) -> str:
    """The grade that sorts these alerts better; the scene class on a tie or one-kind draw."""
    from understory_core.decay_grade import auc

    pos, neg = label, ~label
    if pos.sum() == 0 or neg.sum() == 0:
        return SCENE
    a_scene = auc(scene[pos], scene[neg])
    a_comb = auc(combined[pos], combined[neg])
    return COMBINED if a_comb is not None and a_scene is not None and a_comb > a_scene else SCENE


def choice_trial(
    scene: np.ndarray,
    combined: np.ndarray,
    label: np.ndarray,
    full: dict[str, float],
    *,
    sizes: tuple[int, ...] = SIZES,
    draws: int = DRAWS,
    seed: int = 0,
) -> dict[str, Any]:
    """Share of draws that keep the better grade, and the mean loss, for each number checked."""
    rng = np.random.default_rng(seed)
    best = max(full, key=lambda k: full[k])
    out: dict[str, Any] = {}
    for n in sizes:
        if n > label.size:
            continue
        kept = []
        for _ in range(draws):
            pick = rng.choice(label.size, n, replace=False)
            kept.append(choose(scene[pick], combined[pick], label[pick]))
        right = np.mean([k == best for k in kept])
        loss = np.mean([full[best] - full[k] for k in kept])
        out[str(n)] = {
            "share of draws keeping the better grade": round(float(right), 3),
            "mean loss in area under the curve": round(float(loss), 4),
        }
    return out


def site_grade_choice(site: Site) -> dict[str, Any]:
    """The choice between the scene grade and the combined grade from a few checked alerts."""
    from understory_core.combined_grade import site_graded_alerts
    from understory_core.decay_grade import auc

    data = site_graded_alerts(site)
    if "status" in data:
        return data
    cells, stable, cleared = data["cells"], data["stable"], data["cleared"]
    labelled = cells & (stable | cleared)
    label = cleared[labelled]
    scene = data["graders"][SCENE][labelled]
    combined = data["graders"][COMBINED][labelled]
    full = {
        SCENE: float(auc(scene[label], scene[~label]) or 0.5),
        COMBINED: float(auc(combined[label], combined[~label]) or 0.5),
    }
    return {
        "site": site.name,
        "labelled alerts": int(label.size),
        "share on 2020 clearing": round(float(label.mean()), 4),
        "area under the curve, all alerts": {k: round(v, 3) for k, v in full.items()},
        "better grade": max(full, key=lambda k: full[k]),
        "by number of checked alerts": choice_trial(scene, combined, label, full),
    }


def main(argv: list[str] | None = None) -> int:
    """Choose between the scene grade and the combined grade from a few checked alerts."""
    import argparse
    import json
    from pathlib import Path

    from understory_core.public_coherence import SITES, SOURCES
    from understory_core.s2_cloud import SOURCE

    parser = argparse.ArgumentParser(prog="understory-grade-choice", description=main.__doc__)
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    parser.add_argument(
        "--sites", nargs="*", help="run only these sites and keep the others from the last run"
    )
    args = parser.parse_args(argv)
    order = [s["site"] for s in json.loads((args.dir / "summary.json").read_text())["sites"]]
    out = args.dir / "grade-choice.json"
    kept = {}
    if args.sites and out.exists():
        kept = {s["site"]: s for s in json.loads(out.read_text())["sites"]}
    rows = []
    for name in order:
        if args.sites and name not in args.sites:
            if name in kept:
                rows.append(kept[name])
            continue
        result = site_grade_choice(SITES[name])
        rows.append(result)
        print(f"{name:20s} {json.dumps(result)}", flush=True)
    out.write_text(
        json.dumps(
            {
                "choice": "keep the combined grade (section 4.69) over the scene class alone "
                "only if it sorts a random draw of checked alerts better",
                "draws per size": DRAWS,
                "sites": rows,
                "sources": {**SOURCES, "scene": SOURCE},
            },
            indent=2,
        )
        + "\n"
    )
    print(f"wrote {out}")
    return 0
