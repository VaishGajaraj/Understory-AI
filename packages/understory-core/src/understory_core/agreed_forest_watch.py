"""Does watching only forest two maps agree on help a watch with no labels?

Section 4.51 found that in Petén, the Mosquitia, the Chiquitania and
Central Kalimantan many false alarms sit on cells that Hansen calls
unbroken forest and ESA WorldCover 2020 maps as open land, and that a
labelled threshold set only on forest both maps agree on finds more.
Most NISAR users will have no labels, so this module runs the best
no-label rule (section 4.19: the cleaned two-signal season watch, set at
a 1 % yearly budget on the watched forest itself) twice: on all forest
standing at the end of 2019, and on the part of it that WorldCover also
maps as tree cover.

WorldCover 2020 describes the year being watched, so some 2020 clearing
is already open on it and drops out of the agreed forest. To keep that
from helping the agreed watch, recall is always scored on every 2020
clearing in the full forest; clearings outside the agreed forest count
as missed. False alarms are given on all stable forest and on the
agreed part.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from understory_core.public_coherence import Site

TREE_COVER = 10  # WorldCover class code
WATCH = "both cleaned-watch"


def scored(
    flagged: np.ndarray, stable: np.ndarray, cleared: np.ndarray, agreed: np.ndarray
) -> dict[str, Any]:
    """Recall on every clearing, and false alarms on all and on agreed stable forest."""
    return {
        "2020 clearings found": round(float(flagged[cleared].mean()), 4),
        "false alarms on stable forest": round(float(flagged[stable].mean()), 4),
        "false alarms on agreed stable forest": round(float(flagged[stable & agreed].mean()), 4),
    }


def site_agreed_watch(site: Site) -> dict[str, Any]:
    """The cleaned two-signal no-label watch on all forest and on agreed forest, at one site."""
    from understory_core.public_coherence import read_worldcover
    from understory_core.two_signal_sequential import sequential_flags, site_signals

    inputs = site_signals(site)
    if "status" in inputs:
        return inputs
    forest, stable, cleared = inputs["forest"], inputs["stable"], inputs["cleared"]
    agreed = read_worldcover(site) == TREE_COVER
    watched = forest & agreed
    full = sequential_flags(inputs["signals"], forest)[WATCH]
    narrow = sequential_flags(inputs["signals"], watched)[WATCH]
    return {
        "site": site.name,
        "forest cells": int(forest.sum()),
        "share of forest left out": round(float(1 - watched.sum() / forest.sum()), 4),
        "share of 2020 clearings left out": round(
            float((cleared & ~agreed).sum() / cleared.sum()), 4
        ),
        "share of stable forest left out": round(float((stable & ~agreed).sum() / stable.sum()), 4),
        "all forest": scored(full, stable, cleared, agreed),
        "agreed forest": scored(narrow, stable, cleared, agreed),
    }


def main(argv: list[str] | None = None) -> int:
    """Run the no-label watch on all forest and on forest both maps agree on, at every site."""
    import argparse
    import json
    from pathlib import Path

    from understory_core.public_coherence import SITES, SOURCES

    parser = argparse.ArgumentParser(
        prog="understory-agreed-forest-watch", description=main.__doc__
    )
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    parser.add_argument(
        "--sites", nargs="*", help="run only these sites and keep the others from the last run"
    )
    args = parser.parse_args(argv)
    summary = json.loads((args.dir / "summary.json").read_text())
    out = args.dir / "agreed-forest-watch.json"
    kept = {}
    if args.sites and out.exists():
        kept = {s["site"]: s for s in json.loads(out.read_text())["sites"]}
    rows = []
    for row in summary["sites"]:
        if args.sites and row["site"] not in args.sites:
            if row["site"] in kept:
                rows.append(kept[row["site"]])
            continue
        result = site_agreed_watch(SITES[row["site"]])
        rows.append(result)
        line = [
            (k, result[k]["2020 clearings found"], result[k]["false alarms on stable forest"])
            for k in ("all forest", "agreed forest")
            if k in result
        ]
        print(f"{row['site']:20s} {line or result.get('status')}", flush=True)
    out.write_text(
        json.dumps(
            {
                "watch": "cleaned two-signal season watch, 1 % yearly budget (section 4.19)",
                "agreed forest": "2019 forest that WorldCover 2020 maps as tree cover",
                "recall": "on every 2020 clearing in the full forest",
                "sites": rows,
                "sources": SOURCES,
            },
            indent=2,
        )
        + "\n"
    )
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
