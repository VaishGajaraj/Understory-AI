"""A fair test of the decay-time grade (whitepaper section 4.59) at six new sites.

Section 4.59 chose the fitted decay time ``tau`` after looking at the twelve
study sites, so its numbers there are not a test. This module names six
one-degree tiles that were never used in this work, and writes down what we
expect before any of them is read. The predictions are committed to the
repository before the first run, so the git history shows they came first.

The rule for the prediction, taken from section 4.59: the grade works where
clearing is wholesale and leaves land open (cattle pasture, mechanised ranch
clearing, timber and pulp plantations, boreal clear-cuts) and does nothing in
smallholder farmland, where plots are cleared, burned and planted within a
season.

A site counts as **works** when tau's AUC is at least 0.70 and the high
grade's share of alerts on 2020 clearing is at least 15 points above the low
grade's. It counts as **fails** when the AUC is below 0.60. Anything between
is **unclear**. A prediction is right when the outcome matches it.

Data: the same public sources as every other study here (the Global Seasonal
Sentinel-1 Interferometric Coherence data set, ESA WorldCover and Hansen
Global Forest Change), read for new tiles.
"""

from __future__ import annotations

from typing import Any

from understory_core.public_coherence import Site

NEW_SITES = {
    "rondonia": Site(
        "rondonia", -9, -64, "tropical moist forest and cattle pasture, Rondonia, Brazil"
    ),
    "paraguay-chaco": Site(
        "paraguay-chaco", -20, -61, "dry Chaco forest and ranch clearing, Boqueron, Paraguay"
    ),
    "finland-boreal": Site("finland-boreal", 64, 27, "boreal managed forest, Kainuu, Finland"),
    "mississippi-pine": Site(
        "mississippi-pine", 32, -90, "southern pine plantation forest, Mississippi, USA"
    ),
    "cote-divoire": Site(
        "cote-divoire", 7, -7, "tropical forest and smallholder cocoa, west-central Cote d'Ivoire"
    ),
    "liberia": Site("liberia", 7, -10, "tropical forest and smallholder farming, Liberia"),
}

PREDICTIONS = {
    "rondonia": "works",
    "paraguay-chaco": "works",
    "finland-boreal": "works",
    "mississippi-pine": "works",
    "cote-divoire": "fails",
    "liberia": "fails",
}

WORKS_AUC = 0.70
WORKS_GAP = 0.15
FAILS_AUC = 0.60


def outcome(result: dict[str, Any]) -> str:
    """Score one site's decay-grade result as works, fails, unclear or unread."""
    if "status" in result:
        return "unread"
    tau = result["AUC, clearing above false alarm"]["tau"]
    if tau is None:
        return "unread"
    grade = result["grade by tau"]
    gap = (
        grade["share of alerts on 2020 clearing, high grade"]
        - grade["share of alerts on 2020 clearing, low grade"]
    )
    if tau >= WORKS_AUC and gap >= WORKS_GAP:
        return "works"
    if tau < FAILS_AUC:
        return "fails"
    return "unclear"


def main(argv: list[str] | None = None) -> int:
    """Run the decay-time grade at the six new sites and score the predictions."""
    import argparse
    import json
    from pathlib import Path

    from understory_core.decay_grade import site_decay_grade
    from understory_core.public_coherence import SOURCES

    parser = argparse.ArgumentParser(
        prog="understory-decay-grade-new-sites", description=main.__doc__
    )
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    parser.add_argument(
        "--sites", nargs="*", help="run only these sites and keep the others from the last run"
    )
    args = parser.parse_args(argv)
    out = args.dir / "decay-grade-new-sites.json"
    kept = {}
    if args.sites and out.exists():
        kept = {s["site"]: s for s in json.loads(out.read_text())["sites"]}
    rows = []
    for name, site in NEW_SITES.items():
        if args.sites and name not in args.sites:
            if name in kept:
                rows.append(kept[name])
            continue
        result = {"biome": site.biome, **site_decay_grade(site)}
        result["site"] = name
        result["prediction"] = PREDICTIONS[name]
        result["outcome"] = outcome(result)
        rows.append(result)
        print(f"{name:18s} predicted {result['prediction']:5s} got {result['outcome']}", flush=True)
    out.write_text(
        json.dumps(
            {
                "test": "decay-time grade of section 4.59 at six tiles never used before",
                "rule": {
                    "works": f"tau AUC >= {WORKS_AUC} and high grade at least "
                    f"{round(100 * WORKS_GAP)} points more clearing than low grade",
                    "fails": f"tau AUC < {FAILS_AUC}",
                },
                "predictions committed in": "git commit 6124b92, before any run",
                "sites": rows,
                "sources": SOURCES,
            },
            indent=2,
        )
        + "\n"
    )
    print(f"wrote {out}")
    return 0
