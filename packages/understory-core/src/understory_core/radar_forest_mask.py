"""Can the radar's own first season make a forest mask without hiding the year's clearings?

Section 4.52 found that masking the no-label watch with WorldCover 2020
hides up to 61 % of the 2020 clearings, because a map made from 2020
images already shows them as open. A NISAR user can build a mask from
the radar itself, from a season before the watched months. This module
does that with the winter season (December 2019 to February 2020) of
the public Sentinel-1 data: open land has low VH backscatter and keeps
its coherence over 12 days, closed forest the opposite. Each forest cell
gets the mean of two ranks among the forest cells, low winter VH and
high winter coherence, and the most open-looking share of the forest is
dropped before the section 4.19 watch runs on the rest.

No labels are used. Recall is scored on every 2020 clearing in the full
forest, so a clearing the mask drops counts as missed, and the result
gives how many of the dropped cells WorldCover 2020 also calls open.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from understory_core.public_coherence import Site

DROP_SHARES = (0.01, 0.03, 0.05)
TREE_COVER = 10  # WorldCover class code
WATCH = "both cleaned-watch"


def openness(vh: np.ndarray, coherence: np.ndarray, forest: np.ndarray) -> np.ndarray:
    """Mean rank among forest cells of low winter VH and high winter coherence, 0 to 1."""
    from understory_core.two_signal_held_out import _rank

    out = np.full(forest.shape, np.nan)
    low_vh = 1.0 - _rank(vh[forest], vh[forest])
    high_coh = _rank(coherence[forest], coherence[forest])
    out[forest] = (low_vh + high_coh) / 2.0
    return out


def drop_most_open(score: np.ndarray, forest: np.ndarray, share: float) -> np.ndarray:
    """The forest cells kept after dropping the given share that look most open."""
    cut = np.quantile(score[forest], 1.0 - share)
    with np.errstate(invalid="ignore"):
        return forest & (score < cut)


def scored(flagged: np.ndarray, stable: np.ndarray, cleared: np.ndarray) -> dict[str, float]:
    """Recall on every 2020 clearing and false alarms on all stable forest."""
    return {
        "2020 clearings found": round(float(flagged[cleared].mean()), 4),
        "false alarms on stable forest": round(float(flagged[stable].mean()), 4),
    }


def site_radar_mask(site: Site) -> dict[str, Any]:
    """The no-label watch on all forest and on forest a winter radar mask keeps, at one site."""
    from understory_core.public_coherence import (
        DETECTION_INTERVAL_DAYS,
        read_gssic,
        read_worldcover,
    )
    from understory_core.two_signal_sequential import sequential_flags, site_signals
    from understory_core.two_signal_watch import BASELINE

    inputs = site_signals(site)
    if "status" in inputs:
        return inputs
    vh = read_gssic(site, BASELINE, "AMP", "vh")
    coherence = read_gssic(site, BASELINE, f"COH{DETECTION_INTERVAL_DAYS:02d}", "vv")
    if vh is None or coherence is None:
        return {"site": site.name, "status": "no-winter-layers"}
    signals, stable, cleared = inputs["signals"], inputs["stable"], inputs["cleared"]
    forest = inputs["forest"] & np.isfinite(vh) & np.isfinite(coherence)
    stable, cleared = stable & forest, cleared & forest
    open_cover = read_worldcover(site) != TREE_COVER
    score = openness(vh, coherence, forest)
    row: dict[str, Any] = {
        "site": site.name,
        "forest cells": int(forest.sum()),
        "all forest": scored(sequential_flags(signals, forest)[WATCH], stable, cleared),
    }
    for share in DROP_SHARES:
        kept = drop_most_open(score, forest, share)
        dropped = forest & ~kept
        row[f"drop {share:.0%}"] = {
            "share of forest dropped": round(float(dropped.sum() / forest.sum()), 4),
            "share of 2020 clearings dropped": round(
                float((cleared & dropped).sum() / cleared.sum()), 4
            ),
            "dropped cells WorldCover calls open": round(float(open_cover[dropped].mean()), 4),
            **scored(sequential_flags(signals, kept)[WATCH], stable, cleared),
        }
    return row


def main(argv: list[str] | None = None) -> int:
    """Run the no-label watch behind a winter radar forest mask, at every site."""
    import argparse
    import json
    from pathlib import Path

    from understory_core.public_coherence import SITES, SOURCES

    parser = argparse.ArgumentParser(prog="understory-radar-forest-mask", description=main.__doc__)
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    parser.add_argument(
        "--sites", nargs="*", help="run only these sites and keep the others from the last run"
    )
    args = parser.parse_args(argv)
    summary = json.loads((args.dir / "summary.json").read_text())
    out = args.dir / "radar-forest-mask.json"
    kept = {}
    if args.sites and out.exists():
        kept = {s["site"]: s for s in json.loads(out.read_text())["sites"]}
    rows = []
    for row in summary["sites"]:
        if args.sites and row["site"] not in args.sites:
            if row["site"] in kept:
                rows.append(kept[row["site"]])
            continue
        result = site_radar_mask(SITES[row["site"]])
        rows.append(result)
        line = [
            (k, result[k]["2020 clearings found"], result[k]["false alarms on stable forest"])
            for k in ("all forest", *(f"drop {s:.0%}" for s in DROP_SHARES))
            if k in result
        ]
        print(f"{row['site']:20s} {line or result.get('status')}", flush=True)
    out.write_text(
        json.dumps(
            {
                "watch": "cleaned two-signal season watch, 1 % yearly budget (section 4.19)",
                "mask": "drop the forest cells with the lowest winter VH and highest winter "
                "12-day coherence, by mean rank",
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
