"""Does the no-label watch work on open woodland?

Every watch in the whitepaper so far runs on forest with at least 70 %
canopy cover in 2000. NISAR's ecosystem requirement is wider: it asks for
changes of more than half the woody canopy cover, which includes open
woodland, dry forest and savanna. This module runs the best no-label rule
(section 4.19: the cleaned two-signal season watch at a 1 % yearly budget,
set on the watched cells themselves) three ways:

1. on forest (70 % canopy or more in 2000), as before;
2. on woodland (30-70 % canopy in 2000) on its own;
3. on forest and woodland pooled into one watch.

Both bands are cells with at most 5 % of their area lost in 2001-2019.
Stable cells have no loss at all; cleared cells lost at least half their
area in 2020 and little in any other year, as Hansen records it. Labels
are used only to score the result.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from understory_core.public_coherence import Site

WOODLAND = (30.0, 70.0)  # % canopy in 2000, cell mean
WATCH = "both cleaned-watch"
MIN_CELLS = 50  # cleared cells needed to report a band's recall


def band_masks(
    treecover: np.ndarray, loss: dict[str, np.ndarray], ok: np.ndarray
) -> dict[str, dict[str, np.ndarray]]:
    """Watched, stable and cleared cells in the forest and woodland bands.

    ``loss`` holds the share of each cell lost before 2020 (``prior``), in
    2020 (``2020``), in any year (``any``) and in years other than 2020
    (``other``). ``ok`` marks cells with every signal present.
    """
    from understory_core.public_coherence import MIN_LOSS_FRACTION, MIN_TREECOVER_FOREST
    from understory_core.standing_labels import PRIOR_LOSS_SHARE

    with np.errstate(invalid="ignore"):
        untouched = ok & (np.nan_to_num(loss["prior"], nan=1.0) <= PRIOR_LOSS_SHARE)
        stable = loss["any"] == 0
        cleared = (loss["2020"] >= MIN_LOSS_FRACTION) & (loss["other"] <= 0.1)
        bands = {
            "forest": treecover >= MIN_TREECOVER_FOREST,
            "woodland": (treecover >= WOODLAND[0]) & (treecover < WOODLAND[1]),
        }
    out = {}
    for name, band in bands.items():
        watched = untouched & band
        out[name] = {"watched": watched, "stable": watched & stable, "cleared": watched & cleared}
    return out


def scored(flagged: np.ndarray, band: dict[str, np.ndarray]) -> dict[str, Any]:
    """False alarms on stable cells and recall on cleared cells of one band."""
    n = int(band["cleared"].sum())
    out: dict[str, Any] = {
        "false alarms on stable cells": round(float(flagged[band["stable"]].mean()), 4),
        "cleared cells": n,
    }
    if n >= MIN_CELLS:
        out["2020 clearings found"] = round(float(flagged[band["cleared"]].mean()), 4)
    return out


def site_woodland_watch(site: Site) -> dict[str, Any]:
    """The no-label watch on forest, on woodland, and on both pooled, at one site."""
    from understory_core.edge_threshold import read_loss_before_2020
    from understory_core.public_coherence import CLEARING, read_hansen
    from understory_core.two_signal_sequential import sequential_flags, site_signals

    inputs = site_signals(site)
    if "status" in inputs:
        return inputs
    signals = inputs["signals"]
    ok = np.ones(inputs["forest"].shape, bool)
    for layers in signals.values():
        for layer in layers.values():
            ok &= np.isfinite(layer)
    hansen = read_hansen(site)
    loss = {
        "prior": read_loss_before_2020(site),
        "2020": hansen[CLEARING],
        "any": hansen["loss-any"],
        "other": hansen["loss-any"] - hansen[CLEARING],
    }
    bands = band_masks(hansen["treecover2000"], loss, ok)
    forest, woodland = bands["forest"], bands["woodland"]
    pooled = forest["watched"] | woodland["watched"]
    alone = {name: sequential_flags(signals, b["watched"])[WATCH] for name, b in bands.items()}
    together = sequential_flags(signals, pooled)[WATCH]
    return {
        "site": site.name,
        "forest cells": int(forest["watched"].sum()),
        "woodland cells": int(woodland["watched"].sum()),
        "forest": {
            "watched alone": scored(alone["forest"], forest),
            "pooled with woodland": scored(together, forest),
        },
        "woodland": {
            "watched alone": scored(alone["woodland"], woodland),
            "pooled with forest": scored(together, woodland),
        },
    }


def main(argv: list[str] | None = None) -> int:
    """Run the no-label watch on forest, on woodland and on both, at every site."""
    import argparse
    import json
    from pathlib import Path

    from understory_core.public_coherence import SITES, SOURCES

    parser = argparse.ArgumentParser(prog="understory-woodland-watch", description=main.__doc__)
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    parser.add_argument(
        "--sites", nargs="*", help="run only these sites and keep the others from the last run"
    )
    args = parser.parse_args(argv)
    summary = json.loads((args.dir / "summary.json").read_text())
    out = args.dir / "woodland-watch.json"
    kept = {}
    if args.sites and out.exists():
        kept = {s["site"]: s for s in json.loads(out.read_text())["sites"]}
    rows = []
    for row in summary["sites"]:
        if args.sites and row["site"] not in args.sites:
            if row["site"] in kept:
                rows.append(kept[row["site"]])
            continue
        result = site_woodland_watch(SITES[row["site"]])
        rows.append(result)
        print(f"{row['site']:20s} {result.get('status') or result['woodland']}", flush=True)
    out.write_text(
        json.dumps(
            {
                "watch": "cleaned two-signal season watch, 1 % yearly budget (section 4.19)",
                "bands": {
                    "forest": "canopy >= 70 % in 2000",
                    "woodland": "canopy 30-70 % in 2000",
                    "both": "at most 5 % of the cell lost in 2001-2019",
                },
                "labels": "stable: no loss 2001-2023; cleared: at least half lost in 2020, "
                "at most a tenth in other years",
                "min cleared cells for recall": MIN_CELLS,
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
