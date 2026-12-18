"""Which kinds of clearing does the 2020 radar watch see: size, remoteness and timing.

Studies of illicit forest loss in Central America do not look at single
pixels. Sesnie et al. (2017) grouped Hansen loss into patches and found
that the patches they tied to cocaine trafficking differed from the
background in size, in when the loss happened and in how fast it went;
they estimated that trafficking accounts for 15-30 % of yearly national
forest loss in Honduras, Guatemala and Nicaragua, 30-60 % of it inside
protected areas. Those features come from yearly optical loss maps. A
radar watch could add two things a yearly map cannot: a date within the
year, and a look through cloud. Before anyone builds on that, a methods
question has to be answered: which patches does the watch actually see?

This module answers it with public data only. At each of the twelve study
tiles it takes the cells Hansen marks as cleared in 2020 (``site_signals``),
groups touching cells (eight-way) into patches on the ~90 m grid, and asks,
for patches of each size and each distance from earlier (2001-2019) loss,
what share the cleaned 2020 watch flagged in at least one cell (section
4.19, 1 % yearly false-alarm budget, ``confirm_watch.first_flag_season``).
For the largest patches it also gives the season the watch first saw them.

Everything is reported per site and per band, never per patch: the output
holds no coordinates and says nothing about who cleared any place. Patch
features are not evidence that a clearing was illicit; they are the
measurements that published studies use, and this checks whether radar
can supply them.

Prediction, committed before the run:

(a) At every site with at least 10 patches of 20 or more cells, the share
    of those large patches the watch finds is at least twice the share of
    single-cell patches it finds.
(b) At Petén and Mosquitia, large patches (20+ cells) more than 10 cells
    from earlier loss are found at least as often as large patches within
    2 cells of it, where both groups hold at least 5 patches.
(c) At Petén and Mosquitia, more of the found large patches are first
    flagged in summer than in spring or fall (section 4.8 found the
    Central American clearings visible mainly in June-August).
"""

from __future__ import annotations

from typing import Any, cast

import numpy as np

from understory_core.public_coherence import Site

SIZE_BANDS = ((1, 1), (2, 4), (5, 19), (20, None))
DISTANCE_BANDS = ((0, 2), (2, 10), (10, None))
LARGE = 20
MIN_PATCHES = 5
SEASONS = ("spring", "summer", "fall")


def size_name(lo: int, hi: int | None) -> str:
    """A size band's name in cells."""
    if hi is None:
        return f"{lo}+ cells"
    return f"{lo} cell" if lo == hi else f"{lo}-{hi} cells"


def distance_name(lo: int, hi: int | None) -> str:
    """A distance band's name in cells."""
    return f"over {lo} cells" if hi is None else f"{lo + 1 if lo else 0}-{hi} cells"


def patches(cleared: np.ndarray) -> tuple[np.ndarray, int]:
    """Label eight-way connected patches of cleared cells; 0 is background."""
    from scipy import ndimage

    result = cast(tuple[np.ndarray, int], ndimage.label(cleared, structure=np.ones((3, 3), bool)))
    return np.asarray(result[0]), int(result[1])


def patch_table(
    labels: np.ndarray, n: int, first: np.ndarray, distance: np.ndarray
) -> dict[str, np.ndarray]:
    """Per-patch size, earliest flagged season (-1 if none) and nearest distance to earlier loss."""
    from scipy import ndimage

    index = np.arange(1, n + 1)
    size = np.bincount(labels.ravel(), minlength=n + 1)[1:]
    flagged = np.where(first >= 0, first, 99).astype(np.float64)
    earliest = np.asarray(ndimage.minimum(flagged, labels, index), dtype=np.float64)
    nearest = np.asarray(ndimage.minimum(distance, labels, index), dtype=np.float64)
    season = np.where(earliest >= 99, -1, earliest).astype(np.int8)
    return {"size": size, "season": season, "distance": nearest}


def in_band(values: np.ndarray, lo: float, hi: float | None, *, inclusive_low: bool) -> np.ndarray:
    """Values inside a band; the low edge counts for sizes, not for distances."""
    low = values >= lo if inclusive_low else values > lo
    if lo == 0:
        low = values >= 0
    return low & (values <= hi) if hi is not None else low


def found_share(season: np.ndarray, mask: np.ndarray) -> dict[str, Any]:
    """Patches in a group and the share the watch flagged in at least one cell."""
    n = int(mask.sum())
    out: dict[str, Any] = {"patches": n}
    if n:
        out["share found"] = round(float((season[mask] >= 0).mean()), 4)
    return out


def season_split(season: np.ndarray, mask: np.ndarray) -> dict[str, Any]:
    """Among found patches in a group, the share first flagged in each season."""
    found = mask & (season >= 0)
    n = int(found.sum())
    out: dict[str, Any] = {"found patches": n}
    if n:
        for i, name in enumerate(SEASONS):
            out[name] = round(float((season[found] == i).mean()), 4)
    return out


def summarize(table: dict[str, np.ndarray]) -> dict[str, Any]:
    """Size, remoteness and timing summary for one site's patches."""
    size, season, distance = table["size"], table["season"], table["distance"]
    cells = int(size.sum())
    by_size = {}
    for lo, hi in SIZE_BANDS:
        mask = in_band(size, lo, hi, inclusive_low=True)
        by_size[size_name(lo, hi)] = {
            **found_share(season, mask),
            "share of cleared cells": round(float(size[mask].sum() / cells), 4) if cells else None,
        }
    large = size >= LARGE
    by_distance = {
        distance_name(lo, hi): found_share(
            season, large & in_band(distance, lo, hi, inclusive_low=False)
        )
        for lo, hi in DISTANCE_BANDS
    }
    return {
        "patches": int(len(size)),
        "cleared cells": cells,
        "by size": by_size,
        f"{LARGE}+ cell patches by distance to 2001-2019 loss": by_distance,
        f"{LARGE}+ cell patches, first season flagged": season_split(season, large),
    }


def site_clearing_patches(site: Site) -> dict[str, Any]:
    """Patch summary for one site."""
    from understory_core.confirm_watch import first_flag_season
    from understory_core.edge_threshold import read_loss_before_2020
    from understory_core.later_clearing import distance_to_loss
    from understory_core.two_signal_sequential import site_signals

    data = site_signals(site)
    if "status" in data:
        return data
    forest = data["forest"]
    first = np.where(forest, first_flag_season(data["signals"], forest), -1)
    labels, n = patches(data["cleared"])
    distance = distance_to_loss(read_loss_before_2020(site))
    return {"site": site.name, **summarize(patch_table(labels, n, first, distance))}


def check_prediction(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Score the three committed predictions against the run."""
    large_name = size_name(LARGE, None)
    a = []
    for r in rows:
        big, single = r["by size"][large_name], r["by size"][size_name(1, 1)]
        if big["patches"] >= 10 and single["patches"] and single.get("share found") is not None:
            a.append(
                {
                    "site": r["site"],
                    "held": big["share found"] >= 2 * single["share found"],
                }
            )
    b, c = [], []
    for r in rows:
        if r["site"] not in ("guatemala-peten", "honduras-moskitia"):
            continue
        dist = r[f"{LARGE}+ cell patches by distance to 2001-2019 loss"]
        near, far = dist[distance_name(0, 2)], dist[distance_name(10, None)]
        if near["patches"] >= MIN_PATCHES and far["patches"] >= MIN_PATCHES:
            b.append({"site": r["site"], "held": far["share found"] >= near["share found"]})
        else:
            b.append({"site": r["site"], "held": None, "note": "too few patches to test"})
        split = r[f"{LARGE}+ cell patches, first season flagged"]
        if split["found patches"]:
            held = split["summer"] > max(split["spring"], split["fall"])
            c.append({"site": r["site"], "held": held})
    return {"(a)": a, "(b)": b, "(c)": c}


TABLE_START = "<!-- patch-table:start -->"
TABLE_END = "<!-- patch-table:end -->"
PLACES = {
    "guatemala-peten": "Petén, Guatemala",
    "honduras-moskitia": "Mosquitia, Honduras",
    "amazon-para": "Pará, Brazil",
    "bolivia-chiquitania": "Chiquitania, Bolivia",
    "sumatra-riau": "Riau, Indonesia",
    "central-kalimantan": "Central Kalimantan, Indonesia",
    "congo-basin": "Congo basin, DRC",
    "oregon-coast-range": "Oregon, USA",
    "eastern-woodland": "Virginia, USA",
    "georgia-pine": "Georgia, USA",
    "alberta-boreal": "Alberta, Canada",
    "sweden-boreal": "Boreal Sweden",
}


def render_table(rows: list[dict[str, Any]]) -> str:
    """The doc's results table, Central American sites first, from the result rows."""
    from understory_core.pilot_report import _pct

    big = size_name(LARGE, None)
    lines = [
        "| Site | 2020 patches | 20+ cell patches | Their share of 2020 clearing "
        "| Found: 1 cell | Found: 5-19 cells | Found: 20+ cells "
        "| Found 20+ first seen in spring / summer / fall |",
        "|---|---|---|---|---|---|---|---|",
    ]
    ok = {r["site"]: r for r in rows if "status" not in r}
    for name in [n for n in PLACES if n in ok]:
        r = ok[name]
        s = r["by size"]
        split = r[f"{LARGE}+ cell patches, first season flagged"]
        seasons = (
            " / ".join(_pct(split[x]) for x in SEASONS) if split["found patches"] >= 10 else "–"
        )
        lines.append(
            f"| {PLACES[name]} | {r['patches']:,} | {s[big]['patches']} "
            f"| {_pct(s[big]['share of cleared cells'])} "
            f"| {_pct(s[size_name(1, 1)].get('share found'))} "
            f"| {_pct(s[size_name(5, 19)].get('share found'))} "
            f"| {_pct(s[big].get('share found'))} | {seasons} |"
        )
    return "\n".join(lines)


def replace_table(doc: str, table: str) -> str:
    """Put ``table`` between the doc's table markers."""
    start, end = doc.index(TABLE_START) + len(TABLE_START), doc.index(TABLE_END)
    return doc[:start] + "\n" + table + "\n" + doc[end:]


def main(argv: list[str] | None = None) -> int:
    """Which 2020 clearing patches the radar watch sees, by size, remoteness and season."""
    import argparse
    import json
    from pathlib import Path

    from understory_core.public_coherence import SITES, SOURCES

    parser = argparse.ArgumentParser(prog="understory-clearing-patches", description=main.__doc__)
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    parser.add_argument("--doc", type=Path, default=Path("docs/CLEARING_PATCHES.md"))
    parser.add_argument(
        "--table-only", action="store_true", help="rewrite the doc table from the last run"
    )
    args = parser.parse_args(argv)
    out = args.dir / "clearing-patches.json"
    if args.table_only:
        rows = json.loads(out.read_text())["sites"]
        args.doc.write_text(replace_table(args.doc.read_text(), render_table(rows)))
        print(f"wrote {args.doc}")
        return 0
    order = [s["site"] for s in json.loads((args.dir / "summary.json").read_text())["sites"]]
    rows = []
    for name in order:
        result = site_clearing_patches(SITES[name])
        rows.append(result)
        print(f"{name:20s} {json.dumps(result)}", flush=True)
    ok = [r for r in rows if "status" not in r]
    out.write_text(
        json.dumps(
            {
                "watch": "cleaned two-signal season watch, 1 % yearly budget (section 4.19)",
                "patch": "eight-way connected cells Hansen marks as cleared in 2020, ~90 m grid",
                "found": "at least one cell of the patch flagged in 2020",
                "distance": "cells from the patch's nearest cell to a cell with over 5 % "
                "of its area lost in 2001-2019",
                "sites": rows,
                "prediction": check_prediction(ok),
                "sources": {
                    **SOURCES,
                    "patch features": {
                        "name": "Sesnie et al. 2017",
                        "citation": "Sesnie, S. E., et al. (2017). A spatio-temporal analysis of "
                        "forest loss related to cocaine trafficking in Central America. "
                        "Environmental Research Letters 12, 054015",
                        "url": "https://doi.org/10.1088/1748-9326/aa6fff",
                    },
                },
            },
            indent=2,
        )
        + "\n"
    )
    print(f"wrote {out}")
    if args.doc.exists():
        args.doc.write_text(replace_table(args.doc.read_text(), render_table(rows)))
        print(f"wrote {args.doc}")
    return 0
