"""A fair test of the section 4.19 watch and the section 4.59 grade at six new sites.

Every number in sections 4.1–4.60 for the no-label watch comes from the
twelve study sites the watch was built on. This module names six more
one-degree tiles, used nowhere else in this work (not in section 4.60
either), and writes down what we expect before any of them is read. The
predictions are committed before the first run, so the git history shows
they came first.

Predictions for the cleaned two-signal watch of section 4.19, at every
tile the data covers:

1. It keeps its false-alarm promise: at most 1 % of stable forest is
   flagged over the year (0.16–0.85 % at the twelve study sites).
2. Mean recall over the new tiles lands within 12 points of the study
   sites' 33 %.

Predictions for the decay-time grade of section 4.59, scored by the rule
in ``decay_grade_new_sites``: it works where clearing is wholesale (soy and
pasture, timber clear-cuts, pulp and oil-palm plantations) and fails where
it is smallholder farming.

Data: the same public sources as every other study here (the Global
Seasonal Sentinel-1 Interferometric Coherence data set, ESA WorldCover and
Hansen Global Forest Change), read for new tiles.
"""

from __future__ import annotations

from typing import Any

from understory_core.public_coherence import Site

NEW_SITES = {
    "mato-grosso": Site(
        "mato-grosso", -11, -56, "tropical forest, soy and pasture, northern Mato Grosso, Brazil"
    ),
    "new-brunswick": Site(
        "new-brunswick", 47, -67, "Acadian managed forest, New Brunswick, Canada"
    ),
    "chile-plantation": Site(
        "chile-plantation", -37, -73, "pine and eucalyptus plantations, Biobio, Chile"
    ),
    "sabah": Site("sabah", 5, 117, "tropical forest, logging and oil palm, Sabah, Malaysia"),
    "cameroon-east": Site(
        "cameroon-east", 4, 14, "tropical moist forest, logging and smallholder farms, Cameroon"
    ),
    "madagascar-east": Site(
        "madagascar-east", -15, 49, "humid forest and smallholder shifting farming, Madagascar"
    ),
}

GRADE_PREDICTIONS = {
    "mato-grosso": "works",
    "new-brunswick": "works",
    "chile-plantation": "works",
    "sabah": "works",
    "cameroon-east": "fails",
    "madagascar-east": "fails",
}

MAX_FALSE_ALARM = 0.01
STUDY_MEAN_RECALL = 0.33
RECALL_TOLERANCE = 0.12


def site_result(site: Site) -> dict[str, Any]:
    """The cleaned two-signal watch and the decay-time grade at one new tile."""
    from understory_core.decay_grade import site_decay_grade
    from understory_core.decay_grade_new_sites import outcome
    from understory_core.two_signal_sequential import site_two_signal_sequential

    watch = site_two_signal_sequential(site)
    if "status" in watch:
        return {"site": site.name, "biome": site.biome, "status": watch["status"]}
    both = watch["both cleaned-watch"]
    grade = site_decay_grade(site)
    grade.pop("site", None)
    return {
        "site": site.name,
        "biome": site.biome,
        "forest_cells": watch["forest_cells"],
        "forest_cleared_2020_share": watch["forest_cleared_2020_share"],
        "watch, both signals, cleaned": both,
        "kept false-alarm promise": both["false_alarm"] <= MAX_FALSE_ALARM,
        "decay grade": grade,
        "grade prediction": GRADE_PREDICTIONS[site.name],
        "grade outcome": outcome(grade),
    }


def main(argv: list[str] | None = None) -> int:
    """Run the watch and the decay grade at six new tiles and score the predictions."""
    import argparse
    import json
    from pathlib import Path

    from understory_core.public_coherence import SOURCES

    parser = argparse.ArgumentParser(prog="understory-watch-new-sites", description=main.__doc__)
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    parser.add_argument(
        "--sites", nargs="*", help="run only these sites and keep the others from the last run"
    )
    args = parser.parse_args(argv)
    out = args.dir / "watch-new-sites.json"
    kept = {}
    if args.sites and out.exists():
        kept = {s["site"]: s for s in json.loads(out.read_text())["sites"]}
    rows = []
    for name, site in NEW_SITES.items():
        if args.sites and name not in args.sites:
            if name in kept:
                rows.append(kept[name])
            continue
        result = site_result(site)
        rows.append(result)
        print(
            f"{name:17s} {result.get('status') or result['watch, both signals, cleaned']} "
            f"grade {result.get('grade outcome')}",
            flush=True,
        )
    read = [r for r in rows if "status" not in r]
    recalls = [r["watch, both signals, cleaned"]["recall"] for r in read]
    mean = round(sum(recalls) / len(recalls), 4) if recalls else None
    out.write_text(
        json.dumps(
            {
                "test": "section 4.19 watch and section 4.59 grade at six tiles never used before",
                "predictions committed in": "git commit 3582cdb, before any run",
                "prediction 1": f"false alarms at most {MAX_FALSE_ALARM:.0%} at every read tile",
                "prediction 1 held": all(r["kept false-alarm promise"] for r in read),
                "prediction 2": f"mean recall within {RECALL_TOLERANCE:.0%} "
                f"of {STUDY_MEAN_RECALL:.0%}",
                "mean recall": mean,
                "prediction 2 held": mean is not None
                and abs(mean - STUDY_MEAN_RECALL) <= RECALL_TOLERANCE,
                "sites": rows,
                "sources": SOURCES,
            },
            indent=2,
        )
        + "\n"
    )
    print(f"wrote {out}")
    return 0
