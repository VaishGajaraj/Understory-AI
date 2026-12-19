"""What do the watch's false-alarm hotspots sit on?

Section 4.50 found that at eleven sites half the false alarms sit in a
few per cent of the 1 km forest blocks. This module looks at what is
under them, with two public layers the paper already uses:

- ESA WorldCover 2020, the majority class in each ~90 m cell. Every cell
  here is Hansen stable forest (at least 70 % canopy in 2000 and no loss
  through 2023), so a class other than tree cover means the two maps
  disagree about the cell: wetland, shrubland, grassland or cropland
  under what Hansen calls closed forest.
- Distance to the nearest cell with over 5 % Hansen loss in 2001-2023,
  which says whether false alarms sit at the edges of clearings.

For each site, at 1 % and 0.1 % false alarms on stable forest, the
hotspot blocks are the busiest 1 km blocks that together hold half the
false alarms. The module compares three groups of stable forest cells:
false alarms in hotspot blocks, false alarms elsewhere, and all stable
forest. The point is to say what a field team should expect to find,
not to explain every alarm.

It also sets the threshold on agreed stable forest, cells that WorldCover
2020 also maps as tree cover, and reports the recall that gives.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from understory_core.false_alarm_hotspots import BLOCKS, MIN_STABLE_SHARE, block_sums, blocks_for
from understory_core.thresholds import calibrate, flag

RATES = (0.01, 0.001)
TREE_COVER = 10  # WorldCover class code
SIDE = BLOCKS["1 km"]
NEAR_LOSS_CELLS = 2


def hotspot_cells(alarms: np.ndarray, stable: np.ndarray, side: int = SIDE) -> np.ndarray:
    """Cells in the busiest kept blocks that together hold half the false alarms."""
    stable_count = block_sums(stable, side)
    kept = stable_count >= MIN_STABLE_SHARE * side * side
    counts = np.where(kept, block_sums(alarms & stable, side), 0)
    k = blocks_for(counts[kept])
    hot_blocks = np.zeros(counts.shape, bool)
    if k:
        order = np.argsort(-counts, axis=None, kind="stable")[:k]
        hot_blocks.ravel()[order] = True
    cells = np.zeros(alarms.shape, bool)
    expanded = np.repeat(np.repeat(hot_blocks, side, axis=0), side, axis=1)
    cells[: expanded.shape[0], : expanded.shape[1]] = expanded
    return cells


def describe(
    cells: np.ndarray, cover: np.ndarray, distance: np.ndarray, names: dict[int, str]
) -> dict[str, Any]:
    """WorldCover shares and closeness to loss for a group of cells."""
    n = int(cells.sum())
    out: dict[str, Any] = {"cells": n}
    if n == 0:
        return out
    picked = cover[cells]
    shares = {name: float((picked == code).mean()) for code, name in names.items()}
    out["not tree cover"] = round(1.0 - shares.get("tree-cover", 0.0), 4)
    out["worldcover"] = {k: round(v, 4) for k, v in shares.items() if v >= 0.005}
    near = distance[cells] <= NEAR_LOSS_CELLS
    out["within 2 cells of loss"] = round(float(near.mean()), 4)
    return out


def site_hotspot_cover(site: Any) -> dict[str, Any]:
    """Land cover and closeness to loss under the false-alarm hotspots at one site."""
    from understory_core.alert_anatomy import site_inputs
    from understory_core.later_clearing import distance_to_loss
    from understory_core.line_reading import recall_at_rate
    from understory_core.public_coherence import WORLDCOVER_CLASSES, read_worldcover

    inputs = site_inputs(site)
    if "status" in inputs:
        return inputs
    stable, cleared, score = (inputs[k] for k in ("stable", "cleared", "score"))
    cover = read_worldcover(site)
    any_loss = np.nan_to_num(inputs["hansen"]["loss-any"], nan=0.0)
    distance = distance_to_loss(any_loss)
    out: dict[str, Any] = {
        "site": site.name,
        "stable forest": describe(stable, cover, distance, WORLDCOVER_CLASSES),
        "rates": [],
    }
    agreed = stable & (cover == TREE_COVER)
    for rate in RATES:
        threshold, found = recall_at_rate(score[cleared], score[stable], rate)
        flagged = flag(score, threshold, calibrate(score[stable], rate)[1])
        alarms = stable & flagged
        hot = hotspot_cells(alarms, stable)
        agreed_threshold, agreed_found = recall_at_rate(score[cleared], score[agreed], rate)
        out["rates"].append(
            {
                "false alarm rate": rate,
                "2020 clearings found": round(found, 4),
                "agreed stable forest": {
                    "false alarms at the same threshold, times the target": round(
                        float(flagged[agreed].mean()) / rate, 3
                    ),
                    "2020 clearings found, threshold set on it": round(agreed_found, 4),
                },
                "false alarms in hotspots": describe(
                    alarms & hot, cover, distance, WORLDCOVER_CLASSES
                ),
                "false alarms elsewhere": describe(
                    alarms & ~hot, cover, distance, WORLDCOVER_CLASSES
                ),
                "stable forest in hotspots": describe(
                    stable & hot, cover, distance, WORLDCOVER_CLASSES
                ),
            }
        )
    return out


def main(argv: list[str] | None = None) -> int:
    """What land cover and loss edges lie under the watch's false-alarm hotspots."""
    import argparse
    import json
    from pathlib import Path

    from understory_core.public_coherence import SITES, SOURCES

    parser = argparse.ArgumentParser(prog="understory-hotspot-cover", description=main.__doc__)
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    parser.add_argument(
        "--sites", nargs="*", help="run only these sites and keep the others from the last run"
    )
    args = parser.parse_args(argv)
    summary = json.loads((args.dir / "summary.json").read_text())
    out = args.dir / "hotspot-cover.json"
    kept = {}
    if args.sites and out.exists():
        kept = {s["site"]: s for s in json.loads(out.read_text())["sites"]}
    rows = []
    for row in summary["sites"]:
        if args.sites and row["site"] not in args.sites:
            if row["site"] in kept:
                rows.append(kept[row["site"]])
            continue
        result = site_hotspot_cover(SITES[row["site"]])
        rows.append(result)
        line = [
            (
                r["false alarm rate"],
                r["false alarms in hotspots"].get("not tree cover"),
                r["false alarms elsewhere"].get("not tree cover"),
                result["stable forest"].get("not tree cover"),
            )
            for r in result.get("rates", [])
        ]
        print(f"{row['site']:20s} {line or result.get('status')}", flush=True)
    out.write_text(
        json.dumps(
            {
                "score": "two-signal watch (section 4.17), threshold on Hansen stable forest",
                "hotspots": "busiest 1 km blocks that together hold half the false alarms",
                "worldcover": "ESA WorldCover 2020 majority class per ~90 m cell",
                "near loss": f"within {NEAR_LOSS_CELLS} cells of a cell over 5 % lost in 2001-2023",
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
